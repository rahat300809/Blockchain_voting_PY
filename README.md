# NatVote 4.1 — Complete Dataflow, Blockchain & Anti-Leakage Specification

**Research / implementation reference for the Blockchain Voting System**  
**Live deployment:** [https://veloraa.eu.cc/voting/](https://veloraa.eu.cc/voting/)  
**Repository:** [github.com/rahat300809/Blockchain_voting_PY](https://github.com/rahat300809/Blockchain_voting_PY)  
**Author:** MD. RAHAT MAHAMUD ([@rahat300809](https://github.com/rahat300809))  
**Bangla guide:** [HOW_IT_WORKS_BN.md](./HOW_IT_WORKS_BN.md) — *কি বলবেন / কিভাবে কাজ করে*

### Accurate claim (use this in papers)
This is a **permissioned private / application-level blockchain** voting prototype (hash-linked AES-256 ledger + multi-node P2P sync + HTTPS UI).  
It is **not** a public permissionless chain like Bitcoin/Ethereum.

**v4.1 networking:** systemd seed node `admin --port 9011 --daemon`; Flask role bridges join on ports `9012/9013/9014` with `--peers 127.0.0.1:9011` so every vote/admin mutation syncs over the P2P gossip channel.

This document is written so it can be cited or paraphrased in a research paper. It enumerates **every dataflow hop**, **every cryptographic transform**, **every on-chain record**, and **what is / is not leaked** at each layer.

---

## 0. Abstract (paper-ready)

NatVote 4.0 is a hybrid electronic voting architecture in which a **Flask network interface** accepts HTTPS-terminated user requests and bridges them, via controlled subprocess I/O, into a **C++17 blockchain core**. The core appends election events as linked blocks whose payloads are wrapped in an integrity header (`BLK|…`), encrypted with **AES-256-CBC** (random IV), and hashed with **SHA-256** under a lightweight proof-of-work constraint. Personally identifying fields (voter numbers, fingerprints, OTPs) are **salted-hashed before ledger inclusion**. Public network transport uses **TLS at Cloudflare**; the application process binds **loopback only** and is reached through an Apache reverse proxy at `/voting`. Optional **P2P TCP gossip** synchronizes encrypted block payloads across nodes with prevHash and PoW validation.

---

## 1. Layered system model

| Layer | Component | Responsibility |
|------:|-----------|----------------|
| L0 | Human / browser | Forms, secret-key custody, OTP entry |
| L1 | TLS edge | Cloudflare HTTPS termination for `veloraa.eu.cc` |
| L2 | Reverse proxy | Apache `ProxyPass /voting` → `127.0.0.1:5000` |
| L3 | Network UI | Flask `app.py` — sessions, rate limits, JSON API |
| L4 | Process bridge | `subprocess.Popen` stdin menu automation of C++ binaries |
| L5 | Role engines | `admin` / `agent` / `voter` (include `core.cpp`) |
| L6 | Blockchain engine | Linked list, PoW, AES encrypt/decrypt, P2P |
| L7 | Persistent ledger | Append-only `election_data.enc` |
| L8 | Auxiliary store | SQLite `voting_web.db` (web sessions + activity log only) |

**Invariant:** Election truth (candidates, OTPs, votes, voting-day flag) lives in **L6/L7**, not in L3/L8. Flask never invents vote outcomes; it only parses C++ stdout.

---

## 2. End-to-end network path (every hop)

### 2.1 Public HTTPS request (encrypted transport)

```
[1] Browser JS
      │  JSON body (e.g. voter_num, fingerprint, otp)
      │  Cookie: session token (HttpOnly)
      ▼
[2] HTTPS / TLS 1.2+  ──▶  Cloudflare edge (veloraa.eu.cc)
      │  Cipher: negotiated TLS; payload encrypted on wire
      ▼
[3] Cloudflare → Origin (tunnel / proxied HTTP to host)
      │  Host: veloraa.eu.cc
      ▼
[4] Apache :80  VirtualHost veloraa.eu.cc
      │  Match path prefix /voting
      │  ProxyPass /voting/ → http://127.0.0.1:5000/voting/
      ▼
[5] Loopback TCP 127.0.0.1:5000
      │  NOT published to WAN; only local Apache can reach it
      ▼
[6] Flask PrefixMiddleware
      │  SCRIPT_NAME=/voting
      │  PATH_INFO rewritten (e.g. /api/voter/cast-vote)
      ▼
[7] Flask route handler + Limiter + session validation
      ▼
[8] run_cpp(binary, [stdin lines…])
      │  CREATE_NO_WINDOW (Windows) / normal process (Linux)
      │  cwd = app directory; timeout typically 45s
      ▼
[9] C++ role binary loads election_data.enc (decrypt+validate)
      │  mutates chain via insert_block() if needed
      │  prints human-readable status to stdout
      ▼
[10] Flask parses stdout → JSON response
      ▼
[11] Response returns reverse path 10→1
      │  Browser receives JSON; never receives raw AES key material
```

### 2.2 Encryption state by hop

| Hop | Channel | Encrypted? | Notes |
|----:|---------|------------|-------|
| Browser ↔ Cloudflare | Internet | **Yes (TLS)** | Primary confidentiality for network dataflow |
| Cloudflare ↔ Origin | Tunnel/proxy | Provider path | Origin is private host `192.168.0.114` |
| Apache ↔ Flask | Loopback | No TLS (local) | Attacker needs host OS access |
| Flask ↔ C++ | OS pipes | Local process | Not network-exposed |
| C++ ↔ disk | File I/O | **Yes (AES-256-CBC)** | Every block ciphertext |
| C++ ↔ peer (P2P) | TCP | Cleartext protocol frames | Block *payloads* are still the encrypted disk form’s logical data; recommend VPN/TLS overlay for hostile WANs |
| LAN `http://192.168.0.114/voting` | LAN HTTP | **No TLS** | Research note: use HTTPS URL in production experiments |

### 2.3 Path prefix rewriting (why `/voting` matters)

1. Client requests `https://veloraa.eu.cc/voting/api/status`
2. Apache strips nothing; forwards to `http://127.0.0.1:5000/voting/api/status`
3. `_PrefixMiddleware` sets `SCRIPT_NAME=/voting`, `PATH_INFO=/api/status`
4. Flask matches `@app.route("/api/status")`
5. Templates emit `url_for(...)` under `/voting/...`
6. JS uses `window.APP_BASE` (`/voting`) so `fetch(APP_BASE + '/api/...')` stays correct

---

## 3. Complete API catalogue (UI → Flask → C++ stdin)

All API URLs below are relative to `APP_BASE` (`/voting` in production).

### 3.1 Page routes (HTML)

| Method | Path | Template | Auth |
|--------|------|----------|------|
| GET | `/` | `index.html` | Public |
| GET | `/admin` | `admin.html` | Page public; APIs gated |
| GET | `/agent` | `agent.html` | Page public; APIs gated |
| GET | `/voter` | `voter.html` | Page public; APIs gated |
| GET | `/results` | `results.html` | Public |

### 3.2 Admin APIs

| JS call | HTTP | Rate limit | Session | C++ stdin sequence | Chain effect |
|---------|------|------------|---------|--------------------|--------------|
| `POST /api/admin/login` | JSON `{username,password}` | 10/min | Creates `admin_sessions` | `admin.exe`: `user`, `pass`, `8` | None (auth only) |
| `POST /api/admin/load-voter-file` | `{path}` | 5/min | Admin | `admin`,`system`,`1`,path,`8` | `CONFIG\|VOTER_FILE\|…` + N× `ALLOWED_VOTER\|<hash>` |
| `POST /api/admin/add-candidate` | `{name}` | 20/min | Admin | `admin`,`system`,`2`,name,`8` | `OPTION\|<name>` |
| `GET /api/admin/results` | — | default | Admin | `admin`,`system`,`3`,`8` | Read-only tally |
| `POST /api/admin/verify-integrity` | — | default | Admin | `admin`,`system`,`4`,`8` | Read-only validate |
| `POST /api/admin/toggle-voting-day` | — | default | Admin | `admin`,`system`,`6`,`8` | `CONFIG\|VOTING_DAY\|ON/OFF` |
| `POST /api/admin/audit` | — | default | Admin | `admin`,`system`,`7`,"",`8` | Read-only decode |
| `POST /api/admin/reset` | `{type}` | default | Admin | menu `5` variants | Rebuilds / prunes chain |
| `GET /api/admin/activity-log` | — | default | Admin | — (SQLite only) | None |
| `POST /api/admin/logout` | — | — | Clears cookie + DB token | — | None |

### 3.3 Agent APIs

| JS call | Body | Rate | C++ stdin | Chain effect |
|---------|------|------|-----------|--------------|
| `POST /api/agent/login` | `{username,password}` | 10/min | `user`,`pass`,`2` | None |
| `POST /api/agent/issue-otp` | `{voter_num,fingerprint}` | 30/min | `agent`,`agentpass`,`1`,voter,fp,`2` | `OTP\|<pub>\|<otp_hash>\|<unix_ts>` |
| `POST /api/agent/logout` | — | — | — | None |

### 3.4 Voter APIs

| JS call | Body | Rate | C++ stdin | Chain effect |
|---------|------|------|-----------|--------------|
| `POST /api/voter/register` | `{voter_num,fingerprint}` | 5/min | `1`,id,fp,`n`,`3` | `VOTER_ACCOUNT\|…` |
| `POST /api/voter/login` | `{secret_key,fingerprint}` | 10/min | `2`,secret,fp,`5`,`3` | None (session only) |
| `GET /api/voter/candidates` | — | default | dummy login + menu `2` | Read-only |
| `POST /api/voter/cast-vote` | `{otp,candidate_index,fingerprint}` | 3/min | `2`,secret,fp,`1`,otp,idx,`5`,`3` | `OTP_USED\|…` then `USER_VOTE\|…` |
| `POST /api/voter/verify` | `{fingerprint}` | default | `2`,secret,fp,`3`,`5`,`3` | Read-only |
| `POST /api/voter/logout` | — | — | — | None |

### 3.5 Public APIs

| JS call | Purpose |
|---------|---------|
| `GET /api/public/results` | Tallies without admin session |
| `GET /api/status` | Binary / chain file presence health |

### 3.6 Auxiliary SQLite writes (not the election ledger)

On sensitive actions Flask appends to `activity_log(ts, role, action, details, success, ip)`.  
Sessions live in `admin_sessions` / `agent_sessions` / `voter_sessions` with 30-minute expiry.  
**These tables are operational metadata; they are not the blockchain.**

---

## 4. Cryptographic transforms (exact functions)

| Symbol | Definition (C++) | Used for |
|--------|------------------|----------|
| `SHA256_hex(x)` | OpenSSL SHA-256 → lowercase hex | hashes, PoW, salts |
| `H_voter(id)` | `SHA256_hex("VOTER_SALT_" + id)` | on-chain voter identity |
| `H_fp(fp)` | `SHA256_hex("FINGERPRINT_SALT_" + fp)` | biometric stand-in |
| `H_otp(otp)` | `SHA256_hex("OTP_SALT_" + otp)` | OTP storage |
| `PUB(secret)` | `"PUB_" + SHA256_hex("VOTING_ROOT" + secret + "STABLE_ADDR")` | public address |
| `SEC(id,t)` | `"SEC_" + SHA256_hex("USER_LOGIN_" + id + t)` | registration secret (t = unix time) |
| `KDF` | `k0="VoteSys_AES_2026_Secure_Salt"; k←SHA256_hex(k) × 1000` | disk key material |
| `AES_key` | `SHA256(KDF)` → 32 raw bytes | AES-256 |
| `AES_enc(p)` | `IV←RAND_bytes(16); CT←AES-256-CBC-PKCS7(p)` | block persistence |
| `AES_dec` | Inverse; failure ⇒ tamper | load path |
| `BlockHash` | `SHA256_hex(str(index)+data+prev+ts+str(nonce))` | linkage + PoW |
| `PoW` | increment nonce until `hash[0]=='0'` | cheap work factor |
| `CT_eq(a,b)` | `CRYPTO_memcmp` if equal length | password / FP / OTP compares |

**Research note:** Flask recomputes `PUB(secret)` with the same Python `hashlib.sha256` construction for session binding, matching C++.

---

## 5. Block lifecycle — every step inside `insert_block` / disk

### 5.1 In-memory block construction

```
Input: payload bytes P (e.g. "USER_VOTE|PUB_…|Alice")
  1. Lock recursive_mutex
  2. prevHash ← tail.hash  OR  "GENESIS_HASH"
  3. index ← size
  4. timestamp ← now
  5. nonce ← 0; hash ← BlockHash(...)
  6. while hash[0] != '0': nonce++; recompute hash   // PoW
  7. Append Node to linked list; size++
  8. Update RAM indices (allowed set, OTP map, voted set, candidates, …)
  9. If not loading-from-disk:
       save_block_to_disk(...)
       broadcast GOSSIP_BLOCK to peers (if P2P enabled)
```

### 5.2 Integrity wrapper (plaintext before AES)

```text
BLK|<index>|<prevHash>|<timestamp>|<nonce>|<raw_payload>
```

### 5.3 Disk append format

```text
uint32 length N;
byte   ciphertext[N] = IV[16] || AES-256-CBC(BLK|…)
```

File: `election_data.enc` (or `election_data_<port>.enc` in multi-node mode).

### 5.4 Load / anti-tamper pipeline

For each record:

1. Read length `N`; reject if `N≤0` or `N>10_000_000`
2. Read `N` bytes; `AES_dec`
3. If decrypt fails → **`[TAMPER] cannot be decrypted`**
4. Require prefix `BLK|`; parse index, prev, ts, nonce, payload
5. Check sequential index vs expected
6. Check `prevHash` vs previous accepted block hash / genesis
7. Re-insert into RAM under `loading=true` (skips re-PoW loop / re-gossip)
8. Optional full `validate_chain()` recomputes hashes

Any edit, truncation, or block injection that breaks AES, header, index, or prevHash is **detected**, not silently accepted.

---

## 6. On-chain record catalogue (every payload type)

| Record | Format | Created by | Contains PII? |
|--------|--------|------------|---------------|
| Voter file config | `CONFIG\|VOTER_FILE\|<path>` | Admin load | Path only |
| Voting window | `CONFIG\|VOTING_DAY\|ON` or `OFF` | Admin toggle | No |
| Whitelist | `ALLOWED_VOTER\|<H_voter(id)>` | Admin load file (per line) | Hash only |
| Candidate | `OPTION\|<name>` | Admin add | Name (public) |
| Registration | `VOTER_ACCOUNT\|<H_voter>\|<PUB>\|<H_fp>` | Voter register | Hashes + public addr |
| OTP issue | `OTP\|<PUB>\|<H_otp>\|<unix_ts>` | Agent | Hash + addr + time |
| OTP spent | `OTP_USED\|<PUB>` | Voter cast (invalidate) | Addr only |
| Ballot | `USER_VOTE\|<PUB>\|<candidate>` | Voter cast | Addr + choice |
| Voted marker | implied via `USER_VOTE` / `HAS_VOTED\|` indices | Cast path | Addr only |

**Never written to the blockchain:**

- Raw fingerprint digits  
- Raw voter number (only salted hash)  
- Raw OTP digits (only salted hash)  
- Voter secret key `SEC_…`  
- Admin/agent plaintext passwords  
- Flask session tokens  

---

## 7. Operation-by-operation dataflow (research detail)

### 7.1 Admin — load voter file

**Goal:** Publish eligible voter hashes onto the chain.

```
Browser
  → POST /voting/api/admin/load-voter-file  {path:"data.txt"}
  → TLS → Cloudflare → Apache → Flask (admin session required)
  → admin binary stdin: admin / system / 1 / path / 8
C++:
  1. Authenticate admin via hashed ID/password + CRYPTO_memcmp
  2. Read data.txt lines: "<voterNum> <fingerprint>"
  3. insert_block("CONFIG|VOTER_FILE|" + path)
  4. For each line:
        h = H_voter(voterNum)
        insert_block("ALLOWED_VOTER|" + h)
        // each insert: PoW → BLK| wrap → AES → append file → optional gossip
  5. stdout success text
Flask:
  6. db_log(ADMIN, Load Voter File, path, ok, ip)
  7. JSON {ok, output}
```

**Leakage profile:** Chain stores only hashes of IDs. Raw `data.txt` remains a host file (access-controlled by OS).

---

### 7.2 Admin — add candidate

```
POST /api/admin/add-candidate {name}
  → validate: non-empty, ≤100 chars, reject | \n \r \0
  → C++: insert_block("OPTION|" + name)
```

---

### 7.3 Admin — toggle voting day

```
POST /api/admin/toggle-voting-day
  → C++ flips flag and insert_block("CONFIG|VOTING_DAY|ON" or "OFF")
Agent OTP issue and voter cast both re-load chain and refuse if OFF.
```

---

### 7.4 Voter — registration

```
Browser form: voter_num, fingerprint
POST /api/voter/register
  → C++ menu: Register
Checks:
  a) (voter_num, fingerprint) pair exists in data.txt (local file check)
  b) H_voter(id) ∈ ALLOWED_VOTER set (on-chain)
  c) not already VOTER_ACCOUNT
Then:
  secret = SEC(id, now)          // shown once to user
  pub    = PUB(secret)
  fpH    = H_fp(fingerprint)
  insert_block("VOTER_ACCOUNT|" + H_voter(id) + "|" + pub + "|" + fpH)
Response JSON includes secret_key  // custody transferred to voter
Optional local credential file: writes voter number + secret; NEVER raw fingerprint
```

**Data that leaves the server toward the browser:** secret key (necessary for later login).  
**Data that never enters the chain:** secret key, raw fingerprint, raw ID.

---

### 7.5 Agent — issue OTP

```
POST /api/agent/issue-otp {voter_num, fingerprint}
Guards (C++):
  1. Voting day ON
  2. Voter registered (VOTER_ACCOUNT exists)
  3. H_fp(entered) CT_eq stored H_fp
  4. !has_voted(pub)
  5. !otp_already_used(pub)
  6. No unexpired OTP (<300s) still active
Then:
  otp = 6 digits from RAND_bytes
  insert_block("OTP|" + pub + "|" + H_otp(otp) + "|" + unix_ts)
Stdout: "OTP issued: <digits>"   // Flask parses and returns JSON.otp
```

**Wire exposure:** OTP digits travel HTTPS to the agent browser (polling booth assumption).  
**Disk exposure:** only `H_otp`.

---

### 7.6 Voter — cast vote (critical path)

```
POST /api/voter/cast-vote
  Cookie session → recover secret_key
  Body: otp, candidate_index, fingerprint
  → C++ login(secret, fp) then Cast Vote menu
Guards:
  1. Account exists: PUB(secret) matches VOTER_ACCOUNT with H_fp
  2. !has_voted(pub) after fresh load_blockchain()
  3. Voting day ON
  4. Latest OTP exists for pub
  5. !OTP_USED
  6. CT_eq(H_otp(entered), stored_hash)
  7. age(otp_ts) ≤ 300 seconds
  8. candidate_index in range
Atomic intent:
  9. invalidate_otp(pub) → insert OTP_USED|pub   (before ballot)
 10. insert_block("USER_VOTE|" + pub + "|" + candidateName)
 11. idx_voted ← pub   (anti double-vote)
```

**Resulting chain evidence:** hashed OTP history + public-address ballot + spent-OTP marker.  
**Not on chain:** which human name corresponds to pub (unless adversary already maps registration out-of-band).

---

### 7.7 Voter — verify my vote

```
POST /api/voter/verify
  → C++ verify_my_vote(secret)
  Scans decrypted chain for USER_VOTE|PUB(secret)|…
  Returns block index, hash, timestamp, candidate to stdout → JSON.output
```

---

### 7.8 Public / admin results

```
Admin menu "View Live Results" / public_results API
  Decrypt/scan USER_VOTE records; tally by candidate; ASCII bars in C++ stdout
  Flask parse_results() → JSON map {candidate: count}
```

---

### 7.9 Integrity audit

```
POST /api/admin/verify-integrity / audit
  Re-read file, decrypt each block, check linkage / describe records
  OTP hashes masked in human audit text
```

---

## 8. P2P blockchain connectivity dataflow

### 8.1 Enablement

```bash
./admin --port 9011
./voter --port 9012 --peers 192.168.0.114:9011
./agent --port 9013 --peers 192.168.0.114:9011,10.0.0.5:9012
```

- Listen: `0.0.0.0:port`, `SO_REUSEADDR`
- Peer syntax: `9002` ⇒ `127.0.0.1:9002`, or `host:port` for remote
- Per-node file: `election_data_<port>.enc`

### 8.2 Message types (newline-delimited TCP)

| Message | Direction | Meaning |
|---------|-----------|---------|
| `SYNC_REQ` | A→B | Ask peer chain length |
| `SYNC_RESP\|N` | B→A | Peer size = N |
| `BLOCK_REQ\|i` | A→B | Request block index i |
| `BLOCK_RESP\|i\|prev\|hex(ts)\|nonce\|hex(data)` | B→A | Deliver block fields |
| `GOSSIP_BLOCK\|…` (same fields) | A→all | Announce newly mined local block |

### 8.3 Acceptance rules on receive

1. Parse fields; decode hex timestamp/data  
2. Accept only if `index == local_size`  
3. `prevHash` must equal local tip hash (or genesis)  
4. Recomputed hash must satisfy PoW (`hash[0]=='0'`)  
5. Then insert + save; if `BLOCK_RESP`, request `i+1`  
6. Oversized streams (>1 MB) disconnected  

**Web UI note:** production Flask bridge runs binaries **without** `--port` by default ⇒ single-node authoritative encrypted file. Multi-node experiments should run explicit P2P processes (avoid port clash with other services, e.g. MQTT on `:9001` on this host — use `9011+`).

---

## 9. Anti-leakage matrix (for threat / privacy section)

| Data element | Browser | HTTPS wire | Flask memory/session | SQLite log | C++ RAM | Blockchain file | P2P frames |
|--------------|---------|------------|----------------------|------------|---------|-----------------|------------|
| Raw fingerprint | typed | TLS | transient request | **no** | transient | **hash only** | hash inside payload if gossiped as account/OTP contexts |
| Raw voter ID | typed | TLS | transient | may appear in activity `details` | transient | **hash only** | same |
| Secret key | shown once / stored by user | TLS on login | voter session row | **no** | transient | **never** | **never** |
| OTP digits | agent+voter UI | TLS | transient | **no** | transient | **hash only** | hash in `OTP\|` |
| Vote choice | selected | TLS | transient | cand index in log | transient | `USER_VOTE` plaintext candidate + pub | gossip of that record |
| Admin password | typed | TLS | transient | fail/success only | hashed compare | **never** | **never** |
| AES disk key | no | no | no | no | derived in process | not stored as plaintext key file | no |
| Session token | HttpOnly cookie | TLS | yes | token tables | no | no | no |

**Activity log caveat for papers:** `db_log` may store voter numbers or candidate indices as operational audit strings. That is **web-tier telemetry**, separate from the cryptographic ledger. Harden or redact for stronger privacy claims.

---

## 10. Anti-tampering matrix

| Attack | Detection / prevention |
|--------|------------------------|
| Hex-edit `election_data.enc` | AES padding/auth failure on decrypt |
| Truncate file mid-record | length read fails / incomplete ciphertext |
| Delete middle block | index discontinuity |
| Reorder blocks | prevHash mismatch |
| Inject forged `USER_VOTE` | prevHash / PoW / decrypt failure |
| Replay old OTP | expiry 300s + `OTP_USED` |
| Double ballot | `has_voted` after reload + voted index |
| Candidate delimiter injection | reject `\|` and control chars in Flask + C++ |
| Password timing oracle | `CRYPTO_memcmp` |
| Brute API | Flask-Limiter |
| Session fixation / XSS cookie theft | HttpOnly, SameSite, short TTL, path `/voting` |
| Direct WAN hit on Flask | bound to `127.0.0.1` in systemd |
| Malicious P2P peer | stream cap + strict block acceptance |
| Demo attacker tool | `attacker.cpp` intentionally corrupts file to demonstrate detection |

---

## 11. Trust boundaries (draw this in papers)

```
┌────────────────────────────────────────────────────────────┐
│ TRUST BOUNDARY A — Untrusted Internet                      │
│  Browsers, Cloudflare edge                                 │
│  Protection: TLS, rate limits, session cookies             │
└───────────────────────────┬────────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────────┐
│ TRUST BOUNDARY B — Server Host (Ubuntu)                    │
│  Apache, Flask, SQLite, C++ binaries, election_data.enc    │
│  Compromise of host ⇒ AES key derivation + data.txt risk   │
│  (educational KDF salt is not HSM-backed)                  │
└───────────────────────────┬────────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────────┐
│ TRUST BOUNDARY C — Cryptographic Ledger                    │
│  Linked encrypted blocks; public verifiability of linkage  │
│  Privacy via hashing; integrity via AES+hash+prevHash+PoW  │
└────────────────────────────────────────────────────────────┘
```

---

## 12. Deployment dataflow (production mapping)

| Item | Value |
|------|--------|
| Public URL | `https://veloraa.eu.cc/voting/` |
| Origin host | `192.168.0.114` (Ubuntu) |
| App directory | `/home/rahat/Blockchain_voting` |
| Process | systemd `natvote` → `venv/bin/python app.py` |
| Bind | `VOTING_HOST=127.0.0.1` `VOTING_PORT=5000` `VOTING_URL_PREFIX=/voting` |
| Proxy | Apache `ProxyPass /voting` ↔ Flask |
| Health | `GET /voting/api/status` |
| Binaries | Linux `admin` `agent` `voter` from `build_linux.sh` |

Helpers: `deploy/apache-voting.conf`, `deploy/natvote.service`, `deploy/remote_setup.sh`.

---

## 13. Build & local run (engineering)

```bash
# Linux core
./build_linux.sh

# Web
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export VOTING_URL_PREFIX=/voting VOTING_HOST=0.0.0.0
python app.py
```

Demo credentials: Admin `admin`/`system`, Agent `agent`/`agentpass`.  
Voter file sample: `data.txt` lines `BD001 1234`.

---

## 14. Suggested paper narrative (using this README)

1. **Introduction** — electronic voting threats (tampering, leakage, centralization).  
2. **Related work** — blockchain e-voting surveys.  
3. **System design** — cite §1 layers + §2 network hops.  
4. **Protocol** — cite §7 operation flows + §6 record types.  
5. **Cryptography** — cite §4 transforms + §5 block lifecycle.  
6. **Security analysis** — cite §9 leakage matrix + §10 tamper matrix + §11 trust boundaries.  
7. **Implementation** — Flask bridge, C++ core, `/voting` deployment (§12).  
8. **Limitations** — educational KDF/credentials; P2P frames not TLS; activity-log redaction; single-node web default (§15).  
9. **Conclusion** — integrity via encrypted linked ledger; network confidentiality via HTTPS; privacy via salted hashes.

---

## 15. Known limitations (must disclose in research)

1. Compiled-in demo credential hashes.  
2. AES key derived from fixed educational salt (not per-election HSM secret).  
3. P2P gossip framing is plaintext TCP (protect with trusted LAN/VPN).  
4. Web deployment is single-node unless extra `--port/--peers` processes run.  
5. Candidate names and public addresses on ballots are readable after decryption with the system key.  
6. `attacker` tool is educational only.  
7. Not a certified national election system.

---

## 16. Project layout

```text
core.cpp / admin.cpp / agent.cpp / voter.cpp / attacker.cpp
app.py, static/, templates/
build_linux.sh, build.sh, data.txt, requirements.txt
deploy/  (Apache + systemd)
```

---

## License / intent

Educational blockchain voting research and demonstration. Tamper tools exist only to **prove detection**, not to enable fraud.
