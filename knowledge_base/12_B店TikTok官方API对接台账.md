# B 店（Kim Cát Tâm Điện）独立官网与 TikTok 官方 API 对接台账（脱敏版）

> **最后更新**：`2026-12-29 21:43 GMT+7`（B 店 P0 应用 `KimCat B-Shop Internal OMS` 权限从 20 项扩容至 **`39 / 47 生效`**，原 `DDingERP Pro` 回调零改动）  
> **目标范围**：仅限 **B 店 `Kim Cát Tâm Điện`**（越南本土店，`shop_id=7494953502464379278`，广告户 `advertiser_id=7711302844036775943`）；**0 触碰 C 店**，**0 运行国内主机自动化脚本**。  
> **安全声明**：本文件为**全量脱敏协作台账**，严禁包含任何 `App Secret`、`Client Secret`、`Access Token`、`Refresh Token`、邮箱密码、个人证件号或手机号。所有敏感密钥仅存放于本机已被 `.gitignore` 屏蔽的 `config/tiktok_api_secrets.json`（及 ERP 生产库加密字段）。

---

## 一、新加坡服务器零干扰隔离部署验收（ERP 零重启 · 全量 HTTPS 200）

- **服务器**：腾讯云新加坡轻量应用服务器 `erp`（`43.134.88.201`，Ubuntu）
- **隔离架构**：
  - 原 ERP 站点（`vnoms88.cfd` / `www.vnoms88.cfd`、`ddingerp-nginx`、`ddingerp-pro-app`、`ddingerp-postgres`）**零重启、零配置修改、零中断**；
  - B 店独立静态目录：宿主机 `/var/www/kimcat_corp_site/`（源码同步保存在仓库 `docs/kimcat_corp_site/`）；
  - B 店独立静态容器：`kimcat-corp-site`（`nginx:alpine`，`--restart always`，只读挂载 `:ro`，不占用任何宿主机端口）；
  - 独立 SSL 证书：宿主机 `certbot` 独立签发 `/etc/letsencrypt/live/kimcat.vnoms88.cfd/`（覆盖 `kimcat.vnoms88.cfd` + `b-oauth.vnoms88.cfd`，有效期至 `2027-03-25`，自动纳入 `certbot.timer` 续期）；
  - `ddingerp-nginx` 仅在末尾追加独立 `server` 块（使用 `resolver 127.0.0.11` 动态解析防容器依赖故障，并对 `/oauth/callback` 关闭 `access_log off` 防止授权码落盘），经 `nginx -t` 通过后 `nginx -s reload` 零中断平滑重载。

| 用途 | HTTPS URL | 实测状态 | 备注 |
|---|---|---|---|
| 现有 ERP（防回归核验） | `https://vnoms88.cfd/` | **HTTP 200** | 原容器零重启，100% 完好 |
| B 店独立公司官网首页 | `https://kimcat.vnoms88.cfd/` | **HTTP 200** | 英文独立科技运营主页，展示联系邮箱 `support@vnoms88.cfd` |
| 隐私政策页 | `https://kimcat.vnoms88.cfd/privacy-policy` | **HTTP 200** | 覆盖 Shop / Marketing / Content Posting 三大 API 与 48h 删数承诺 |
| 服务条款页 | `https://kimcat.vnoms88.cfd/terms-of-service` | **HTTP 200** | 完整英文内部合规条款 |
| 主 OAuth 2.0 回调页 | `https://kimcat.vnoms88.cfd/oauth/callback` | **HTTP 200** | 前端纯内存解析 `code/auth_code/state` 一键复制，`Cache-Control: no-store`，`access_log off` |
| 独立 OAuth 回调子域 | `https://b-oauth.vnoms88.cfd/oauth/callback` | **HTTP 200** | 与主回调共享独立 HTTPS 证书与无日志策略 |
| TikTok Developers 归属验证文件 | `https://kimcat.vnoms88.cfd/tiktok3uVAX1LVIJD9KRNLF6pziLHs1V5Q0sjw.txt` | **HTTP 200** | 已通过 TikTok for Developers URL prefix `Verified` 验证 |
| P2 合规视频发布台（前端 + 隔离后端） | `https://kimcat.vnoms88.cfd/publisher`<br>`https://kimcat.vnoms88.cfd/api/tiktok/health` | **HTTP 200** | 独立只读容器 `kimcat-publisher-api`（`python:3.12-alpine`，0 宿主机端口），密钥仅存服务器 `/etc/kimcat_sandbox.env` (`chmod 600`) |

