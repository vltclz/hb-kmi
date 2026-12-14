#!/usr/bin/env bash
set -euo pipefail

VPS_IP="${VPS_IP:?Set VPS_IP (e.g. export VPS_IP=1.2.3.4)}"
DOMAIN="${DOMAIN:?Set DOMAIN (e.g. export DOMAIN=hbkmi.example.com)}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519}"
SSH_OPTS="-i $SSH_KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
ROOT_HOST="root@$VPS_IP"

echo "==> Removing HB Kmi completely from $ROOT_HOST..."
ssh $SSH_OPTS "$ROOT_HOST" bash -s <<EOF
set -euo pipefail
systemctl stop hbkmi.service 2>/dev/null || true
systemctl disable hbkmi.service 2>/dev/null || true
rm -f /etc/systemd/system/hbkmi.service
systemctl daemon-reload

rm -f /etc/nginx/sites-enabled/hbkmi /etc/nginx/sites-available/hbkmi
nginx -t && systemctl reload nginx

if [ -d "/etc/letsencrypt/live/$DOMAIN" ]; then
  certbot delete --cert-name "$DOMAIN" --non-interactive || true
fi

rm -rf /srv/hb-kmi
echo "==> All traces of hb-kmi removed from VPS!"
EOF
