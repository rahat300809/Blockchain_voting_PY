# NatVote — এটা কি “Proper Blockchain Voting”? এবং কিভাবে কাজ করে (বাংলা)

## ১) সোজা উত্তর — কি বলতে পারবেন?

### ✅ বলতে পারবেন (সঠিক / গবেষণা-উপযোগী)
- **“Blockchain-based electronic voting system”**
- **“Private / permissioned application-level blockchain voting”**
- **“Hash-linked encrypted ledger with multi-node P2P sync”**

কারণ সিস্টেমে আছে:
- ব্লক → আগের ব্লকের হ্যাশ (`prevHash`) দিয়ে লিংক
- **SHA-256** + proof-of-work
- ডিস্কে **AES-256-CBC** এনক্রিপশন
- ভোট/OTP/আইডি কাঁচা না রেখে **salted hash**
- ওয়েব লেয়ারে একাধিক নোড **P2P gossip/sync** (seed daemon + admin/agent/voter নোড)

### ❌ অতিরিক্ত দাবি করবেন না
- “Bitcoin / Ethereum এর মতো **public decentralized** জাতীয় নির্বাচন সিস্টেম”
- “বিশ্বের যেকোনো নোড Byzantine-fault-tolerant consensus চালায়”
- “কোনো কেন্দ্রীয় সার্ভার ছাড়াই সম্পূর্ণ trustless”

**কেন?** এটি **permissioned private blockchain** — বিশ্বস্ত অপারেটরের হোস্টে চলে; কী-ডেরিভেশন শিক্ষামূলক; প্রোডাকশন HSM/জাতীয় সার্টিফিকেশন নেই।

**পেপারে সেফ বাক্য (ইংরেজি):**  
> *We present a permissioned, application-level blockchain voting prototype with AES-256 encrypted linked blocks, salted identity hashing, HTTPS network transport, and multi-node P2P ledger synchronization.*

---

## ২) পুরো সিস্টেম কিভাবে কাজ করে (সহজ ভাষায়)

কল্পনা করুন তিনটা স্তর:

1. **ইন্টারনেট (HTTPS)** — ভোটার/অ্যাডমিন ব্রাউজার  
2. **ওয়েব সার্ভার (Flask)** — ফর্ম/API, সেশন, রেট লিমিট  
3. **ব্লকচেইন কোর (C++)** — আসল লেজার; এনক্রিপ্টেড ব্লক ফাইল

```
ব্রাউজার ──HTTPS──▶ Cloudflare ──▶ Apache /voting
                                      │
                                      ▼
                                   Flask API
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
                 admin নোড         agent নোড         voter নোড
                    └──────────▶ P2P seed (9011) ◀──────┘
                                      │
                                      ▼
                         election_data_*.enc (AES-256)
```

### ধাপে ধাপে নির্বাচন

1. **Admin** লগইন → `data.txt` লোড → প্রত্যেক ভোটার ID-এর **হ্যাশ** চেইনে যায় (`ALLOWED_VOTER`)  
2. Admin প্রার্থী যোগ করে (`OPTION|নাম`) → Voting Day **ON**  
3. **Voter** রেজিস্টার → secret key পায় (চেইনে **কখনো** যায় না) → চেইনে থাকে শুধু পাবলিক অ্যাড্রেস + FP হ্যাশ  
4. **Agent** আঙুলের ছাপ মিলিয়ে **OTP** দেয় → চেইনে OTP-এর **হ্যাশ**  
5. Voter OTP দিয়ে ভোট দেয় → আগে OTP ব্যয় (`OTP_USED`) → তারপর `USER_VOTE|পাবলিক|প্রার্থী`  
6. রেজাল্ট/অডিট চেইন ডিক্রিপ্ট করে গুনে

### ডাটা লিক কীভাবে আটকানো

| জিনিস | চেইনে কী থাকে |
|--------|----------------|
| ভোটার নম্বর | salted SHA-256 হ্যাশ |
| Fingerprint | salted SHA-256 হ্যাশ |
| OTP | salted SHA-256 হ্যাশ |
| Secret key | **চেইনে নেই** |
| পাসওয়ার্ড | **চেইনে নেই** |
| ভোট | পাবলিক অ্যাড্রেস + প্রার্থীর নাম (এনক্রিপ্টেড ব্লকের ভিতরে) |

নেটওয়ার্কে পাবলিক URL = **HTTPS** (`veloraa.eu.cc/voting`).

### ট্যাম্পার ধরা

কেউ `election_data_*.enc` ফাইল এডিট করলে:
- AES ডিক্রিপ্ট ফেল, বা
- `prevHash` মিলবে না, বা
- ব্লক ইনডেক্স ভাঙবে  

→ সিস্টেম **TAMPER** ধরে।

---

## ৩) “সমাধান” এর পর নতুন P2P মডেল (v4.1)

আগে ওয়েব পাথ প্রায় **এক নোড** ছিল। এখন:

| প্রসেস | পোর্ট | কাজ |
|--------|------|-----|
| `natvote-p2p` (daemon) | **9011** | সবসময় চালু seed; গসিপ ধরে রাখে |
| Admin subprocess | 9012 | সিড থেকে সিঙ্ক → লেখে → গসিপ |
| Agent subprocess | 9013 | একই |
| Voter subprocess | 9014 | একই |

এতে বলা যায়: **মাল্টি-নোড পারমিশন্ড ব্লকচেইন সিঙ্ক** চালু আছে।

---

## ৪) লাইভ লিংক

- সাইট: https://veloraa.eu.cc/voting/  
- Admin: `admin` / `system`  
- Agent: `agent` / `agentpass`  

---

## ৫) গবেষণা পেপারে লিখার টিপস

1. Title/Abstract-এ **permissioned / private blockchain** লিখুন।  
2. Security section-এ HTTPS + AES-256 + hash-chain + P2P sync আলাদা করে ব্যাখ্যা করুন।  
3. Limitation-এ লিখুন: educational key derivation, trusted operator host, not public PoW consensus like Bitcoin.  
4. Contribution: end-to-end prototype with web UI + C++ ledger + anti-leak hashing + multi-node sync.