---

## 二、B 店专属独立企业邮箱验收（与 ERP 管理员邮箱完全隔离）

- **独立企业邮箱**：**`support@vnoms88.cfd`**（Zoho Mail Forever Free 永久免费企业邮）
- **DNSPod 记录（`vnoms88.cfd`，共 13 条，原 7 条零改动）**：
  - `TXT @`：`zoho-verification=zb45839532.zmverify.zoho.com`（**Verified**）
  - `MX @`：`mx.zoho.com` (10) / `mx2.zoho.com` (20) / `mx3.zoho.com` (50)（**Verified**）
  - `TXT @`：`v=spf1 include:zohomail.com ~all`（**Verified**）
  - `TXT zmail._domainkey`：DKIM 公钥记录（**Verified**）
- **实测收发验真**：
  - **发信实测**：从 `support@vnoms88.cfd` 成功发送测试信至老板备用邮箱（`Mail sent` 确认，SPF/DKIM 全绿）。
  - **收信实测**：成功收到 **TikTok Marketing API**（`no-reply@mail.byteintl.com`）与 **TikTok for Developers**（`noreply@dev.tiktok.com`）两套官方验证邮件。
  - *运维提示*：Zoho 智能分类会将 TikTok 系统验证信归入左侧 **`Notification`（通知）** 文件夹，查收官方审核/验证邮件时需同步查看 `Notification`。

---

## 三、三大 TikTok 官方 API 申请与验真进度总表

| 优先级 | 平台与入口 | 应用名称 / 公开标识 | 当前状态 | 回调地址 | 只读 API 验真状态 | 关键待办 / 运维说明 |
|---|---|---|---|---|---|---|
| **P0** | **TikTok Shop Partner Center**<br>`partner.tiktokshop.com` | **`KimCat B-Shop Internal OMS`**<br>Partner ID: `7495062251069736690`<br>Service ID: `7722954195050022663`<br>App Key: `6mb70go5qq2n1`<br>类型：越南 · 本地商家 · 自定义服务 | **✅ 已过审上线（`开启`）· 权限扩容至 `39 / 47 生效`（2026-12-29 21:41 新增 +19 项秒批）！**<br>已绑定 `DDingERP Pro`（`Order Information` & `Fulfillment Basic` 敏感数据已批准） | `https://vnoms88.cfd/api/v1/tiktok/callback`（100% 未动） | **✅ 实盘只读验真通过！**<br>`DDingERP Pro`（`https://vnoms88.cfd/#/shops`）显示 `Kim Cát Tâm Điện` (`tk_7494953502464379278` · `OAuth OK`)，36 笔订单同步全绿 | 专供新加坡 `DDingERP Pro` 打单履约，与本地中控台完全隔离。 |
| **P0-B**<br>本地中控台 & 审样专属 | **TikTok Shop Partner Center**<br>`partner.tiktokshop.com`<br>同已过审主体 `7495062251069736690` | **`KimCat B-Shop Console & Samples`**<br>Service ID: `7724597845596620551`<br>App Key: `6mcqcdunr9640`<br>类型：越南 · 本地商家 · 自定义服务 | **✅ 新建秒批上线（`开启`）· `39 / 47 生效`（2026-12-29 21:58）！**<br>与 `DDingERP Pro` 完全隔离、0 抢刷 Token | `https://kimcat.vnoms88.cfd/oauth/callback` | 待老板复制 `App Secret` + 点授权链 `https://services.tiktokshop.com/open/authorize?service_id=7724597845596620551` 换取永久自动续期 Token | 专供本地 `:8788` 中控台与 `:8788/sample-audit`（0 滑块官方样品拉取/批样 + 带货短视频/促销/财务看板）。 |
| **P1** | **TikTok For Business Marketing API v1.3**<br>`business-api.tiktok.com/portal/` | **Profile**：`Kim Cat Tam Dien` (`Direct Advertiser`)<br>**App**：**`KimCat B-Shop Ads v1.3`**<br>App ID: `7723521154090008584`<br>对接代码：`engine/05_push_to_tiktok_ads.py` | **✅ Profile + App 全部过审上线（`Approved · Online: ON`）！**<br>9 项最小权限全生效 | `https://kimcat.vnoms88.cfd/oauth/callback` | 已核验广告户归属（仅限 B 店 BC `7711302804811431944`，0 C 店关联）；已于 `2026-12-28` 移交 App ID / Secret 与实时 `auth_code` 给国内主控机落地长期 Token | 国内主控机完成换取后，凭据仅存于国内本地 `config/tiktok_api_secrets.json` & `config/tiktok_ads.json`，禁止入库。 |
| **P2** | **TikTok for Developers**<br>`developers.tiktok.com/portal/apps` | **`KimCat B-Shop Video Publisher`**<br>账号：`support@vnoms88.cfd`<br>App ID: `7723231197987358738`<br>Client Key: `awdcdu3rhnpuvusy`<br>Sandbox Key: `sbawjytp2r7zpgx0ei` | **⏳ `Production · In review`（排队审核中，0 驳回）** | `https://kimcat.vnoms88.cfd/oauth/callback` | **✅ Sandbox 全 4 项接口实盘验真通过！**<br>`user.info.basic` + `video.list (HTTP 200)` + `video.upload (SEND_TO_USER_INBOX)` + `video.publish (PUBLISH_COMPLETE)` | 已上传端到端合规 Sandbox 演示视频 `kimcat_p2_sandbox_demo.mp4`（2m14s / 1.51 MB），等待官方审核放行后即可用 B 店主号完成 Production 授权。 |

