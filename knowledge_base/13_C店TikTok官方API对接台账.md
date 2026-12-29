# C 店（Góc Nhà Của Nàng）独立官网与 TikTok 官方 API 对接台账（脱敏版）

> **最后更新**：`2026-12-29 02:13 CST (01:13 GMT+7)`  
> **目标范围**：仅限 **C 店 `Góc Nhà Của Nàng`**（越南本土店，`shop_id=7495154641057121753`，平阳仓 `7722401668760241928`）。  
> **ABSOLUTE L0 红线**：**严禁申请、严禁配置、严禁触碰 C 店任何 TikTok Marketing API / 广告户 / GMV Max API（P1 永久跳过）！**  
> **授权状态**：按老板 `2026-12-28` 拍板指令 **`"c店 P0先去申请api 我到时候再授权"`**，两款 P0 定制应用已完成资质审核上线并开启全部目标权限，**暂未授权绑定 C 店（随时等老板拍板一键授权）**。  
> **安全声明**：本文件为全量脱敏协作台账，严禁写入任何 `App Secret`、`Client Secret`、`Access Token`、`Refresh Token`、邮箱密码、个人证件号或手机号。所有本地敏感凭据仅存 `.gitignore` 屏蔽的 `config/c_shop_api_secrets.json`。

---

## 一、C 店 TikTok 官方 API 申请总表（P0 已秒批上线 · P2 已正式 `Live` · P1 永久跳过）

| 优先级 | 平台与主体 | 应用名称 / 公开标识 | 当前状态 | 已激活权限（Scopes） | 回调地址 & 授权状态 |
|---|---|---|---|---|---|
| **P0-A**<br>打单 + ERP | **TikTok Shop Partner Center**<br>`partner.tiktokshop.com`<br>Partner ID: `7495159521882310374`<br>主体：`CÔNG TY TNHH DONGDING CÔNG THƯƠNG` (`0319057297`, 满1年) | **`GocNha C-Shop Internal OMS`**<br>类型：`Custom · Enterprise Resource Planning`<br>市场：`Vietnam · Local sellers`<br>**Service ID**: `7724225882109806343`<br>**App Key**: `6mc7ouoehcd3p` | **✅ 资质 `Approved` + 已上线 (`On · Beta Testing`)！**<br>（支持授权最多 25 家店，0 待审、0 报错） | **`Active 14 / 14`（0 审核中）**：<br>• **打单履约 (4)**：`seller.fulfillment.basic`（面单打印/发货）、`seller.logistics`、`seller.fulfillment.package.write`、`seller.return_refund.basic`<br>• **订单 (1)**：`seller.order.info`<br>• **商品促销 (4)**：`seller.product.basic`、`seller.product.write`、`seller.promotion.info`、`seller.promotion.write`<br>• **财务/店铺/分析 (5)**：`seller.finance.info`、`seller.authorization.info`、`data.shop_analytics.public.read`、`seller.account_health.read`、`seller.official_messages.read` | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>**授权状态：待老板拍板后授权 C 店（当前 0 授权）** |
| **P0-B**<br>视频挂车 + 打单一体化 | **TikTok Shop Partner Center**<br>同满 1 年主体 `Partner ID: 7495159521882310374` | **`GocNha C-Shop Shoppable Video`**<br>类型：`Custom · Shoppable Content`<br>市场：`Vietnam · Local sellers`<br>**Service ID**: `7724054998649587463`<br>**App Key**: `6mcfqu2m8qu8s` | **✅ 资质 `Approved` + 已上线 (`On · Beta Testing`)！**<br>（单应用同时拥有视频/图文挂车 + 打单全能力） | **`Active 13 / 13`（0 审核中）**：<br>• **视频/图文挂小黄车 (4)**：**`creator.video.write`（官方视频挂车）**、**`seller.shoppable.carousel`（官方图文挂车）**、**`creator.showcase.write`（橱窗挂品）**、`creator.affiliate.info`<br>• **打单/订单/商品/财务 (9)**：`seller.fulfillment.basic`、`seller.logistics`、`seller.fulfillment.package.write`、`seller.order.info`、`seller.product.basic`、`seller.product.write`、`seller.finance.info`、`seller.authorization.info`、`seller.account_health.read` | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>**授权状态：待老板拍板后授权 C 店（当前 0 授权）** |
| **P1**<br>广告 API | **TikTok For Business Marketing API** | **🚫 永久跳过（老板明令不申请）** | **BLOCKED BY L0** | 0 申请、0 广告户关联、0 广告代码 | 严禁触碰 C 店广告户 |
| **P2**<br>TikTok 号发视频 API | **TikTok for Developers**<br>`developers.tiktok.com`<br>账号：`gocnha@vnoms88.cfd`<br>Org ID: `7724387646360929301` (`Goc Nha Cua Nang`) | **`GocNha C-Shop Video Publisher`**<br>**App ID**: `7724381425270130709`<br>**Client Key**: `awp1fsb3p0zio055`<br>Sandbox ID: `7724380072517584916`<br>Sandbox Key: `sbawqj46y04ai9ngsn` | **✅ `Production · Live`（已正式过审上线！）**<br>• 上线时间：`Dec 28, 2026 2:00 PM`<br>• URL 归属：`Verified ✅`<br>• 沙盒 4 接口全通 + Demo 录屏已过审 | **Products**：`Login Kit` + `Content Posting API (Direct Post: ON)`<br>**Scopes (4)**：`user.info.basic`、`video.list`、`video.upload`、`video.publish` | 回调：`https://gocnha.vnoms88.cfd/oauth/callback`<br>Sandbox 实测目标号：`@user6951250569930`（`SEND_TO_USER_INBOX` + `PUBLISH_COMPLETE` 双通） |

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

