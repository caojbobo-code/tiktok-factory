#!/usr/bin/env bash
# Zero-downtime isolated deployment of D-shop (`jackcao.vnoms88.cfd`) on Singapore server (43.134.88.201)
# NEVER restarts DDingERP Pro (`ddingerp-pro-app`/`ddingerp-postgres`), B-shop (`kimcat-*`), or C-shop (`gncn-*`).
set -euo pipefail

DOMAIN="jackcao.vnoms88.cfd"
SITE_DIR="/var/www/jackcao_corp_site"
ENV_FILE="/etc/jackcao_sandbox.env"
NET_NAME="$(docker inspect ddingerp-nginx --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}' | head -n1)"

echo "[1/5] Preparing ${SITE_DIR} and ${ENV_FILE} (Docker net=${NET_NAME})..."
mkdir -p "${SITE_DIR}"
if [ ! -f "${ENV_FILE}" ]; then
  cat > "${ENV_FILE}" <<'EOF'
TIKTOK_CLIENT_KEY=
TIKTOK_CLIENT_SECRET=
TIKTOK_REDIRECT_URI=https://jackcao.vnoms88.cfd/oauth/callback
PORT=8093
EOF
  chmod 600 "${ENV_FILE}"
fi

echo "[2/5] Launching isolated static container jackcao-corp-site (nginx:alpine, :ro)..."
docker rm -f jackcao-corp-site >/dev/null 2>&1 || true
docker run -d --name jackcao-corp-site --restart always --network "${NET_NAME}" \
  -v "${SITE_DIR}:/usr/share/nginx/html:ro" \
  -v "${SITE_DIR}/nginx_static.conf:/etc/nginx/conf.d/default.conf:ro" \
  nginx:alpine

echo "[3/5] Launching isolated backend container jackcao-publisher-api (python:3.12-alpine, port 8093)..."
docker rm -f jackcao-publisher-api >/dev/null 2>&1 || true
docker run -d --name jackcao-publisher-api --restart always --network "${NET_NAME}" \
  --env-file "${ENV_FILE}" \
  -v "${SITE_DIR}/publisher_api.py:/app/publisher_api.py:ro" \
  python:3.12-alpine python3 -u /app/publisher_api.py

echo "[4/5] Ensuring Let's Encrypt TLS certificate for ${DOMAIN}..."
if [ ! -d "/etc/letsencrypt/live/${DOMAIN}" ]; then
  certbot certonly --webroot -w /var/www/certbot -d "${DOMAIN}" --non-interactive --agree-tos -m jackcao@vnoms88.cfd || \
  echo "WARNING: Run certbot after adding A record jackcao -> 43.134.88.201 in DNSPod!"
fi

echo "[5/5] Done! Verify with:"
echo "  curl -fsSI https://${DOMAIN}/"
echo "  curl -fsSI https://${DOMAIN}/privacy-policy"
echo "  curl -fsSI https://${DOMAIN}/terms-of-service"
echo "  curl -fsSI https://${DOMAIN}/oauth/callback"
echo "  curl -fsS  https://${DOMAIN}/api/tiktok/health"
