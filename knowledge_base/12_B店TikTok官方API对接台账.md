# B 店（Kim Cát Tâm Điện）独立官网与 TikTok 官方 API 对接台账（脱敏版）

> **最后更新**：`2026-12-28 13:40 GMT+8`（国内主控机完成 P1 OAuth 长期 Token 换取与 B 店 5 项纯只读接口实盘验真）  
> **目标范围**：仅限 **B 店 `Kim Cát Tâm Điện`**（越南本土店，`shop_id=7494953502464379278`，广告户 `advertiser_id=7711302844036775943`）；**L0 铁律：严禁触碰 C 店**，严禁泄露任何 `App Secret / Access Token`。  
> **安全声明**：本文件为**全量脱敏协作台账**，严禁包含任何 `App Secret`、`Client Secret`、`Access Token`、`Refresh Token`、邮箱密码或个人手机号。所有敏感密钥仅存放于本机已被 `.gitignore` 屏蔽的 `config/tiktok_api_secrets.json` 与 `config/tiktok_ads.json`。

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

| 优先级 | 平台与入口 | 应用名称 / 公开标识 | 当前状态 | 回调地址 | 只读 API 验真状态 | 关键待办 / 卡点说明 |
|---|---|---|---|---|---|---|
| **P0** | **TikTok Shop Partner Center**<br>`partner.tiktokshop.com` | **`KimCat B-Shop Internal OMS`**<br>Partner ID: `7495062251069736690`<br>Service ID: `7722954195050022663`<br>App Key: `6mb70go5qq2n1`<br>类型：越南 · 本地商家 · 自定义服务 | **`草稿`（20 项权限已全部开启 `生效 20`，含打单 + 图文/视频挂车）** | `https://kimcat.vnoms88.cfd/oauth/callback` | 待上线授权后验真 | 发布前官方要求「服务商注册审核」提交**注册满 1 年的真实公司营业执照**；因 B 店为个人店暂无满 1 年合法主体（严禁使用虚假/他人执照或混用 C 店新执照），当前安全保留草稿。打单暂走现有合规 ERP/ISV 授权，具备合法满 1 年主体后即可一键发布授权。 |
| **P1** | **TikTok For Business Marketing API v1.3**<br>`business-api.tiktok.com/portal/` | **Profile**：`Kim Cat Tam Dien` (`Direct Advertiser`)<br>**App**：**`KimCat B-Shop Ads v1.3`**<br>App ID: `7723521154090008584`<br>对接代码：`engine/05_push_to_tiktok_ads.py` | **已正式通过（Approved · Online: ON）！**<br>9 项精准权限全部获批并完成 B 店 OAuth 授权 | `https://kimcat.vnoms88.cfd/oauth/callback` | **✅ 5 项 B 店纯只读接口全部实盘验真通过（`2026-12-28`）**：<br>1. `GET /advertiser/info/` (`Kim Cát Tâm Điện`, `STATUS_ENABLE`)<br>2. `GET /gmv_max/store/list/` (`store_id=7494953502464379278`, `VNLCNYW2NE`, `ACTIVE`)<br>3. `GET /gmv_max/campaign/get/` + `/campaign/gmv_max/info/`（22 个计划 / 8 在跑，精确读取 `budget`、`roas_bid`、`item_group_ids`）<br>4. `GET /gmv_max/report/get/` (`campaign_id` 维度，近 7 天 `1,919,207₫` 消耗 / `97` 单 / `3,221,143₫` GMV / ROI `1.68`)<br>5. `GET /gmv_max/report/get/` (`item_id` 创意视频维度，含 2s/6s 留存、CTR、CVR、消耗/单量/ROI、投放状态，笔记本支架单品即返回 `813` 条视频明细；注：`/gmv_max/video_list/report/get/` 为 404，v1.3 官方统一走 `/gmv_max/report/get/` + `dimensions=["item_id"]`) | 长期 `access_token` 已安全写入国内主控机本地 `.gitignore` 屏蔽文件（`config/tiktok_api_secrets.json` 与 `config/tiktok_ads.json`，当前保持 `mode="browser"` 零自动写操作）；待老板拍板改造方案后正式接入 `WF12`、`WF27/WF19F`、`05_push_to_tiktok_ads.py`。 |
| **P2** | **TikTok for Developers**<br>`developers.tiktok.com/portal/apps` | **`KimCat B-Shop Video Publisher`**<br>账号：`support@vnoms88.cfd`<br>App ID: `7723231197987358738`<br>Client Key: `awdcdu3rhnpuvusy`<br>Sandbox Key: `sbawjytp2r7zpgx0ei` | **`Production · In review`（已正式送审！）** | `https://kimcat.vnoms88.cfd/oauth/callback` | **Sandbox 全 4 项接口实盘验真通过！**<br>`user.info.basic` + `video.list (HTTP 200)` + `video.upload (SEND_TO_USER_INBOX)` + `video.publish (PUBLISH_COMPLETE)` | 已实录并上传端到端合规 Sandbox 演示视频 `kimcat_p2_sandbox_demo.mp4`（2m14s / 1.51 MB），0 报错提交成功，静待官方审核放行。 |

