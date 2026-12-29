# C 店（Góc Nhà Của Nàng）独立官网与 TikTok 官方 API 对接台账（脱敏版）

> **最后更新**：`2026-12-29 22:44 GMT+7`（C 店新增隔离应用 **`GocNha C-Shop Console & Samples`** `7724608340005963521` / `6mchau0c91n69` 秒批 **`开启` · `40 / 50 生效`**，含全套达人样品 `202508` / 带货视频 `202605` / 联盟出单 `202410` / 促销 / 财务；原 `DDingERP Pro` 打单应用零触碰，L0 永久 0 广告！）  
> **目标范围**：仅限 **C 店 `Góc Nhà Của Nàng`**（越南本土店，`shop_id=7495154641057121753`，店铺码 `VNVNLCUUL4N8`，平阳仓 `7722401668760241928` / `Kho Bình Dương Unitown`）。  
> **ABSOLUTE L0 红线**：**严禁申请、严禁配置、严禁触碰 C 店任何 TikTok Marketing API / 广告户 / GMV Max API（P1 永久跳过）！**  
> **授权状态**：**P0-A（OMS 打单 `6mc7ouoehcd3p`，14/14 权限）与 P0-B（图文/视频挂车 `6mcfqu2m8qu8s`，10 项商家权限）均已完成 C 店主账号官方 OAuth 授权并只读验真通过！** P0-A 已通过向后兼容的单店独立凭据接入新加坡 `DDingERP Pro`（B 店 `6mb70go5qq2n1` 零中断）；P2 服务端 `gncn-publisher-api` 已切换至 Production Live（`awp1fsb3p0zio055`），主号扫码按老板指令暂留空后续随时扫。  
> **安全声明**：本文件为全量脱敏协作台账，严禁写入任何 `App Secret`、`Client Secret`、`Access Token`、`Refresh Token`、邮箱密码、个人证件号或手机号。所有本地敏感凭据仅存 `.gitignore` 屏蔽的 `config/c_shop_api_secrets.json`。

---

## 一、C 店 TikTok 官方 API 申请总表（P0 已秒批上线 · P2 已正式 `Live` · P1 永久跳过）

