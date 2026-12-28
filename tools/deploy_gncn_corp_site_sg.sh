#!/usr/bin/env bash
# Zero-downtime isolated deployment of C-shop (`gocnha.vnoms88.cfd`) on Singapore server (43.134.88.201)
# NEVER restarts DDingERP Pro (`ddingerp-pro-app`/`ddingerp-postgres`) or B-shop (`kimcat-corp-site`).
set -euo pipefail

DOMAIN="gocnha.vnoms88.cfd"
SITE_DIR="/var/www/gncn_corp_site"
ENV_FILE="/etc/gncn_sandbox.env"
NET_NAME="$(docker inspect ddingerp-nginx --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}' | head -n1)"

echo "[1/5] Preparing ${SITE_DIR} and ${ENV_FILE} (Docker net=${NET_NAME})..."
mkdir -p "${SITE_DIR}"
if [ ! -f "${ENV_FILE}" ]; then
  cat > "${ENV_FILE}" <<'EOF'
TIKTOK_CLIENT_KEY=
TIKTOK_CLIENT_SECRET=
TIKTOK_REDIRECT_URI=https://gocnha.vnoms88.cfd/oauth/callback
PORT=8092
EOF
  chmod 600 "${ENV_FILE}"
fi

echo "[2/5] Launching isolated static container gncn-corp-site (nginx:alpine, :ro)..."
docker rm -f gncn-corp-site >/dev/null 2>&1 || true
docker run -d --name gncn-corp-site --restart always --network "${NET_NAME}" \
  -v "${SITE_DIR}:/usr/share/nginx/html:ro" \
  -v "${SITE_DIR}/nginx_static.conf:/etc/nginx/conf.d/default.conf:ro" \
  nginx:alpine

echo "[3/5] Launching isolated backend container gncn-publisher-api (python:3.12-alpine, port 8092)..."
docker rm -f gncn-publisher-api >/dev/null 2>&1 || true
docker run -d --name gncn-publisher-api --restart always --network "${NET_NAME}" \
  --env-file "${ENV_FILE}" \
  -v "${SITE_DIR}/publisher_api.py:/app/publisher_api.py:ro" \
  python:3.12-alpine python3 -u /app/publisher_api.py

echo "[4/5] Ensuring Let's Encrypt TLS certificate for ${DOMAIN}..."
if [ ! -d "/etc/letsencrypt/live/${DOMAIN}" ]; then
  certbot certonly --webroot -w /var/www/certbot -d "${DOMAIN}" --non-interactive --agree-tos -m gocnha@vnoms88.cfd || \
  echo "WARNING: Run certbot after adding A record gocnha -> 43.134.88.201 in DNSPod!"
fi

echo "[5/5] Done! Verify with:"
echo "  curl -fsSI https://${DOMAIN}/"
echo "  curl -fsSI https://${DOMAIN}/privacy-policy"
echo "  curl -fsSI https://${DOMAIN}/terms-of-service"
echo "  curl -fsSI https://${DOMAIN}/oauth/callback"
echo "  curl -fsS  https://${DOMAIN}/api/tiktok/health"
