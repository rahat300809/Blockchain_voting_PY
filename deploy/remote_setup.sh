#!/bin/bash
# Run ON the Ubuntu server after files are copied to ~/Blockchain_voting
set -euo pipefail

APP_DIR="${HOME}/Blockchain_voting"
cd "$APP_DIR"

echo "==> Installing system packages"
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip build-essential g++ libssl-dev pkg-config apache2

echo "==> Building C++ blockchain binaries"
chmod +x build_linux.sh
./build_linux.sh

echo "==> Python venv + deps"
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt gunicorn

# Persistent secret for sessions
if [ ! -f .env.secret ]; then
  python3 -c 'import secrets; print(secrets.token_hex(32))' > .env.secret
fi
SECRET=$(cat .env.secret)

echo "==> Writing systemd unit"
sudo tee /etc/systemd/system/natvote.service >/dev/null <<EOF
[Unit]
Description=NatVote Blockchain Voting System
After=network.target

[Service]
Type=simple
User=$USER
Group=$USER
WorkingDirectory=$APP_DIR
Environment=VOTING_HOST=127.0.0.1
Environment=VOTING_PORT=5000
Environment=VOTING_URL_PREFIX=/voting
Environment=VOTING_SECRET_KEY=$SECRET
ExecStart=$APP_DIR/venv/bin/python app.py
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

echo "==> Apache reverse proxy /voting"
sudo a2enmod proxy proxy_http headers rewrite
sudo cp "$APP_DIR/deploy/apache-voting.conf" /etc/apache2/conf-available/voting.conf
sudo a2enconf voting

echo "==> Opening local firewall for P2P (optional LAN peers)"
if command -v ufw >/dev/null 2>&1; then
  sudo ufw allow 9001:9010/tcp || true
fi

echo "==> Starting services"
sudo systemctl daemon-reload
sudo systemctl enable --now natvote
sudo systemctl reload apache2

echo ""
echo ">>> Done."
echo "    LAN:    http://192.168.0.114/voting/"
echo "    Public: https://veloraa.eu.cc/voting/"
echo "    Status: sudo systemctl status natvote"
curl -sS "http://127.0.0.1:5000/voting/api/status" || true
echo