---

## 四、已申请 / 已开启权限（Scopes）明细

### 1. P0 — TikTok Shop Partner Center（`KimCat B-Shop Internal OMS`，共 `39 / 47` 项 `生效`，2026-12-29 扩容 +19 项）
- **打单与履约（5 项）**：`Fulfillment Basic`（`seller.fulfillment.basic`，**敏感数据已批准**）、`Logistics Basic`（`seller.logistics`）、`Package Split And Combine`（`seller.fulfillment.package.write`）、`Return & Refund Basic`（`seller.return_refund.basic`）、`Update Delivery Status`（`seller.delivery.status.write`，新开）
- **订单（1 项）**：`Order Information`（`seller.order.info`，**敏感数据已批准**）
- **商品与促销（7 项）**：`Product Basic`、`Product Modify`、`Product Delete & Recover`（新开）、`Product Optimization`（新开）、`Product Image Translation`（新开）、`Promotion Information`、`Promotion Modify`
- **财务、店铺、成长与分析（9 项）**：`Finance Information`、`Manage Seller Invoices`（新开）、`Shop Authorized Information`、`TikTok Shop Analytics`、`Bestsellers`（新开畅销榜）、`Account Health`、`Account Health Management`（新开）、`Seller Growth Info/Management`（新开）、`Read Seller Center Messages and Notifications`
- **商家达人联盟 + 达人侧全套（15 项）**：`Read Seller Affiliate Collaboration`、`Manage Seller Affiliate Collaboration`、`Manage Affiliate Messages`、`Read Creator Marketplace` + 新开 `Affiliate Information`、`Manage Affiliate Tracking Links`、`Read Affiliate Share Link`、`Read Creator Affiliate Collaborations`、`Read/Manage Showcase Products`、`Creator Account Health`、`Live Data`、`Read/Manage Live Promotions`
- **图文挂车 & 视频挂车（2 项）**：`Shoppable Carousel`（`seller.shoppable.carousel`）、`Content Posting`（`creator.video.write`）
- *未开 8 项：`Customer Service` 与 `Read Live Activity`（需补交截图申请）；6 项跨境 Global/虚拟券权限（本地店不需要）。*

### 2. P1 — TikTok For Business Marketing API（`KimCat B-Shop Ads v1.3`，9 项精准最小子权限 · 1对1说明已对齐）
1. **`Ad account management`** → `Ad account information`（`/advertiser/info/`、`/oauth2/advertiser/get/`）
2. **`Ads management`** → `Campaign` + **`GMV Max`**（19 个 GMV Max 计划/素材/锚点接口）
3. **`Reporting`** → `Consolidated report` + **`GMV Max reports`**（`/gmv_max/report/get/`、`/gmv_max/video_list/report/get/`）
4. **`Creative management`** → `Video management`（`/file/video/ad/upload/`）+ `Image management` + **`GMV Max creative pre-review`**
5. **`TikTok Shop`** → `TikTok Shop`（`/store/list/`、`/store/product/get/`）

