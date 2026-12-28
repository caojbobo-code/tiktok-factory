# C 店（Góc Nhà Của Nàng）独立官网与 TikTok 官方 API 对接台账（脱敏版）

> **最后更新**：`2026-12-28 23:28 CST (22:28 GMT+7)`  
> **目标范围**：仅限 **C 店 `Góc Nhà Của Nàng`**（越南本土店，`shop_id=7495154641057121753`，平阳仓 `7722401668760241928`）。  
> **ABSOLUTE L0 红线**：**严禁申请、严禁配置、严禁触碰 C 店任何 TikTok Marketing API / 广告户 / GMV Max API（P1 永久跳过）！**  
> **安全声明**：本文件为全量脱敏协作台账，严禁写入任何 `App Secret`、`Client Secret`、`Access Token`、`Refresh Token`、邮箱密码或服务器密码。

---

## 一、老板拍板方案总览（2026-12-28）

| 优先级 | 平台与用途 | 目标权限范围 | 当前状态 | 关键策略 |
|---|---|---|---|---|
| **P0** | **TikTok Shop Partner Center**<br>打单 + 图文/视频挂小黄车 | `Fulfillment Basic`（打单发货）、`Order Information`、`Logistics Basic`、`Product Basic/Modify`、**`Shoppable Carousel`（图文挂车）**、**`Content Posting` (`creator.video.write`，视频挂小黄车)** | **✅ `DDingERP Pro` 多店只读核验通过（待老板拍板点击 `+ 新增店铺授权`）** | 已在 Hubstudio `新建环境2` 登录 `DDingERP Pro`（`https://vnoms88.cfd/#/shops`，`TikTok Live · Ready`）核实当前已挂 B 店 `Kim Cát Tâm Điện`（`OAuth OK` · `待打单 11`），原生支持 **`+ 新增店铺授权`**，复用同主体已过审 20 项权限（`Service ID 7722954195050022663` / `App Key 6mb70go5qq2n1`，含打单 + 图文/视频挂车）。因存在同主体关联，已止步于只读核验等老板拍板确认后再点授权（若平台限制单店自定义服务，则在同 Partner ID `7495062251069736690` 下增建 `GocNha C-Shop OMS` 免重审营业执照）。 |
| **P1** | **TikTok For Business Marketing API** | **🚫 永久跳过（老板明令不申请）** | **BLOCKED BY L0** | 严禁在任何页面、脚本或开发者后台为 C 店申请或关联广告户。 |
| **P2** | **TikTok for Developers**<br>TikTok 号直接发视频 API | `Login Kit` + `Content Posting API (Direct Post: ON)`<br>Scopes：`user.info.basic`、`video.list`、`video.upload`、`video.publish` | **🟢 建站/SSL/验域/Production/Sandbox 全部 0 报错就绪，仅差 1 步 Sandbox 录屏提审！** | • 独立邮箱：`gocnha@vnoms88.cfd`（Zoho 别名已验通收码）<br>• 独立官网：**`https://gocnha.vnoms88.cfd`**（新加坡 `43.134.88.201` 零中断部署，9/9 HTTPS 200，原 ERP/B 店零重启，SSL 有效期至 `2027-03-28`）<br>• 归属验证：`tiktokeEst24xmdsin8CAXmzO0Ou6c5am0XGkI.txt` → **TikTok 官方 `Verified ✅`**<br>• 开发者账号：`Org ID 7724387646360929301` (`Goc Nha Cua Nang`) / **`App ID 7724381425270130709`** (`GocNha C-Shop Video Publisher`) / **Client Key `awp1fsb3p0zio055`** / **Sandbox ID `7724380072517584916`** / **Sandbox Key `sbawqj46y04ai9ngsn`**（所有 Secret 仅存 `.gitignore` 屏蔽的本地 `config/c_shop_api_secrets.json`）。 |

---

## 二、C 店独立隔离官网与零广告发布台源码（已入库校验）

