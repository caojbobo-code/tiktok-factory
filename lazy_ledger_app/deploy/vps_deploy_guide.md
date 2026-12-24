# 新加坡服务器 `https://jz.vnoms88.cfd` 无侵入部署指南（3 分钟全网 24 小时上线）

这套方案与你现有的 ERP 打单软件 (`https://vnoms88.cfd`) **完全物理隔离**，只占约 `45MB` 内存，且新加坡机房**直连 Google Gemini AI 识图免梯子、1–2 秒出结果**。

---

## 第 1 步：给域名加 1 条二级域名解析（30 秒）
打开你买 `vnoms88.cfd` 的域名控制台（如 Cloudflare / 阿里云 / Namecheap）：
- 记录类型：`A`
- 主机记录：`jz`
- 记录值：**填你现在 `vnoms88.cfd` 指向的新加坡服务器 IP**（和主域名 IP 一样即可）
- 保存（1 分钟内全球生效）。

---

## 第 2 步：一键打包并上传到新加坡服务器（1 分钟）
在本机 Windows 终端运行打包脚本（自动打包代码 + 当前账本 + 已配好的 Gemini Key，仅存本机不上传 GitHub）：
```powershell
python d:\tk视频工作站\lazy_ledger_app\deploy\pack_for_vps.py
```
会生成 `d:\tk视频工作站\lazy_ledger_app\data\lazy_ledger_vps_bundle.tar.gz`。

把该压缩包上传到新加坡服务器（用宝塔/1Panel 文件管理上传，或一条 `scp` 命令）：
```bash
scp d:\tk视频工作站\lazy_ledger_app\data\lazy_ledger_vps_bundle.tar.gz root@你的新加坡IP:/tmp/
```
然后登录服务器执行一键安装（全程自动配好 venv + `systemd` 开机自启 + 私人访问口令门禁）：
```bash
mkdir -p /opt/lazy_ledger_app
tar -xzf /tmp/lazy_ledger_vps_bundle.tar.gz -C /opt/lazy_ledger_app
bash /opt/lazy_ledger_app/deploy/install_on_vps.sh
```

---

## 第 3 步：给 `jz.vnoms88.cfd` 配上反代 + 免费 HTTPS（1 分钟）
- **如果你用宝塔面板 / 1Panel**（最简单）：
  1. 面板里点「网站 → 添加网站/反代」，域名填 `jz.vnoms88.cfd`，目标地址填 `http://127.0.0.1:8899`。
  2. 在该站点设置里点「SSL → Let's Encrypt 一键申请证书」并开启「强制 HTTPS」。
  3. 配置文件里确认有 `client_max_body_size 50M;`（允许一次传多张手机高清图）。
- **如果你用原生 Nginx**：
  ```bash
  cp /opt/lazy_ledger_app/deploy/nginx_jz.vnoms88.cfd.conf /etc/nginx/conf.d/jz.vnoms88.cfd.conf
  nginx -t && systemctl reload nginx
  certbot --nginx -d jz.vnoms88.cfd
  ```
- **如果你用 Caddy**：把 `deploy/caddy_snippet.txt` 追加到 `Caddyfile` 并 `systemctl reload caddy`，自动签发 HTTPS。

---

## 第 4 步：打开即用！
- iPhone 5G / Wi-Fi 打开 `https://jz.vnoms88.cfd` → 输一次口令（自动记住 30 天）→ 添加到主屏幕！
- 发图前点一下 **`邦哥`** 或 **`q`** → 选销售单 + 转账图 → 3 秒自动识别填表并同步金山文档！