## 三、后续操作指引（等老板随时拍板）

1. **P0 授权 C 店（随时可执行）**：
   - 若未来接 `DDingERP Pro` 打单：在 Partner Center 将对应 App 的 `Redirect URL` 指向 ERP 回调或在 `https://gocnha.vnoms88.cfd/oauth/callback` 拿授权码；
   - 两款 P0 应用（`7724225882109806343` OMS 打单 / `7724054998649587463` 视频挂车+打单）均已处于 **`On`** 态且权限全绿 `Active`，老板随时可从 Partner Center 复制 `Seller Authorization Link`（与挂车所需 `Creator Authorization Link`）用 C 店账号点授权即可立即调用！
   - 若后续需在 ERP 明文展示买家姓名/电话，再按需在 `Order Information` / `Fulfillment Basic` 点 `Request access` 补申 PII 敏感数据（不阻碍当前拉单与官方 PDF 面单打印）。
2. **P0-A / P0-B / P2 生产密钥与本机 `:8788` 已全部就绪（2026-12-29 12:30 VN）**：
   - P0-A (`6mc7ouoehcd3p`, 40位)、P0-B (`6mcfqu2m8qu8s`, 40位)、P2 (`awp1fsb3p0zio055`, 32位) 生产密钥已安全写入 `.gitignore` 屏蔽的 `config/c_shop_api_secrets.json`（0 明文入库）；
   - 本机 `:8788` 已上线独立引擎 `engine/c_shop_official_api.py`（硬锁 `ADS_API_ALLOWED=False`）与 **⑦ C店API** 面板（支持粘贴回调 `code` 一键换 Token、拉单、查官方面单 PDF）；
   - **发现两个必须等老板介入 1 次的实盘门禁**：(a) Hubstudio `57880` 当前登录的是 C 店**子账号**，TikTok 官方授权页提示“无法授权子账号，请使用商家主账号重试”，需老板在已登 **C 店主账号** 的浏览器点 2 条官方授权链（P0-A `7724225882109806343` + P0-B `7724054998649587463`）并把回调页 `code` 粘给我；(b) 新加坡腾讯云 OrcaTerm WebShell 因超时掉线，需老板在已打开的内置浏览器重登 1 次，随后我立即切换 `gncn-publisher-api` 至 P2 生产 + 在 `DDingERP Pro` 新增 per-shop `app_key` 并入 C 店（完全不动 B 店 `6mb70go5qq2n1`）。
3. **P2 已过审 `Live`，随时可直接切换正式号部署**：
   - `App ID 7724381425270130709`（`Client Key: awp1fsb3p0zio055`）已于 `Dec 28, 2026 2:00 PM` 正式过审 **`Production · Live ✅`**！只需把新加坡服务器 `/etc/gncn_sandbox.env` 切换为 Production `Client Key + Client Secret`（0 重启其他容器），再用 C 店官方 TikTok 账号扫码授权 1 次，即可直连 `https://gocnha.vnoms88.cfd/publisher` 与本地自动化发片！
