# D 店（跨境店 `jackcao`）独立官网与 TikTok 官方 API 对接台账（脱敏版）

> **最后更新**：`2026-12-29 21:02 GMT+7`  
> **目标范围**：仅限 **D 店跨境先锋店 `jackcao`**（中国大陆主体跨境越南店，`shop_id=7494941859874899251`，店铺码 `CNVNCBRELN9J`，Chrome `9224`；单主类目 `600001 家居用品` 128 叶类目）。  
> **安全声明**：本文件为**全量脱敏协作台账**，严禁写入任何 `App Secret`、`Client Secret`、`Access Token`、`Refresh Token`、邮箱密码、个人证件号或手机号。所有本地敏感凭据仅存 `.gitignore` 屏蔽的 `config/d_shop_api_secrets.json` 与 `config/bcd_zoho_and_portal_secrets.json`。

---

## 一、D 店 TikTok 官方 API 进度总表（P0 已拉满 **`43 / 47 生效`** 含全套达人样品 API · P1 审核中 · P2 随时录屏）

| 优先级 | 平台与主体 | 应用名称 / 公开标识 | 当前状态 | 已激活权限（Scopes） | 回调地址 & ERP 验收状态 |
|---|---|---|---|---|---|
| **P0**<br>打单 + 跨境 OMS + **全套达人样品/联盟** + 选品畅销榜 + 挂车 | **TikTok Shop Partner Center**<br>`partner.tiktokshop.com`<br>Partner ID: `7494941859874899251`<br>类型：`商家内部开发者 -> TikTok Shop 商家`（中国大陆跨境 → 越南） | **`JackCao D-Shop In-House OMS`**<br>类型：`自定义` (`Custom`)<br>市场：`越南 · 跨境商家 (中国)`<br>**Service ID**: `7724540019369953032`<br>**App Key**: `6mcg3sd6ctehe` | **✅ `43 / 47` 权限全秒批 `生效`（2026-12-29 21:01 新增 +17 项达人样品/畅销榜/成长权限）！**<br>⚠️ 仅需点 1 次原授权链重新确认即可换新 Token 解锁新 17 项 | **`生效 43 / 47`**：<br>• **🔥 达人联盟与样品审批 (8 项新开秒批)**：`seller.affiliate_collaboration.read`（查待审样品）、`seller.affiliate_collaboration.write`（批/拒样品+建联）、`seller.creator_marketplace.read`（达人广场）、`seller.affiliate_messages.write`（达人IM）、`creator.affiliate_collaboration.read`、`creator.affiliate.info`、`creator.affiliate.link.write`、`creator.affiliate.share_link.read`<br>• **🔥 畅销榜/橱窗/成长/直播数据/发票 (9 项新开秒批)**：`data.bestselling.public.read`、`creator.data.live.read.public`、`creator.showcase.read/write`、`creator.account_health.read`、`seller.growth.read/write`、`seller.invoice.write`、`creator.live_promotion.read`<br>• **打单履约与订单 (6)**：`seller.fulfillment.basic`、`seller.logistics`、`seller.fulfillment.package.write`、`seller.delivery.status.write`、`seller.return_refund.basic`、`seller.order.info`<br>• **跨境全球+本土商品 (9)**：`seller.global_product.info/write/delete/category.info/image_trans_task`、`seller.product.basic/write/delete`、`serller.product.optimize`<br>• **促销/财务/分析/店铺/挂车 (11)**：`seller.promotion.info/write`、`seller.finance.info`、`seller.shop.info`、`seller.authorization.info`、`data.shop_analytics.public.read`、`seller.account_health.read/write`、`seller.official_messages.read`、`seller.shoppable.carousel`、`creator.video.write`<br>• *(未开 4 项：`Customer Service` 需补交 3–10 张客服截图提审；`Read/Manage Live Activity/Promotions`；`Redeem Info`)* | 回调：`https://jackcao.vnoms88.cfd/oauth/callback`<br>重新授权链：`https://services.tiktokshop.com/open/authorize?service_id=7724540019369953032`<br>**✅ 已接入 `https://vnoms88.cfd` (`tk_7494941859874899251`)**：首轮 `api_sync_orders` 实盘秒拉 **`4` 笔新订单**，B/C/D 三店 `ACTIVE` 全绿，主仓 `VN-01 Unitown (7697667364599875335)` 等 4 仓启用 |
| **P1**<br>广告 API | **TikTok For Business Marketing API v1.3**<br>`business-api.tiktok.com/portal/`<br>账号：`1927039256@qq.com` (`User ID 7691217096634696756`)<br>通信邮：`jackcao@vnoms88.cfd` | **`JackCao D-Shop Ads v1.3`**<br>Profile 提交号：`7724678200215191570`<br>App 记录号：`7724679111226228788`<br>角色：`Direct Advertiser` | **✅ Profile + App 已双双提审 (`Under review / Pending`)！**<br>（预计 1–3 天过审，与 B 店同款零驳回模板） | **9 项精准最小权限全提审**：<br>• `Ad account information`<br>• `Campaign` + `GMV Max`<br>• `Consolidated report` + `GMV Max reports`<br>• `Video management` + `Image management` + `GMV Max creative pre-review`<br>• `TikTok Shop` | 回调：`https://jackcao.vnoms88.cfd/oauth/callback` |
| **P2**<br>TikTok 号发视频 API | **TikTok for Developers**<br>`developers.tiktok.com`<br>账号：`1927039256@qq.com`<br>Org ID: `7724661595028112404` (`JackCao Cross-Border`) | **`JackCao D-Shop Video Publisher`**<br>**App ID**: `7724656987685996565`<br>**Client Key**: `awtqmzn9gc9yigvr`<br>Sandbox ID: `7724660198685739029`<br>Sandbox Key: `sbawx26h3yw20m81kn` | **✅ URL 归属 `Verified ✅` + 图标 + Sandbox + Target User (`@user6951250569930`) 全部持久化保存！**<br>（按老板指令暂缓扫码录屏，随时 1 次扫码即可 2 分钟完成 Demo 提审） | `Login Kit` + `Content Posting API (Direct Post: ON)`（`user.info.basic`、`video.list`、`video.upload`、`video.publish`） | 回调：`https://jackcao.vnoms88.cfd/oauth/callback`<br>发布台：`https://jackcao.vnoms88.cfd/publisher`（`configured: true`） |