| 优先级 | 平台与主体 | 应用名称 / 公开标识 | 当前状态 | 已激活权限（Scopes） | 回调地址 & 授权状态 |
|---|---|---|---|---|---|
| **P0-A**<br>打单 + ERP | **TikTok Shop Partner Center**<br>`partner.tiktokshop.com`<br>Partner ID: `7495159521882310374`<br>主体：`CÔNG TY TNHH DONGDING CÔNG THƯƠNG` (`0319057297`, 满1年) | **`GocNha C-Shop Internal OMS`**<br>类型：`Custom · Enterprise Resource Planning`<br>市场：`Vietnam · Local sellers`<br>**Service ID**: `7724225882109806343`<br>**App Key**: `6mc7ouoehcd3p` | **✅ 已授权 C 店 + 接入 `DDingERP Pro` 双店验真通过！** | **`Granted 14 / 14` 全部实盘生效**：<br>• **打单履约 (4)**：`seller.fulfillment.basic`、`seller.logistics`、`seller.fulfillment.package.write`、`seller.return_refund.basic`<br>• **订单 (1)**：`seller.order.info`<br>• **商品促销 (4)**：`seller.product.basic`、`seller.product.write`、`seller.promotion.info`、`seller.promotion.write`<br>• **财务/店铺/分析 (5)**：`seller.finance.info`、`seller.authorization.info`、`data.shop_analytics.public.read`、`seller.account_health.read`、`seller.official_messages.read` | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>**✅ 已授权 `7495154641057121753` (`VNVNLCUUL4N8`)**<br>已接入 `https://vnoms88.cfd` (`tk_7495154641057121753`)，拉单 HTTP 200，平阳仓 `7722401668760241928` (`Kho Bình Dương Unitown`) 实盘验真 |
| **P0-B**<br>视频挂车 + 打单一体化 | **TikTok Shop Partner Center**<br>同满 1 年主体 `Partner ID: 7495159521882310374` | **`GocNha C-Shop Shoppable Video`**<br>类型：`Custom · Shoppable Content`<br>市场：`Vietnam · Local sellers`<br>**Service ID**: `7724054998649587463`<br>**App Key**: `6mcfqu2m8qu8s` | **✅ 商家侧已授权 C 店并验真通过！** | **`Granted 10` 商家侧权限已实盘生效**（含 **`seller.shoppable.carousel` 官方图文挂车** + 打单/订单/商品/财务全能力）；达人侧 3 项（`creator.video.write` 视频挂车 / `creator.showcase.write` / `creator.affiliate.info`）后续按需走 Creator Authorization Link 授权官方达人号即可解锁 | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>**✅ 商家侧已授权 `7495154641057121753` (`has_cipher: true`)** |
| **P0-C**<br>本地中控台 & 0滑块审样专属 | **TikTok Shop Partner Center**<br>同满 1 年主体 `Partner ID: 7495159521882310374` | **`GocNha C-Shop Console & Samples`**<br>类型：`自定义 · 达人合作` (`Affiliate`)<br>市场：`Vietnam · Local sellers`<br>**Service ID**: `7724608340005963521`<br>**App Key**: `6mchau0c91n69` | **✅ 新建秒批上线（`开启`）· `40 / 50 生效`（2026-12-29 22:43）！**<br>与 `DDingERP Pro` 完全隔离 · 严守 0 广告红线 | **`生效 40 / 50`**（0 广告）：<br>• **达人样品与联盟 (4)**：`seller.affiliate_collaboration.read/write`、`seller.creator_marketplace.read`、`seller.affiliate_messages.write`<br>• **分析与畅销榜 (3)**：`data.shop_analytics.public.read`、`data.bestselling.public.read`、`creator.data.live.read.public`<br>• **订单/履约/商品/促销/财务/成长/挂车 (33)**：全量商家非广告权限全生效 | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>授权链：`https://services.tiktokshop.com/open/authorize?service_id=7724608340005963521`<br>待老板复制 `App Secret` + C 店主号点 1 次授权即接入 `:8788` 与 `:8788/sample-audit` |
| **P1**<br>广告 API | **TikTok For Business Marketing API** | **🚫 永久跳过（老板明令不申请）** | **BLOCKED BY L0** | 0 申请、0 广告户关联、0 广告代码 | 严禁触碰 C 店广告户 |
| **P2**<br>TikTok 号发视频 API | **TikTok for Developers**<br>`developers.tiktok.com`<br>账号：`gocnha@vnoms88.cfd`<br>Org ID: `7724387646360929301` (`Goc Nha Cua Nang`) | **`GocNha C-Shop Video Publisher`**<br>**App ID**: `7724381425270130709`<br>**Client Key**: `awp1fsb3p0zio055`<br>Sandbox ID: `7724380072517584916`<br>Sandbox Key: `sbawqj46y04ai9ngsn` | **✅ 服务端已切换 `Production · Live`（`client_key_prefix: awp1fs...`）！**<br>仅重建 `gncn-publisher-api`，其他容器零重启 | **Products**：`Login Kit` + `Content Posting API (Direct Post: ON)`<br>**Scopes (4)**：`user.info.basic`、`video.list`、`video.upload`、`video.publish` | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>`/api/tiktok/health` HTTP 200 (`configured: true`)；主号 `/publisher` 扫码按老板指令暂留空，后续随时扫码即用 |

---

## 二、新加坡服务器 (`43.134.88.201`) 零中断隔离部署验收（ERP & B 店零重启）

源码路径：`docs/gncn_corp_site/`（已通过 `test_79` 零广告词门禁 + `py_compile` 校验，宿主机目录 `/var/www/gncn_corp_site/`，独立容器 `gncn-corp-site` + `gncn-publisher-api:8092`，独立 Let's Encrypt 证书有效期至 `2027-03-28`，独立 Zoho 企业邮箱别名 `gocnha@vnoms88.cfd`）：

| HTTPS URL | 实测状态 | 说明 |
|---|---|---|
| `https://gocnha.vnoms88.cfd/` | **HTTP 200** | 英文商户官网（0 广告词），已露出注册主体 `CÔNG TY TNHH DONGDING CÔNG THƯƠNG (DONGDING INDUSTRY AND TRADING COMPANY LIMITED)` 与企业码 `0319057297` |
| `https://gocnha.vnoms88.cfd/privacy-policy` | **HTTP 200** | 隐私政策（仅 P0 履约挂车 + P2 有机视频发布 + 48h 删数承诺） |
| `https://gocnha.vnoms88.cfd/terms-of-service` | **HTTP 200** | 服务条款 |
| `https://gocnha.vnoms88.cfd/oauth/callback` | **HTTP 200** | 无日志前端纯内存 OAuth 回调页（`access_log off`，自动换 Token） |
| `https://gocnha.vnoms88.cfd/publisher` | **HTTP 200** | 100% 合规 TikTok Direct Post 发布工作台（Privacy 默认不选、互动开关默认关、商业披露与 Music Usage 声明） |
| `https://gocnha.vnoms88.cfd/tiktokeEst24xmdsin8CAXmzO0Ou6c5am0XGkI.txt` | **HTTP 200** | TikTok for Developers URL Prefix 归属验证文件（已 `Verified ✅`） |
| `https://gocnha.vnoms88.cfd/api/tiktok/health` | **HTTP 200** | 隔离后端容器健康探针（`configured: true`，密钥仅存 `/etc/gncn_sandbox.env` `chmod 600`） |
| `https://vnoms88.cfd/` & `https://kimcat.vnoms88.cfd/` | **HTTP 200** | 防回归核验通过（原 ERP 与 B 店容器零重启、零中断） |