源码路径：`docs/gncn_corp_site/`（已通过 `test_79` 零广告词门禁 + `py_compile` 校验）：
- `https://gocnha.vnoms88.cfd/` → 英文商户官网（严禁提及广告/投流）
- `https://gocnha.vnoms88.cfd/privacy-policy` → 隐私政策（仅 P0 履约挂车 + P2 有机视频发布 + 48h 删数承诺）
- `https://gocnha.vnoms88.cfd/terms-of-service` → 服务条款
- `https://gocnha.vnoms88.cfd/oauth/callback` → 无日志前端纯内存 OAuth 回调页（`gncn_` 自动换 Token）
- `https://gocnha.vnoms88.cfd/publisher` → 100% 合规 TikTok Direct Post 发布工作台（Privacy 默认不选、互动开关默认关闭、商业披露开关、Music Usage 声明）
- `https://gocnha.vnoms88.cfd/api/tiktok/health` → 独立 Python 容器 `gncn-publisher-api`（端口 `8092`，密钥仅存 `/etc/gncn_sandbox.env` `chmod 600`）

### 新加坡服务器 (`43.134.88.201`) 零中断上线 3 步（0 影响 ERP & B 店）
1. **DNSPod (`vnoms88.cfd`)**：新增 1 条 `A` 记录 `gocnha` → `43.134.88.201`；
2. **Zoho Mail Admin**：新增独立企业邮箱（或独立收信邮箱）`gocnha@vnoms88.cfd`；
3. **新加坡服务器 SSH（或外部部署机）**：同步 `docs/gncn_corp_site/` 至 `/var/www/gncn_corp_site/`，执行 `bash tools/deploy_gncn_corp_site_sg.sh`，并在 `ddingerp-nginx` 配置末尾追加独立 `server` 块（监听 443 `gocnha.vnoms88.cfd`，`/api/tiktok/` 反代 `http://gncn-publisher-api:8092`，其余反代 `http://gncn-corp-site:80`，`/oauth/callback` 配 `access_log off`）→ `nginx -t && nginx -s reload`。

```nginx
server {
    listen 443 ssl http2;
    server_name gocnha.vnoms88.cfd;
    ssl_certificate /etc/letsencrypt/live/gocnha.vnoms88.cfd/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/gocnha.vnoms88.cfd/privkey.pem;
    resolver 127.0.0.11 valid=30s;

    location ^~ /api/tiktok/ {
        set $gncn_api http://gncn-publisher-api:8092;
        proxy_pass $gncn_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 50m;
    }

    location ~ ^/oauth/callback/?$ {
        access_log off;
        set $gncn_web http://gncn-corp-site:80;
        proxy_pass $gncn_web;
        proxy_set_header Host $host;
    }

    location / {
        set $gncn_web http://gncn-corp-site:80;
        proxy_pass $gncn_web;
        proxy_set_header Host $host;
    }
}
```

---

## 三、P2（TikTok for Developers）填表标准化清单（Hubstudio `新建环境2`）

- **Developer Account Email**：`gocnha@vnoms88.cfd`
- **App Name**：`GocNha C-Shop Video Publisher`
- **Category**：`Business / E-Commerce`
- **Description**：`Private first-party internal video publishing workspace for Goc Nha Cua Nang (Vietnam local home & lifestyle merchant) to review published clips and publish compliant organic product showcase videos to our own authorized TikTok account.`
- **Website URL**：`https://gocnha.vnoms88.cfd/`
- **Terms of Service URL**：`https://gocnha.vnoms88.cfd/terms-of-service`
- **Privacy Policy URL**：`https://gocnha.vnoms88.cfd/privacy-policy`
- **Products**：
  1. `Login Kit` → Web Redirect URI: `https://gocnha.vnoms88.cfd/oauth/callback`
  2. `Content Posting API` → **`Direct Post: ON`**
- **Scopes**：`user.info.basic`、`video.list`、`video.upload`、`video.publish`
- **URL Prefix Verification**：在开发者后台下载验证 `.txt` 放入 `/var/www/gncn_corp_site/` 即秒过 `Verified`。
- **Sandbox 录屏**：复用 B 店已跑通的 4 接口实测流程（授权登录 → `video.list` → `video.upload` 草稿 → `video.publish` Direct Post 勾选隐私与条款声明），导出 `.mp4` 上传提审。
