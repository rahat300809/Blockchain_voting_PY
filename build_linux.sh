#!/bin/bash
# Build blockchain voting binaries on Ubuntu/Debian
set -eu
cd "$(dirname "$0")"

echo ">>> Building with system OpenSSL..."
FLAGS="-std=c++17 -O2 -pthread -lssl -lcrypto"

echo "[1/3] Building admin ..."
g++ admin.cpp -o admin $FLAGS

echo "[2/3] Building agent ..."
g++ agent.cpp -o agent $FLAGS

echo "[3/3] Building voter ..."
g++ voter.cpp -o voter $FLAGS

chmod +x admin agent voter
echo ">>> Linux build complete."
ls -lh admin agent voter