### 3. P2 — TikTok for Developers（`KimCat B-Shop Video Publisher`，2 产品 + 4 项 Scopes）
- **Products**：`Login Kit`（Web Redirect URI `https://kimcat.vnoms88.cfd/oauth/callback`）+ `Content Posting API`（**`Direct Post` 已开启**）
- **Scopes**：`user.info.basic`、`video.list`、`video.upload`、`video.publish`

---

## 五、P2（Content Posting API）审核必需：Sandbox 演示录屏清单（防驳回）

TikTok for Developers 官方规则要求：**首次提审必须使用开发者后台的 `Sandbox` 环境录制完整端到端操作视频**（格式 `.mp4` 或 `.mov`，单文件 `≤ 50 MB`，最多 5 个文件，建议 1–2 分钟 1080p 清晰录屏，浏览器地址栏必须清晰可见自有域名 `https://kimcat.vnoms88.cfd`）：

1. **前置准备（Sandbox 控制台）**：
   - 在 `developers.tiktok.com` 顶部切到 **`Sandbox`** 环境，绑定 1 个用于测试的 TikTok 测试账号（Target User），启用 `Login Kit` + `Content Posting API (Direct Post)` + `video.list`。
2. **镜头 1 — 展示官网与 Login Kit 授权（验证 `user.info.basic`）**：
   - 打开 `https://kimcat.vnoms88.cfd/`，点击进入 OAuth 授权流程；
   - 展示跳转到 TikTok 官方授权同意页（清晰显示所勾选的权限），用测试账号点 **Authorize**；
   - 展示浏览器跳回 `https://kimcat.vnoms88.cfd/oauth/callback` 并成功获取授权码换取 Token，展示读取到的授权账号基本信息（头像 / 昵称 / `open_id`）。
3. **镜头 2 — 展示读取已有视频列表（验证 `video.list`）**：
   - 展示调用 `POST /v2/video/list/` 返回授权账号已发布的视频列表（验证防重复发布逻辑）。
4. **镜头 3 — 展示上传草稿与直接发布（验证 `video.upload` & `video.publish`）**：
   - 选择 1 条 B 店合规原创商品短视频；
   - **合规必拍细节（Direct Post UX 红线）**：界面必须清晰展示由用户手动确认的 **视频标题（Caption）**、**隐私级别选择（Privacy Level，如 `SELF_ONLY` / `PUBLIC_TO_EVERYONE`，且不能默认预选公开）**、**评论/合拍/拼接开关（Comment / Duet / Stitch）**，以及符合 TikTok 要求的发布声明文案与用户主动点击「Publish」按钮；
   - 展示调用上传/发布接口返回 `publish_id` 与状态查询成功，并切到 TikTok 测试账号主页/收件箱展示该视频已成功出现在草稿箱或主页（Sandbox 环境会自动设为私密可见）。
5. **上传提审**：
   - 将录好的 `.mp4` 上传至 `https://developers.tiktok.com/app/7723231197987358738/pending` 最底部的 **App review → Demo video**，点击 **`Save`** 后点 **`Submit for review`** 即可！

---

## 六、本地密钥安全存储与后续同步闭环（严禁明文入库）

- 本地密钥路径：`config/tiktok_api_secrets.json`（已在 `.gitignore` 中明确屏蔽：`config/tiktok_api_secrets.json`、`config/*_secrets.json`、`config/*_tokens.json`、`config/tiktok_ads.json`）。
- **P0（Shop OMS + ERP 打单）**：`App Key`、`App Secret`、`Service ID` 与 B 店 OAuth Token 已安全加密存入新加坡 `DDingERP Pro` PostgreSQL 数据库，实时状态 `TikTok Live · OAuth OK`；若国内主控机脚本未来需要直调 P0 接口（如达人联盟 / 图文挂车），可复用 `DDingERP Pro` 网关或按需安全同步独立密钥至本地 `config/tiktok_api_secrets.json`（严禁覆盖线上回调导致 ERP 断绑）。
- **P1（Marketing API v1.3）**：已过审上线（`App ID: 7723521154090008584`）并交付国内主控机对接 `engine/05_push_to_tiktok_ads.py`。
- **P2（Content Posting API）**：待 `developers.tiktok.com` 从 `In review` 转为 `Live` 后，用 B 店主号完成 Production 授权并同步长期凭据。
