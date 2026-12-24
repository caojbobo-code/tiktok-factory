#!/usr/bin/env bash
# 懒人AI记账助手 · 腾讯云上海 (124.223.179.99) 100% 物理隔离部署脚本
# 绝对红线：不修改/不重启任何现有 ERP 服务、不修改 kaipin-http.conf / kaipin-https.conf / default、不占 8899 端口！
# 独立目录: /opt/lazy_ledger_app | 内部端口: 127.0.0.1:8895 | 独立 HTTPS 端口: 8443

set -euo pipefail

APP_DIR="/opt/lazy_ledger_app"
PORT="8895"
HTTPS_PORT="8443"
ACCESS_PW="${LAZY_LEDGER_PASSWORD:-886688}"

echo "[1/5] 检查安装目录与独立 Python 3.12 虚拟环境..."
sudo mkdir -p "${APP_DIR}"
sudo chown -R "$(whoami):$(whoami)" "${APP_DIR}"

if [ ! -d "${APP_DIR}/.venv" ]; then
  python3 -m venv "${APP_DIR}/.venv"
fi

echo "[2/5] 从国内清华源极速安装依赖 (--no-cache-dir 省磁盘，强制 headless 避免缺 libGL，含 PyMuPDF 合同解析)..."
"${APP_DIR}/.venv/bin/pip" install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple \
  aiohttp openpyxl Pillow rapidocr-onnxruntime "pymupdf==1.25.5"
"${APP_DIR}/.venv/bin/pip" uninstall -y opencv-python >/dev/null 2>&1 || true
"${APP_DIR}/.venv/bin/pip" install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple opencv-python-headless

echo "[3/5] 写入独立隔离环境变量与 systemd 守护服务 (127.0.0.1:${PORT})..."
mkdir -p "${APP_DIR}/data/vouchers" "${APP_DIR}/data/exports"
cat > "${APP_DIR}/data/.env" <<EOF
LAZY_LEDGER_HOST=127.0.0.1
LAZY_LEDGER_PORT=${PORT}
LAZY_LEDGER_OCR_ONLY=1
LAZY_LEDGER_PASSWORD=${ACCESS_PW}
LAZY_LEDGER_API_TOKEN=${ACCESS_PW}
EOF
chmod 600 "${APP_DIR}/data/.env"

# 确保默认 public_domain 指向本机独立 HTTPS 端口
"${APP_DIR}/.venv/bin/python" - <<PY
import sys
sys.path.insert(0, "${APP_DIR}")
import db
db.init_db(seed_baseline=True)
db.update_settings({"public_domain": "https://124.223.179.99:${HTTPS_PORT}"})
print("DB initialized & public_domain set to https://124.223.179.99:${HTTPS_PORT}")
PY

sudo tee /etc/systemd/system/lazy-ledger.service >/dev/null <<EOF
[Unit]
Description=Lazy Ledger AI Accounting Assistant (Isolated Port ${PORT} -> HTTPS ${HTTPS_PORT})
After=network.target

[Service]
Type=simple
User=$(whoami)
WorkingDirectory=${APP_DIR}
EnvironmentFile=${APP_DIR}/data/.env
ExecStart=${APP_DIR}/.venv/bin/python ${APP_DIR}/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable lazy-ledger.service
sudo systemctl restart lazy-ledger.service
sleep 2

echo "[4/5] 验证内部隔离服务健康检查..."
curl -fsS "http://127.0.0.1:${PORT}/api/health" && echo ""

echo "[5/5] 挂载独立 Nginx HTTPS ${HTTPS_PORT} 站点（零改动 ERP 的 80/443 配置）..."
sudo tee /etc/nginx/sites-available/lazy-ledger-8443.conf >/dev/null <<'EOF'
server {
    listen 8443 ssl http2;
    server_name 124.223.179.99 _;

    ssl_certificate /etc/letsencrypt/live/kaipin-ip/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/kaipin-ip/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    client_max_body_size 50M;

    location / {
        proxy_pass http://127.0.0.1:8895;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_connect_timeout 30s;
        proxy_send_timeout 120s;
        proxy_read_timeout 120s;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/lazy-ledger-8443.conf /etc/nginx/sites-enabled/lazy-ledger-8443.conf

if sudo nginx -t; then
  sudo systemctl reload nginx
  echo "NGINX_RELOAD_OK"
else
  echo "[回滚] nginx -t 失败，立即移除 lazy-ledger-8443.conf 保护现有 ERP!"
  sudo rm -f /etc/nginx/sites-enabled/lazy-ledger-8443.conf
  exit 1
fi

echo "=== 验证新服务 (HTTPS 8443) 与原 ERP (HTTPS 443) 同时正常 ==="
echo -n "Lazy Ledger 8443 health: "
curl -kfsS "https://127.0.0.1:${HTTPS_PORT}/api/health" && echo ""
echo -n "Existing ERP 443 HTTP code: "
curl -k -s -o /dev/null -w "%{http_code}\n" "https://127.0.0.1/"
echo "DISK_AFTER:"
df -h / | tail -1
echo "DEPLOY_SHANGHAI_8443_DONE"
