# NatVote 4.0 — Blockchain Voting System

**Live network portal:** [https://veloraa.eu.cc/voting/](https://veloraa.eu.cc/voting/)  
**LAN:** `http://192.168.0.114/voting/`

A cryptographically hardened electronic voting stack: **C++17 blockchain core** (AES-256-CBC + SHA-256 PoW + P2P) behind a **Flask web network interface**, reverse-proxied under `/voting` on Apache + Cloudflare HTTPS.

---

## Table of contents

1. [What this system guarantees](#1-what-this-system-guarantees)
2. [Architecture & network dataflow](#2-architecture--network-dataflow)
3. [Block format & on-disk encryption](#3-block-format--on-disk-encryption)
4. [Raw C++ core — how blockchain integrity is enforced](#4-raw-c-core--how-blockchain-integrity-is-enforced)
5. [Anti-leakage & anti-tampering design](#5-anti-leakage--anti-tampering-design)
6. [Network interface (Flask + Apache)](#6-network-interface-flask--apache)
7. [P2P blockchain connectivity](#7-p2p-blockchain-connectivity)
8. [Roles, workflow & credentials](#8-roles-workflow--credentials)
9. [Build & run](#9-build--run)
10. [Server deployment (`veloraa.eu.cc/voting`)](#10-server-deployment-veloraaeuccvoting)
11. [Project layout](#11-project-layout)
12. [Known limitations](#12-known-limitations)

---

## 1. What this system guarantees

| Guarantee | Mechanism |
|-----------|-----------|
| **Confidentiality of stored votes** | Every block is written with **AES-256-CBC**; random 16-byte IV prepended; key derived via iterated SHA-256 KDF |
| **Integrity of the ledger** | Each block hash = `SHA256(index ‖ data ‖ prevHash ‖ timestamp ‖ nonce)` with PoW (`hash[0] == '0'`) |
| **Tamper detection** | Load-time decrypt + `BLK\|` header checks + index continuity + `prevHash` linkage + re-hash validation |
| **No raw biometric leakage** | Fingerprints stored only as `SHA256("FINGERPRINT_SALT_" + fp)` |
| **No raw voter-ID leakage on chain** | Voter IDs stored as `SHA256("VOTER_SALT_" + id)` |
| **OTP not kept as plaintext on chain** | OTP hashed before persistence (`OTP_SALT_`) |
| **Credential timing safety** | Admin/agent password checks use `CRYPTO_memcmp` (constant-time) |
| **Public HTTPS path** | Cloudflare TLS terminates at the edge; Apache proxies `/voting` to local Flask |
| **Network isolation of core** | Flask binds `127.0.0.1:5000`; only Apache (and localhost) can reach the app process |

This is an **educational / demonstration** voting system. Treat hardcoded demo credentials and the derived disk key as known limitations (see §12).

---

## 2. Architecture & network dataflow

```
 ┌──────────────────┐     TLS (HTTPS)      ┌─────────────────┐
 │  Voter / Admin / │ ───────────────────▶ │  Cloudflare     │
 │  Agent browsers  │   veloraa.eu.cc      │  (edge TLS)     │
 └──────────────────┘                      └────────┬────────┘
                                                    │
                                           HTTP Host: veloraa.eu.cc
                                                    ▼
                                           ┌─────────────────┐
                                           │ Apache :80      │
                                           │ ProxyPass       │
                                           │ /voting →       │
                                           │ 127.0.0.1:5000  │
                                           └────────┬────────┘
                                                    │ localhost only
                                                    ▼
                                           ┌─────────────────┐
                                           │ Flask (app.py)  │
                                           │ URL prefix      │
                                           │ /voting         │
                                           │ rate limits +   │
                                           │ session tokens  │
                                           └────────┬────────┘
                                                    │ subprocess stdin/stdout
                          ┌─────────────────────────┼─────────────────────────┐
                          ▼                         ▼                         ▼
                     ┌─────────┐              ┌─────────┐              ┌─────────┐
                     │ admin   │              │ agent   │              │ voter   │
                     │ (C++)   │              │ (C++)   │              │ (C++)   │
                     └────┬────┘              └────┬────┘              └────┬────┘
                          │                        │                        │
                          └────────────────────────┼────────────────────────┘
                                                   ▼
                                      ┌────────────────────────┐
                                      │ core.cpp Blockchain    │
                                      │ AES-256 encrypt blocks │
                                      │ SHA-256 chain + PoW    │
                                      │ optional P2P gossip    │
                                      └───────────┬────────────┘
                                                  ▼
                                      election_data.enc (binary)
```

### Dataflow summary

1. **Browser → Internet:** encrypted with **HTTPS** (`https://veloraa.eu.cc/voting/`).
2. **Cloudflare → origin Apache:** tunnel/proxy to the Ubuntu host (`192.168.0.114`).
3. **Apache → Flask:** reverse proxy on **loopback** (`127.0.0.1:5000/voting/...`). Not exposed as a public port.
4. **Flask → C++ core:** voting logic is **not** implemented in Python. Flask only bridges UI/API to `admin` / `agent` / `voter` binaries via controlled stdin menus.
5. **C++ → disk:** each new block is wrapped as `BLK|…`, then **AES-256-CBC encrypted**, then appended to `election_data.enc`.

LAN HTTP (`http://192.168.0.114/voting/`) is convenient for local testing but is **not** TLS. Prefer the public HTTPS URL for encrypted network transport.

---

## 3. Block format & on-disk encryption

### Logical block (in memory)

```
index        : sequential integer (0, 1, 2, …)
data         : record payload (CONFIG / OPTION / VOTER_ACCOUNT / OTP / USER_VOTE / …)
prev_hash    : SHA-256 of previous block, or "GENESIS_HASH"
timestamp    : creation time string
nonce        : proof-of-work counter
hash         : SHA256(index + data + prev_hash + timestamp + nonce)
               must start with '0'
```

### Integrity wrapper before encryption

When persisting, the core builds:

```text
BLK|<index>|<prevHash>|<timestamp>|<nonce>|<raw_data>
```

That entire string is the AES plaintext.

### Disk record layout (`election_data.enc`)

Repeated append-only records:

```text
[4-byte little-endian length N][N bytes ciphertext]
```

Ciphertext layout:

```text
[16-byte random IV][AES-256-CBC(PKCS#7) ciphertext]
```

Key derivation (C++):

```cpp
// iterated SHA-256 KDF (1000 rounds) then SHA-256 again for 32-byte AES key
string k = "VoteSys_AES_2026_Secure_Salt";
for (int i = 0; i < 1000; i++) k = sha256_hex(k);
// AES key bytes = SHA256(k)
```

Encryption uses OpenSSL `EVP_aes_256_cbc()` with `RAND_bytes()` for the IV.

### On-chain record types (payload prefixes)

| Prefix | Purpose |
|--------|---------|
| `CONFIG\|VOTER_FILE\|` | Path to eligible voter file |
| `CONFIG\|VOTING_DAY\|` | Voting window ON/OFF |
| `OPTION\|` | Candidate name |
| `ALLOWED_VOTER\|` | Whitelisted voter ID **hash** |
| `VOTER_ACCOUNT\|` | Registered account (hashed ID, public address, FP hash) |
| `OTP\|` | Time-limited OTP (**hashed**) for a public address |
| `USER_VOTE\|` | Vote tied to public address + candidate |
| `HAS_VOTED\|` | Anti-double-vote marker |

---

## 4. Raw C++ core — how blockchain integrity is enforced

Primary implementation: **`core.cpp`** (included by `admin.cpp`, `agent.cpp`, `voter.cpp`).

### Hash + proof-of-work

```cpp
string calculate_hash(int idx, const string& data, const string& prev,
                      const string& ts, int nonce)
{
    string combined = to_string(idx) + data + prev + ts + to_string(nonce);
    return sha256_hex(combined);
}
```

A block is accepted only when the computed hash starts with `'0'` (lightweight PoW).

### Encrypt-then-append (no plaintext ledger on disk)

```cpp
bool save_block_to_disk(...)
{
    string payload = "BLK|" + to_string(blk_idx) + "|" + blk_prev
                   + "|" + blk_ts + "|" + to_string(blk_nonce) + "|" + data_str;
    vector<unsigned char> enc = aes_encrypt(payload, get_secure_key());
    // write [len][ciphertext] to election_data.enc
}
```

### Load-time tamper detection

On `load_blockchain()` every record is:

1. Length-checked (reject absurd / truncated sizes)
2. **AES-decrypted** — failure ⇒ `[TAMPER] cannot be decrypted`
3. Parsed for `BLK|` header — missing/broken header ⇒ tamper
4. Checked for **index continuity** and **`prevHash` match** against the previous accepted block
5. Optionally revalidated by recomputing hashes (`validate_chain()` / admin integrity tools)

Forged or partially overwritten files fail closed: the node reports tampering instead of silently accepting a corrupted ledger.

### Thread safety

Chain mutations and peer socket lists are guarded with `recursive_mutex` so concurrent admin/agent/voter/P2P activity cannot race the ledger structure.

### Identity model (no raw secrets on chain)

```text
Voter ID  ──SHA256(VOTER_SALT_…)──▶  voter hash
Fingerprint ──SHA256(FINGERPRINT_SALT_…)──▶  FP hash
Secret key ──SHA256(VOTING_ROOT…)──▶  public address (PUB_…)
OTP         ──SHA256(OTP_SALT_…)──▶  OTP hash (stored)
```

Admin / agent passwords are compared as SHA-256 digests using **`CRYPTO_memcmp`** (constant-time).

---

## 5. Anti-leakage & anti-tampering design

### Anti-leakage

| Risk | Mitigation |
|------|------------|
| Fingerprint theft from ledger | Only salted hashes stored |
| Voter roster scraping from chain | Only salted ID hashes / public addresses |
| OTP reuse / interception from disk | OTP hashed; single-use invalidation; short TTL |
| Session theft via JS | `HttpOnly` cookies, `SameSite=Lax`, 30-minute expiry, path scoped to `/voting` |
| Credential stuffing | Flask-Limiter on login / sensitive APIs |
| Flask binding exposure | App listens on `127.0.0.1` in production; Apache is the only public entry |
| Secret key in logs | Secret key shown once at registration; verification uses hashed public address |

### Anti-tampering

| Attack | Detection / prevention |
|--------|------------------------|
| Edit `election_data.enc` bytes | AES decrypt fails or `BLK\|` / hash / prevHash checks fail |
| Delete a middle block | Index gap detected on load |
| Inject a fake vote block | `prevHash` mismatch or PoW/hash failure |
| Double vote | `HAS_VOTED\|` marker + re-check after reload |
| Candidate name injection (`\|`) | Strict candidate sanitization rejects separators |
| P2P malicious stream | 1 MB stream cap; malformed peer messages ignored |
| Fork / wrong chain from peer | Gossip blocks accepted only if `prevHash` matches local tip and PoW holds |

Educational tool: `attacker.cpp` / `attacker` deliberately tampers with the file so students can observe detection — **not for production abuse**.

---

## 6. Network interface (Flask + Apache)

### Flask (`app.py`)

- Serves pages: `/`, `/admin`, `/agent`, `/voter`, `/results` (under prefix `/voting` when deployed)
- JSON APIs under `/api/...` bridge to C++ binaries
- `VOTING_URL_PREFIX=/voting` + `_PrefixMiddleware` so reverse-proxy paths and `url_for` / JS `APP_BASE` stay consistent
- Static assets and navigation use Flask `url_for` / `window.APP_BASE` (no hard-coded root paths that break under `/voting`)

### Apache reverse proxy (production)

```apache
ProxyPass        /voting/ http://127.0.0.1:5000/voting/
ProxyPassReverse /voting/ http://127.0.0.1:5000/voting/
ProxyPass        /voting  http://127.0.0.1:5000/voting
ProxyPassReverse /voting  http://127.0.0.1:5000/voting
```

Configured on the `veloraa.eu.cc` vhost (`000-default.conf`) and mirrored on the MedCore `:8080` vhost.

### systemd

Service name: **`natvote`**

```bash
sudo systemctl status natvote
sudo systemctl restart natvote
```

Environment:

- `VOTING_HOST=127.0.0.1`
- `VOTING_PORT=5000`
- `VOTING_URL_PREFIX=/voting`
- `VOTING_SECRET_KEY=<server-local secret>`

---

## 7. P2P blockchain connectivity

The C++ core supports multi-node gossip over TCP.

```bash
# Node A
./admin --port 9011

# Node B on another machine
./voter --port 9012 --peers 192.168.0.114:9011

# Node C
./agent --port 9013 --peers 192.168.0.114:9011,192.168.0.50:9012
```

| Feature | Behavior |
|---------|----------|
| Listen | `0.0.0.0:<port>` with `SO_REUSEADDR` |
| Peers | `port` (localhost) **or** `host:port` for LAN/WAN nodes |
| Sync | `SYNC_REQ` → `SYNC_RESP` → `BLOCK_REQ` / `BLOCK_RESP` loop |
| Broadcast | `GOSSIP_BLOCK` after local append |
| Reject | Blocks with bad `prevHash` / PoW |

**Web deployment note:** the Flask bridge runs the binaries in interactive single-node mode (no `--port` by default). The encrypted chain file is still authoritative on that host. Operators who need multi-machine consensus should run additional P2P nodes with `--port` / `--peers` (avoid colliding with services already on port `9001`, e.g. MQTT on this server — use `9011+`).

---

## 8. Roles, workflow & credentials

### Demo credentials (change for any real use)

| Role | ID | Password |
|------|-----|----------|
| Admin | `admin` | `system` |
| Agent | `agent` | `agentpass` |

### End-to-end flow

1. **Admin** → load voter file (`data.txt`) → add candidates → toggle **Voting Day ON**
2. **Voter** → register (ID + fingerprint) → **save secret key**
3. **Agent** → verify fingerprint → issue 6-digit OTP
4. **Voter** → login with secret key + fingerprint → enter OTP → cast vote
5. **Anyone** → Results page / Admin audit ledger / vote verification by secret key

### Sample `data.txt`

```text
BD001 1234
BD002 5678
BD003 9012
```

---

## 9. Build & run

### Prerequisites

- **Linux:** `g++`, OpenSSL (`libssl-dev`), Python 3.10+
- **Windows:** MinGW + OpenSSL (see historical `build.sh`)

### Linux binaries

```bash
chmod +x build_linux.sh
./build_linux.sh
# produces: admin, agent, voter
```

### Web UI (local)

```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

export VOTING_URL_PREFIX=/voting   # optional locally
export VOTING_HOST=0.0.0.0
python app.py
# open http://127.0.0.1:5000/voting/
```

Windows quick start: `START.bat`

### Desktop GUIs (optional)

`admin_gui.py`, `agent_gui.py`, `voter_gui.py`, `activity_gui.py` (CustomTkinter) also bridge the same C++ core.

---

## 10. Server deployment (`veloraa.eu.cc/voting`)

| Item | Value |
|------|--------|
| Host | Ubuntu @ `192.168.0.114` |
| App dir | `/home/rahat/Blockchain_voting` |
| Process | `systemd` unit `natvote` |
| Proxy | Apache `ProxyPass /voting` → `127.0.0.1:5000/voting` |
| Public URL | https://veloraa.eu.cc/voting/ |
| Status API | https://veloraa.eu.cc/voting/api/status |

Helper configs live under `deploy/`:

- `deploy/apache-voting.conf` — proxy snippet
- `deploy/natvote.service` — example unit
- `deploy/remote_setup.sh` — bootstrap outline

---

## 11. Project layout

```text
├── core.cpp              # Blockchain, AES-256, SHA-256 PoW, P2P
├── admin.cpp / agent.cpp / voter.cpp
├── attacker.cpp          # Educational tamper demo
├── app.py                # Flask network UI + C++ bridge
├── build_linux.sh        # Linux OpenSSL build
├── build.sh              # Windows/MinGW build
├── data.txt              # Eligible voters (ID + fingerprint)
├── requirements.txt
├── static/               # CSS / JS (APP_BASE-aware API client)
├── templates/            # Admin / Agent / Voter / Results
└── deploy/               # Apache + systemd helpers
```

---

## 12. Known limitations

| Limitation | Impact |
|------------|--------|
| Demo admin/agent password hashes compiled in | Anyone with source knows defaults |
| AES key derived from a fixed educational salt | Not a hardware-backed secret; protect the host |
| Web path is single-node unless extra P2P nodes are started | Multi-site consensus needs explicit `--peers` |
| LAN HTTP without TLS | Use HTTPS public URL for encrypted transport |
| Educational attacker tool included | Do not use against systems you do not own |

---

## Author

**MD. RAHAT MAHAMUD**  
GitHub: [@rahat300809](https://github.com/rahat300809)

## License / intent

Educational blockchain voting research and demonstration. The attacker simulation exists only to show **tamper detection**, not to enable fraud.
