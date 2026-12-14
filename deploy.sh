#!/usr/bin/env bash
set -euo pipefail

VPS_IP="${VPS_IP:?Set VPS_IP (e.g. export VPS_IP=1.2.3.4)}"
VPS_USER="${VPS_USER:-ubuntu}"
DOMAIN="${DOMAIN:?Set DOMAIN (e.g. export DOMAIN=hbkmi.example.com)}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519}"
SSH_OPTS="-i $SSH_KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"

ROOT_HOST="root@$VPS_IP"
APP_HOST="$VPS_USER@$VPS_IP"
REMOTE_DIR="/srv/hb-kmi"
PORT="8095"
PIN="${HBKMI_PIN:-3030}"

echo "==> Ensuring $REMOTE_DIR exists and is owned by $VPS_USER"
ssh $SSH_OPTS "$ROOT_HOST" "mkdir -p $REMOTE_DIR/data && chown -R $VPS_USER:$VPS_USER $REMOTE_DIR"

echo "==> Syncing app files via rsync"
rsync -avz --delete \
  -e "ssh $SSH_OPTS" \
  --exclude ".git/" \
  --exclude ".venv/" \
  --exclude ".pytest_cache/" \
  --exclude "__pycache__/" \
  --exclude ".ruff_cache/" \
  --exclude "data/hbkmi.db*" \
  --exclude ".env" \
  ./ "$APP_HOST:$REMOTE_DIR/"

echo "==> Installing Python dependencies as $VPS_USER"
ssh $SSH_OPTS "$APP_HOST" bash -s <<EOF
set -euo pipefail
export PATH="\$HOME/.local/bin:\$PATH"
cd "$REMOTE_DIR"

if [ ! -f .env ]; then
  SECRET=\$(python3 -c 'import secrets; print(secrets.token_hex(32))')
  cat > .env <<ENVEOF
HBKMI_PIN=$PIN
HBKMI_SECRET=\$SECRET
HBKMI_DB_PATH=$REMOTE_DIR/data/hbkmi.db
ENVEOF
  chmod 600 .env
fi

uv sync --frozen --no-dev
EOF

echo "==> Configuring systemd service + Nginx + TLS"
ssh $SSH_OPTS "$ROOT_HOST" bash -s <<EOF
set -euo pipefail

cat > /etc/systemd/system/hbkmi.service <<UNIT
[Unit]
Description=HB Kmi Birthday Olympics Webapp
After=network.target

[Service]
Type=simple
User=$VPS_USER
Group=$VPS_USER
WorkingDirectory=$REMOTE_DIR
EnvironmentFile=$REMOTE_DIR/.env
ExecStart=$REMOTE_DIR/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port $PORT --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable hbkmi.service
systemctl restart hbkmi.service

if [ ! -f /etc/nginx/sites-available/hbkmi ]; then
  cat > /etc/nginx/sites-available/hbkmi <<NGINX
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN;

    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \\\$host;
        proxy_set_header X-Real-IP \\\$remote_addr;
        proxy_set_header X-Forwarded-For \\\$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \\\$scheme;
    }
}
NGINX
  ln -sf /etc/nginx/sites-available/hbkmi /etc/nginx/sites-enabled/hbkmi
  nginx -t
  systemctl reload nginx
fi

if [ ! -d "/etc/letsencrypt/live/$DOMAIN" ]; then
  if dig +short "$DOMAIN" | grep -q "$VPS_IP"; then
    echo "==> Requesting Let's Encrypt TLS certificate for $DOMAIN"
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --redirect
  else
    echo "WARN: DNS A record $DOMAIN -> $VPS_IP not live yet; skipping certbot for now."
  fi
fi

sleep 2
systemctl is-active hbkmi.service
curl -fsS http://127.0.0.1:$PORT/api/health
echo ""
echo "==> Deployed!"
EOF