---

## 四、已申请 / 已开启权限（Scopes）明细

### 1. P0 — TikTok Shop Partner Center（`KimCat B-Shop Internal OMS`，共 20 项 `生效`）
- **打单与履约（4 项）**：`Fulfillment Basic`（`seller.fulfillment.basic`，含 `Get Package Shipping Document` 打印面单与 26 个发货接口）、`Logistics Basic`（`seller.logistics`）、`Package Split And Combine`（`seller.fulfillment.package.write`）、`Return & Refund Basic`（`seller.return_refund.basic`）
- **订单（1 项）**：`Order Information`（`seller.order.info`）
- **商品与促销（4 项）**：`Product Basic`（`seller.product.basic`）、`Product Modify`（`seller.product.write`）、`Promotion Information`（`seller.promotion.info`）、`Promotion Modify`（`seller.promotion.write`）
- **财务（1 项）**：`Finance Information`（`seller.finance.info`）
- **店铺与分析（4 项）**：`Shop Authorized Information`（`seller.authorization.info`）、`TikTok Shop Analytics`（`data.shop_analytics.public.read`）、`Account Health`（`seller.account_health.read`）、`Read Seller Center Messages and Notifications`（`seller.official_messages.read`）
- **商家达人联盟（4 项）**：`Read Seller Affiliate Collaboration`、`Manage Seller Affiliate Collaboration`、`Manage Affiliate Messages`、`Read Creator Marketplace`
- **图文挂车 & 视频挂车（2 项，2026-12-25 追开）**：
  - `Shoppable Carousel`（`seller.shoppable.carousel` — 7 个接口：`Get Shop Carousel Permission`、`Upload Shop Image / Materials`、`List / Delete Shop Materials`、`Check Material Statuses` 等，店铺图文自动发片素材库）
  - `Content Posting`（`creator.video.write` — 16 个接口：含 **`Post Shoppable Photos` / `Upload Shoppable Photo File`（官方图文挂小黄车）**、**`Post Shoppable Video` / `Upload Shoppable Video File`（官方视频挂小黄车）**、`Create Video Precheck Task`、`Add / Get Showcase Products`、`Search Music` 等）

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

## 六、本地密钥安全存储规范与 2026-12-28 验真落库记录（严禁入库）

- **本地隔离路径**：`config/tiktok_api_secrets.json` 与 `config/tiktok_ads.json`（已通过 `git check-ignore -v` 双重确认被 `.gitignore:22` 与 `.gitignore:24` 严格屏蔽，永不随 `git push` 上传）。
- **单店硬锁红线**：OAuth 授权回调返回多个广告户 ID 时，所有 B 店脚本代码层**强制锁死** `advertiser_id == "7711302844036775943"` 且 `store_id == "7494953502464379278"`（`Kim Cát Tâm Điện`），绝不访问其他广告户或 C 店。
- **P1 实盘只读验真闭环（`2026-12-28 13:38 GMT+8` 已完成）**：
  1. 在国内主控机通过 `POST /open_api/v1.3/oauth2/access_token/` 成功换取 B 店长期 `access_token`（`code=0`，9 项权限全齐）并写入上述 2 个 `.gitignore` 隔离文件（保持 `mode="browser"` 不擅自切写操作）；
  2. `engine/05_push_to_tiktok_ads.py::test_api_connection()` 及 `/gmv_max/store/list/`、`/gmv_max/campaign/get/`、`/campaign/gmv_max/info/`、`/gmv_max/report/get/`（`campaign_id` 与 `item_id` 双维度）共 **5 项纯只读接口全部 `code=0 OK`**；
  3. **阶段 1 + 阶段 2 + 8788 中控台全量落地验收通过（`2026-12-28 13:55 GMT+8`）**：
     - 新建 B 店单户硬锁客户端 `engine/tiktok_marketing_api_client.py`（强制锁死 `7711302844036775943` / `7494953502464379278`，严禁 C 店与其他广告户）；
     - **阶段 1（只读切换）**：`WF12 --read`（官方 API 优先）、`WF27 --pull-live`（实盘拉取 5 主品 `405` 条单视频漏斗，`data_source=official_marketing_api_v1.3`）、`WF19F`（透传官方 API 漏斗源）与 `WF13`（精确合入官方 API 逐日花费/收入）全部实跑通过；
     - **阶段 2（V2 双门禁安全直传）**：`engine/05_push_to_tiktok_ads.py` 接入 `in_stock=true` + 视觉终审 (`05_approved_ready` / `approved`) 双门禁与单店硬锁，默认仅传 B 店素材库（0 改在跑预算与 ROI）；
     - **8788 中控台同步升级**：`web/app.py` 新增 `/api/bshop_official_api`（含 12ms 磁盘缓存与强制刷新）与 `sync_wf27_api` 一键同步；`web/index.html` 上线顶部 P1 实时状态胶囊、B 店官方 API 实时盘面表、V2 到仓双门禁看板与 TAB 5 官方计划快捷下拉；永久回归测试 **`74/74 PASS`**（含 `test_74`）。
