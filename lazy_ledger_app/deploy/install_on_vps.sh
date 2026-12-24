#!/usr/bin/env bash
# 懒人AI记账助手 · 新加坡服务器一键无侵入部署脚本（绝不干扰现有 ERP 打单软件！）
# 默认安装目录: /opt/lazy_ledger_app
# 默认监听地址: 127.0.0.1:8899（仅供本机 Nginx/Caddy/宝塔 反代给 https://jz.vnoms88.cfd）

set -euo pipefail

APP_DIR="/opt/lazy_ledger_app"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
DOMAIN="${LAZY_LEDGER_DOMAIN:-jz.vnoms88.cfd}"
PORT="${LAZY_LEDGER_PORT:-8899}"
ACCESS_PW="${LAZY_LEDGER_PASSWORD:-}"
GEMINI_KEY="${GEMINI_API_KEY:-}"

echo "============================================================"
echo "  懒人AI记账助手 · 新加坡 VPS 一键部署 (${DOMAIN})"
echo "  隔离安装目录: ${APP_DIR} | 本地端口: 127.0.0.1:${PORT}"
echo "  (不会修改任何现有 vnoms88.cfd ERP 打单软件的配置)"
echo "============================================================"

if [ -z "${ACCESS_PW}" ]; then
  read -r -p "请设置网页/手机访问口令（防陌生人看账本，例如 886688）: " ACCESS_PW
fi
if [ -z "${ACCESS_PW}" ]; then
  echo "[错误] 公网部署必须设置访问口令！"
  exit 1
fi

if [ -z "${GEMINI_KEY}" ] && [ ! -f "${SRC_DIR}/data/vision_config.json" ] && [ ! -f "${APP_DIR}/data/vision_config.json" ]; then
  read -r -p "请输入 Google Gemini API Key（用于 AI 识图）: " GEMINI_KEY
fi

mkdir -p "${APP_DIR}"
if [ "${SRC_DIR}" != "${APP_DIR}" ]; then
  echo "[1/5] 同步程序文件到 ${APP_DIR}..."
  cp -a "${SRC_DIR}/." "${APP_DIR}/"
fi

echo "[2/5] 创建独立 Python 虚拟环境并安装轻量依赖（aiohttp / openpyxl / Pillow）..."
if ! command -v python3 >/dev/null 2>&1; then
  echo "[错误] 服务器未安装 python3，请先执行 apt install -y python3 python3-venv"
  exit 1
fi
if [ ! -d "${APP_DIR}/.venv" ]; then
  python3 -m venv "${APP_DIR}/.venv"
fi
"${APP_DIR}/.venv/bin/pip" install --upgrade pip >/dev/null
"${APP_DIR}/.venv/bin/pip" install aiohttp openpyxl Pillow >/dev/null

mkdir -p "${APP_DIR}/data"
if [ -n "${GEMINI_KEY}" ]; then
  cat > "${APP_DIR}/data/vision_config.json" <<EOF
{
  "mode": "vlm",
  "provider": "gemini",
  "base_url": "https://generativelanguage.googleapis.com/v1beta",
  "model": "gemini-3.5-flash-lite",
  "api_key": "${GEMINI_KEY}"
}
EOF
  chmod 600 "${APP_DIR}/data/vision_config.json"
fi

echo "[3/5] 写入独立环境变量与 systemd 7x24 守护服务..."
cat > "${APP_DIR}/data/.env" <<EOF
LAZY_LEDGER_HOST=127.0.0.1
LAZY_LEDGER_PORT=${PORT}
LAZY_LEDGER_PASSWORD=${ACCESS_PW}
LAZY_LEDGER_API_TOKEN=${ACCESS_PW}
EOF
chmod 600 "${APP_DIR}/data/.env"

cat > /etc/systemd/system/lazy-ledger.service <<EOF
[Unit]
Description=Lazy Ledger AI Accounting Assistant (jz.vnoms88.cfd)
After=network.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
EnvironmentFile=${APP_DIR}/data/.env
ExecStart=${APP_DIR}/.venv/bin/python ${APP_DIR}/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable lazy-ledger.service
systemctl restart lazy-ledger.service
sleep 2

echo "[4/5] 验证本机服务健康检查..."
curl -fsS "http://127.0.0.1:${PORT}/api/health" && echo ""

echo "[5/5] 检测当前服务器反代环境（仅提示，不擅自改写 ERP 配置）..."
if command -v caddy >/dev/null 2>&1; then
  echo "  -> 检测到 Caddy！只需在你的 Caddyfile 末尾追加 deploy/caddy_snippet.txt 并执行 systemctl reload caddy，即自动签发 HTTPS 证书！"
elif [ -d /www/server/panel ]; then
  echo "  -> 检测到 宝塔面板！进入宝塔【网站 -> 添加站点】，域名填 ${DOMAIN} -> 反向代理到 http://127.0.0.1:${PORT} -> 点 SSL 一键申请 Let's Encrypt 证书即可！"
elif command -v nginx >/dev/null 2>&1; then
  echo "  -> 检测到 Nginx！已为你准备好独立配置 ${APP_DIR}/deploy/nginx_jz.vnoms88.cfd.conf："
  echo "     cp ${APP_DIR}/deploy/nginx_jz.vnoms88.cfd.conf /etc/nginx/conf.d/jz.vnoms88.cfd.conf"
  echo "     nginx -t && systemctl reload nginx"
  echo "     certbot --nginx -d ${DOMAIN}"
fi

echo "============================================================"
echo "  部署完成！服务已 7x24 运行在 127.0.0.1:${PORT}"
echo "  公网入口: https://${DOMAIN}"
echo "  访问口令: ${ACCESS_PW}"
echo "============================================================"