---

## 三、2026-12-29 实盘验收与双店 ERP 接入台账

1. **Step 1 — C 店 P0-A & P0-B 官方 OAuth 授权与只读验真（`2026-12-29 14:41 GMT+7`）**：
   - 通过 `engine/c_shop_official_api.py` 完成 P0-A (`6mc7ouoehcd3p`, 14 项权限) 与 P0-B (`6mcfqu2m8qu8s`, 10 项商家权限含 `seller.shoppable.carousel`) 换取长期 Token 并存入本地 `.gitignore` 屏蔽的 `config/c_shop_api_secrets.json`（0 密钥入库）；
   - `get_authorized_shops` 实盘命中 **`7495154641057121753`**（`Góc Nhà Của Nàng`，`VN`，`LOCAL`，`VNVNLCUUL4N8`，`has_cipher: true`），`search_c_shop_orders` 返回 **HTTP 200 (`code=0`)**。
2. **Step 2 — 新加坡服务器 P2 生产切换（`2026-12-29 14:31 GMT+7`）**：
   - 备份原环境至 `/root/gncn_sandbox.env.bak_20261229`，静默更新 `/etc/gncn_sandbox.env`（`chmod 600`）为生产 `TIKTOK_CLIENT_KEY=awp1fsb3p0zio055` + 32 位生产密钥，**仅重建 `gncn-publisher-api` 容器**（`DDingERP Pro`、`nginx`、`kimcat-*`、`gncn-corp-site` 零重启）；
   - `curl -fsS https://gocnha.vnoms88.cfd/api/tiktok/health` 实测返回 HTTP 200、`configured: true`、`client_key_prefix: "awp1fs..."`；老板指令主号 `/publisher` 扫码先留空，后续随时扫码即完成 `creator_info` 绑定。
3. **Step 3 — 新加坡 `DDingERP Pro`（`https://vnoms88.cfd`）多店向后兼容升级与 B/C 双店联合验真（`2026-12-29 14:46 GMT+7`）**：
   - 先做完整备份 `/root/backups/ddingerp_pre_multishop_20261229/`（代码 + `pg_dump`），平滑为 `shops` 表追加 3 个默认空字符串列（`tiktok_app_key`、`tiktok_app_secret`、`tiktok_service_id`），后端在 `main.py` 新增 `_get_tiktok_client_for_shop(db, shop)` 按店解析凭据（为空自动回退全局 B 店 `6mb70go5qq2n1`），`_serialize_bootstrap` 严格脱敏仅输出 `hasCustomApp` / `appKeyHint`；仅重建 `ddingerp-pro-app` + `nginx -s reload`（0 报错）。
   - **B 店防回归验真 (`tk_7494953502464379278` · `Kim Cát Tâm Điện`)**：`tiktok_app_key=''` 自动回退 `6mb70go5qq2n1`，`ensure_fresh_token` / `get_authorized_shops` / `search_orders` / `warehouses` 全绿；
   - **C 店实盘接入验真 (`tk_7495154641057121753` · `Góc Nhà Của Nàng`)**：独立 `tiktok_app_key='6mc7ouoehcd3p'`（`hasCustomApp: true`），`ensure_fresh_token` / `get_authorized_shops` / `search_orders` 全绿，`GET /logistics/202309/warehouses` 实盘核验平阳主仓 **`7722401668760241928` (`Kho Bình Dương Unitown`, `SALES_WAREHOUSE`, `ENABLED`, `is_default: true`)**；
   - 联合执行 `api_sync_orders`（`2026-12-29 14:46`）：双店同步 `ok: true`（0 错误），且 `vnoms88.cfd/api/v1/health`、`kimcat.vnoms88.cfd/`、`gocnha.vnoms88.cfd/api/tiktok/health` 全部 **HTTP 200**。
4. **后续按需可选动作**：
   - 待 C 店方便时，打开 `https://gocnha.vnoms88.cfd/publisher` 用 C 店官方 TikTok 账号扫码授权 1 次解锁 P2 发片与 `creator_info`；
   - 若未来要使用 P0-B 的 `creator.video.write`（官方视频挂小黄车），在 Partner Center 生成 P0-B 的 `Creator Authorization Link` 用官方达人号授权 1 次即可；
   - 若未来需要在 `DDingERP Pro` 明文查看 C 店买家姓名/电话用于售后电联，可按 B 店同款流程在 Partner Center 为 C 店 P0-A 补申 `客户 PII`（当前不阻碍拉单与官方 A6 PDF 面单打印）。
