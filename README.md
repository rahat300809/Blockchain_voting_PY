# 🗳️ Blockchain-Based Voting System — C++ Backend

<p align="center">
  <img src="https://img.shields.io/badge/version-3.0-blue?style=flat-square" />
  <img src="https://img.shields.io/badge/language-C++17-orange?style=flat-square" />
  <img src="https://img.shields.io/badge/crypto-AES--256%20%2B%20SHA--256-green?style=flat-square" />
  <img src="https://img.shields.io/badge/network-P2P%20Distributed-purple?style=flat-square" />
  <img src="https://img.shields.io/badge/platform-Windows-blue?style=flat-square" />
</p>

A decentralized, cryptographically secure, blockchain-based electronic voting system written in **C++17**. Supports multi-node P2P synchronization, AES-256 encryption, SHA-256 hashing with proof-of-work, OTP-gated voting, fingerprint verification, and live audit trails.

---

## 📋 Table of Contents

- [Features](#-features)
- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Prerequisites](#-prerequisites)
- [Build Instructions](#-build-instructions)
- [Usage Guide](#-usage-guide)
- [P2P Multi-Node Setup](#-p2p-multi-node-setup)
- [Blockchain Record Types](#-blockchain-record-types)
- [Security Design](#-security-design)
- [Changelog](#-changelog)
- [Known Limitations](#-known-limitations)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔐 **AES-256-CBC Encryption** | Every block on disk is encrypted with a derived 256-bit key |
| 🔑 **SHA-256 Proof-of-Work** | Each block must have a hash starting with `0` |
| 🌐 **P2P Distributed Network** | Multiple nodes sync and gossip blocks in real time over TCP |
| 🧵 **Thread-Safe** | All blockchain operations protected by `recursive_mutex` |
| 🧬 **Fingerprint Verification** | Voters verified by fingerprint hash before OTP is issued |
| 🔢 **OTP-Gated Voting** | 6-digit time-limited OTP required to cast a vote |
| 🗳️ **Vote Verification** | Voters can prove their vote is on the blockchain by secret key |
| 📋 **Full Audit Ledger** | Block-by-block decoded dump, exportable to file |
| 📅 **Voting Day Toggle** | Admin opens/closes the voting window; agent and voter enforce it |
| 📊 **Live Results** | ASCII bar chart results with per-candidate tallies |
| 🛡️ **Tamper Detection** | Index gaps, prevHash mismatches, and failed decryption all detected |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                    SYSTEM OVERVIEW                               │
├─────────────┬─────────────────┬─────────────────────────────────┤
│  admin.exe  │   agent.exe     │         voter.exe               │
│  ─────────  │  ──────────     │         ──────────              │
│  Admin      │  Polling Agent  │  Voter Registration / Login     │
│  Dashboard  │  Issues OTPs    │  Cast & Verify Vote             │
└──────┬──────┴────────┬────────┴──────────┬──────────────────────┘
       │               │                   │
       └───────────────┴───────────────────┘
                       │
              ┌────────▼──────────┐
              │    core.cpp       │
              │  ─────────────── │
              │  Blockchain class │
              │  P2P Network      │
              │  AES-256 Crypto   │
              │  SHA-256 PoW      │
              │  Mutex Locking    │
              └────────┬──────────┘
                       │
              ┌────────▼──────────┐
              │  election_data.enc│
              │  (AES-256 file)   │
              └───────────────────┘
```

### P2P Network Topology

```
  admin.exe          voter.exe           agent.exe
  --port 9001  <──>  --port 9002  <──>  --port 9003
       │                  │                  │
       └──────────────────┴──────────────────┘
              Gossip Protocol (TCP/127.0.0.1)
              New block → broadcast to all peers
              On connect → SYNC_REQ → BLOCK_REQ loop
```

### Blockchain Structure

```
 GENESIS_HASH
      │
 ┌────▼──────────────────────────────────────┐
 │ Block 0                                   │
 │  index     : 0                            │
 │  data      : CONFIG|VOTER_FILE|data.txt   │  ← AES-256 encrypted on disk
 │  prev_hash : GENESIS_HASH                 │
 │  timestamp : Mon Aug 10 23:05:01 2026     │
 │  nonce     : 47   (proof-of-work)         │
 │  hash      : 0a3f...  (starts with '0')   │
 └────┬──────────────────────────────────────┘
      │
 ┌────▼──────────────────────────────────────┐
 │ Block 1                                   │
 │  data : ALLOWED_VOTER|sha256(VOTER_SALT_…)│
 └────┬──────────────────────────────────────┘
      │  ... (more blocks)
```

---

## 📁 Project Structure

```
📦 Blockchain-Based-voting-system_backend_cpp/
├── core.cpp            ← Main library: Blockchain, Wallet, all logic
├── admin.cpp           ← Admin entry point
├── agent.cpp           ← Polling Agent entry point
├── voter.cpp           ← Voter entry point
├── attacker.cpp        ← Educational tamper-demo tool
├── data.txt            ← Voter registry (ID + fingerprint pairs)
├── build.sh            ← Build script (MinGW / Git Bash)
├── election_data.enc   ← AES-256 encrypted blockchain file (runtime)
└── README.md           ← This file
```

---

## ⚙️ Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| **g++ / MinGW-w64** | 10.3.0+ | TDM-GCC or official MinGW |
| **OpenSSL** | 3.x (mingw64) | Extracted to `F:/software/Blockchain/openssl_extracted/mingw64` |
| **Windows** | 10 / 11 | Uses Winsock2 for P2P |
| **C++ Standard** | C++17 | Required for structured bindings, `<filesystem>` etc. |

### OpenSSL Setup
Download OpenSSL pre-built for MinGW from [slproweb.com](https://slproweb.com/products/Win32OpenSSL.html) or extract the mingw64 build. Adjust the paths in `build.sh` to match your installation.

---

## 🔨 Build Instructions

### Option 1: Git Bash / MSYS2
```bash
chmod +x build.sh
./build.sh
```

### Option 2: PowerShell (manual)
```powershell
$INC = "F:/software/Blockchain/openssl_extracted/mingw64/include"
$LIB = "F:/software/Blockchain/openssl_extracted/mingw64/lib"
$FLAGS = "-std=c++17 -I`"$INC`" -L`"$LIB`" -lssl -lcrypto -lws2_32 -lgdi32 -lcrypt32 -lpthread -O2"

g++ core.cpp  -o core.exe  $FLAGS
g++ admin.cpp -o admin.exe $FLAGS
g++ agent.cpp -o agent.exe $FLAGS
g++ voter.cpp -o voter.exe $FLAGS
```

---

## 🚀 Usage Guide

### Step-by-step Single-Node Workflow

#### 1. Admin: Setup
```
> admin.exe
  Login:  ID = admin  |  Password = system

  [1] Load Voter File    → Enter: data.txt
  [2] Add Candidate      → e.g., Alice
  [2] Add Candidate      → e.g., Bob
  [6] Toggle Voting Day  → Turn ON
```

#### 2. Voter: Registration
```
> voter.exe
  [1] Register
      Voter Number         : BD001
      Fingerprint (4-digit): 1234

  → System prints YOUR SECRET KEY — save it!
```

#### 3. Agent: Issue OTP
```
> agent.exe
  Login:  ID = agent  |  Password = agentpass

  [1] Issue OTP
      Voter Number   : BD001
      Fingerprint    : 1234

  → System prints 6-digit OTP (valid 5 minutes)
```

#### 4. Voter: Cast Vote
```
> voter.exe
  [2] Login
      Secret Key  : <your secret key>
      Fingerprint : 1234

  [1] Cast Vote
      Enter OTP   : <OTP from agent>
      Select      : 1. Alice  / 2. Bob

  [3] Verify My Vote on Blockchain
      → Shows block index, hash, timestamp, candidate
```

#### 5. Admin: View Results
```
> admin.exe
  [3] View Live Results
      Alice : ##### 5 votes
      Bob   : ##    2 votes
      Leader: Alice (5 votes)

  [7] Audit Full Blockchain Ledger
      → Full decoded block-by-block dump
      → Option to save to file
```

### Voter File Format (`data.txt`)
Each line: `<VoterID> <Fingerprint>`
```
BD001 1234
BD002 5678
BD003 9012
BD004 3456
BD005 7890
```

---

## 🌐 P2P Multi-Node Setup

Run multiple nodes across machines or terminals. Each node listens for peers and propagates new blocks automatically.

```bash
# Terminal 1 — Node A (port 9001, no peers yet)
admin.exe --port 9001

# Terminal 2 — Node B (port 9002, connects to A)
voter.exe --port 9002 --peers 9001

# Terminal 3 — Node C (port 9003, connects to A and B)
agent.exe --port 9003 --peers 9001,9002
```

- Each node gets its **own blockchain file**: `election_data_<port>.enc`
- On startup: automatically syncs missing blocks from peers (`SYNC_REQ → BLOCK_REQ loop`)
- On new block: gossiped to all connected peers (`GOSSIP_BLOCK`)
- Fork detection: if a peer sends a block with a mismatched `prevHash`, it is rejected

---

## 📦 Blockchain Record Types

| Record Prefix | Format | Description |
|---------------|--------|-------------|
| `CONFIG\|VOTER_FILE\|` | `CONFIG\|VOTER_FILE\|<path>` | Voter file path config |
| `CONFIG\|VOTING_DAY\|` | `CONFIG\|VOTING_DAY\|ON\|OFF` | Voting window state |
| `ALLOWED_VOTER\|` | `ALLOWED_VOTER\|<id_hash>` | Voter whitelisted by admin |
| `VOTER_ACCOUNT\|` | `VOTER_ACCOUNT\|<id_hash>\|<pub_addr>\|<fp_hash>` | Registered voter account |
| `OTP\|` | `OTP\|<pub_addr>\|<otp_value>\|<unix_time>` | Time-limited OTP issued |
| `USER_VOTE\|` | `USER_VOTE\|<pub_addr>\|<candidate_name>` | Verifiable vote record |
| `HAS_VOTED\|` | `HAS_VOTED\|<pub_addr>` | Anti-double-vote marker |
| `OPTION\|` | `OPTION\|<candidate_name>` | Candidate registration |

All records are stored encrypted inside `BLK|<idx>|<prevHash>|<ts>|<nonce>|<payload>` wrappers.

---

## 🔒 Security Design

### Encryption
- **Algorithm**: AES-256-CBC (OpenSSL EVP)
- **Key**: SHA-256 of a fixed seed, iterated 1000 times (KDF)
- **IV**: Randomly generated per block via `RAND_bytes()`, prepended to ciphertext
- **Disk format**: `[4-byte length][AES-256 ciphertext]` repeated

### Hashing
- **Algorithm**: SHA-256 (OpenSSL)
- **Block hash**: `SHA256(index + data + prevHash + timestamp + nonce)`
- **Proof-of-Work**: nonce incremented until `hash[0] == '0'`
- **Voter ID hash**: `SHA256("VOTER_SALT_" + id)`
- **Fingerprint hash**: `SHA256("FINGERPRINT_SALT_" + fingerprint)`
- **Vote hash**: `SHA256("VOTE_SALT_" + candidate)` (anonymous votes)

### Tamper Detection
On every `load_blockchain()` and `validate_chain()`:
1. **Decryption failure** → block marked as tampered
2. **Index gap** → deleted or injected block detected
3. **prevHash mismatch** → chain linkage broken, forgery detected
4. **No BLK| header** → old-format or injected block detected

### Identity Model
```
Voter ID (plain) ──SHA256──▶ Voter Hash (stored in chain)
                                      │
Fingerprint ─────SHA256──▶ FP Hash ───▶ Verified at OTP stage
                                      │
Secret Key ──────SHA256──▶ Public Address ──▶ Used for voting + verification
```

---

## 📜 Changelog

### v3.0 — 2026-08-10 (Current)
**Major release: P2P networking + thread safety + vote verification**

#### New Features
- 🌐 **P2P Distributed Network** — `--port` and `--peers` CLI flags; nodes gossip new blocks
- 🧵 **Thread-Safe Blockchain** — all methods guarded by `recursive_mutex`
- 📅 **Voting Day Toggle** — admin opens/closes election window (stored on-chain)
- ✅ **Vote Verification** — `verify_my_vote()` — voter proves vote by secret key
- 📋 **Audit Ledger** — `audit_ledger()` — full block-by-block decoded dump with file export
- 🆕 **`USER_VOTE|` record** — non-anonymous vote record enabling verification
- 🛡️ **Agent pre-vote guard** — agent cannot issue OTP to already-voted voter
- 📊 **ASCII bar chart** — live results now displayed as visual bars
- 🔢 **Candidate input sanitized** — `|` character rejected in candidate names
- 📁 **Per-node blockchain files** — `election_data_<port>.enc` when using P2P

#### Bug Fixes
- Fixed **double-vote race**: `has_voted()` re-checked after `load_blockchain()`
- Fixed **Wallet memory leak**: replaced `new Wallet()` with stack object `Wallet w()`
- Fixed **repeated blockchain reload in voter.cpp** loop (BUG-05)
- Fixed **AES label**: banner now correctly says AES-256 (was AES-128)
- All three entry points (`admin.cpp`, `agent.cpp`, `voter.cpp`) updated to pass `argc/argv`

---

### v2.0 — 2026-07-29
**Integrity metadata embedded in each block**

- Added `BLK|index|prevHash|timestamp|nonce|data` integrity header inside every encrypted block
- On load: verifies sequential index + prevHash linkage for every block
- `validate_chain()` re-reads from disk and recomputes all hashes
- Attacker demo tool (`attacker.cpp`) added for educational tamper demonstration

---

### v1.0 — 2026-05-25
**Initial release**

- Blockchain linked list with SHA-256 hashing
- AES-256-CBC encryption of blockchain file
- Admin, Agent, Voter roles with separate executables
- OTP-based voting gate with 5-minute expiry
- Fingerprint hash verification
- Voter file loading and whitelisting

---

## ⚠️ Known Limitations

| Limitation | Impact | Priority Fix |
|------------|--------|--------------|
| Hardcoded admin/agent passwords in source | Anyone with source has credentials | HIGH |
| Encryption key derived from hardcoded seed | Key is not a true secret | HIGH |
| No file locking across processes | Concurrent writes can corrupt data | MEDIUM |
| OTP stored in plaintext inside block | Readable if key is known | MEDIUM |
| P2P only on localhost (127.0.0.1) | No remote network support yet | LOW |
| `#define main original_main` pattern | Non-standard, fragile | LOW |

---

## 👨‍💻 Author

**MD. RAHAT MAHAMUD**  
GitHub: [@rahat300809](https://github.com/rahat300809)

---

## 📄 License

This project is for **educational purposes only**. The attacker simulation tool (`attacker.cpp`) is included strictly to demonstrate blockchain tamper detection — not for malicious use.