---

## 二、新加坡服务器 (`43.134.88.201`) 零中断隔离部署验收（B/C 店与 ERP 零重启）

源码路径：`docs/jackcao_corp_site/` 与 `tools/deploy_jackcao_corp_site_sg.sh`，宿主机目录 `/var/www/jackcao_corp_site/`，独立容器 `jackcao-corp-site` + `jackcao-publisher-api:8093`，独立 Let's Encrypt 证书有效期至 `2027-03-29`，独立 Zoho 企业邮箱别名 `jackcao@vnoms88.cfd`（归属主邮箱 `support@vnoms88.cfd`）：

| HTTPS URL | 实测状态 | 说明 |
|---|---|---|
| `https://jackcao.vnoms88.cfd/` | **HTTP 200** | 英文跨境运营官网，展示主体 `Yongkang Qiyang E-Commerce Firm` (`USCC 92330784MAK7GM424H`) 与 `jackcao@vnoms88.cfd` |
| `https://jackcao.vnoms88.cfd/privacy-policy` | **HTTP 200** | 隐私政策（覆盖 P0 跨境 OMS + P1 Marketing API + P2 Content Posting API 与 48h 删数承诺） |
| `https://jackcao.vnoms88.cfd/terms-of-service` | **HTTP 200** | 服务条款 |
| `https://jackcao.vnoms88.cfd/oauth/callback` | **HTTP 200** | 无日志前端纯内存 OAuth 回调页（`access_log off`，支持 P0/P1 一键复制 `code` + P2 自动换 Token） |
| `https://jackcao.vnoms88.cfd/publisher` | **HTTP 200** | 100% 合规 TikTok Direct Post 发布工作台 |
| `https://jackcao.vnoms88.cfd/api/tiktok/health` | **HTTP 200** | 隔离后端健康探针（端口 `8093`，密钥仅存 `/etc/jackcao_sandbox.env` `chmod 600`） |
| `https://vnoms88.cfd/api/v1/health`、`https://kimcat.vnoms88.cfd/`、`https://gocnha.vnoms88.cfd/` | **HTTP 200** | 防回归核验全绿（`ddingerp-pro-app` / `ddingerp-postgres` / `ddingerp-nginx` / `kimcat-*` / `gncn-*` 零重启） |

---

## 三、新加坡 `DDingERP Pro` (`https://vnoms88.cfd`) B / C / D 三店联合实盘验收 (`2026-12-29 17:18 GMT+7`)

| 店铺 Key | 店铺名称 | 状态 | App Key / Service ID | Token 剩余 | ERP 订单数 | 最近同步 |
|---|---|---|---|---|---|---|
| `tk_7494953502464379278` | **B店 `Kim Cát Tâm Điện`** | `ACTIVE` | 全局默认 `6mb70go5qq2n1` | `6 天` | `36` | `2026-12-29 17:18` |
| `tk_7495154641057121753` | **C店 `Góc Nhà Của Nàng`** | `ACTIVE` | `6mc7ouoehcd3p` (`7724225882109806343`) | `6 天` | `10` | `2026-12-29 17:18` |
| `tk_7494941859874899251` | **D店 `jackcao`** | `ACTIVE` | `6mcg3sd6ctehe` (`7724540019369953032`) | `7 天` | `4`（首轮新拉） | `2026-12-29 17:18` |

> **关键经验沉淀**：跨境店（`seller.tiktokshopglobalselling.com`）若走第三方中国 ISV（`企业资源规划`）会触发 10 人门头照 + 一镜到底办公室视频严审；改用 **店铺自有登录邮箱** 注册 Partner Center 并选择 **`商家内部开发者 -> TikTok Shop 商家`**（`category_id=837776`），可直接选 `越南 · 跨境商家 (中国)`、免办公室视频秒批 `开启`，且与本店 `shop_id` 1:1 匹配畅通授权！
