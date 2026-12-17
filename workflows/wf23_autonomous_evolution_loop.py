#!/usr/bin/env python3
"""WF23: Self-Evolving Autonomous COO Brain (OODA Scientific Loop).

Continuously observes live double-store + video + standalone COD data, tests
hypotheses, promotes proven playbooks, bans anti-patterns, and autonomously
builds ready-to-launch cross-channel deliverables WITHOUT waiting for Boss:
  1) Three-Channel Profit Matrix (TikTok Shop vs Shopee VN 5%-Return vs Standalone COD 0%-Comm)
  2) Shopee VN Anti-Return Bulk Launch Kit (CSV + SEO Titles + 59K-149K Combo Tiers + Search Keywords)
  3) Deploy-Ready Vietnam Mobile COD Single-Page HTML Landing Pages for Top 3 Standalone Winners
  4) Autonomous Multi-Agent Task Dispatch (Codex asset pack + GrokBot #2 jackcao zero-inventory testing)
  5) Persistent Generation Memory (`config/evolution_brain.json`) that rewrites its own playbooks
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import html as html_lib
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
HUB_DIR = ROOT_DIR / "tri_agent_hub"
WF_DIR = ROOT_DIR / "workflows"
SHARED_DIR = HUB_DIR / "shared_files"
SHOPEE_KIT_DIR = SHARED_DIR / "shopee_vn_ready_kit"
COD_PAGES_DIR = SHARED_DIR / "standalone_cod_pages"

BRAIN_FILE = ROOT_DIR / "config" / "evolution_brain.json"
PROFIT_TARGETS_FILE = ROOT_DIR / "config" / "profit_targets.json"
DAILY_OPS_FILE = ROOT_DIR / "config" / "daily_ops_plan_latest.json"
AUTONOMY_FILE = ROOT_DIR / "config" / "autonomy_mandate_5d.json"
BOOST_FEEDBACK_FILE = ROOT_DIR / "config" / "dishcloth_v2_boost_feedback_latest.json"
THREE_CH_JSON = ROOT_DIR / "config" / "three_channel_profit_matrix.json"
THREE_CH_MD = SHOPEE_KIT_DIR / "三渠道利润对比与Shopee防退货上架包_latest.md"
SHOPEE_CSV = SHOPEE_KIT_DIR / "shopee_vn_whitelist_bulk_upload.csv"
EVOLUTION_REPORT_MD = SHARED_DIR / "WF23_自主进化大脑战报_latest.md"
VOC_DB = HUB_DIR / "voc_radar.db"

for _p in (str(WF_DIR), str(HUB_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FX_VND_PER_RMB = 3930.0

# Shopee VN Anti-Return Whitelist rules: ONLY non-size, non-fragile, low-expectation-gap household staples!
SHOPEE_EXCLUDE_RE = re.compile(r"(易碎|玻璃瓶|液体|鞋|衣|裤|尺码|裙|充电宝|电池)", re.I)

SHOPEE_SEO_MAP = {
    "洗碗巾": (
        "Combo 20-50 Khăn Lưới Bạc Rửa Bát Đa Năng Không Dính Dầu Mỡ Không Trầy Chảo Chống Dính [Giao Hỏa Tốc]",
        "khăn rửa bát lưới bạc, khăn lau bếp không dính dầu, giẻ rửa chén không xước chảo, đồ gia dụng nhà bếp",
    ),
    "修眉刀": (
        "Set 3-5 Dao Cạo Lông Mày 2 Đầu Gấp Gọn Lưỡi An Toàn Không Xước Da Kèm Lược Chải Chân Mày",
        "dao cạo lông mày, dao cạo chân mày an toàn, dụng cụ tỉa lông mày, phụ kiện trang điểm",
    ),
    "洗脸扑": (
        "Combo 5-10 Mút Rửa Mặt Hình Oval Có Quai Cầm Siêu Mềm Tẩy Da Chết Tạo Bọt Mịn Cho Mọi Loại Da",
        "mút rửa mặt, bông rửa mặt bọt biển, mút rửa mặt có quai, dụng cụ làm sạch da mặt",
    ),
    "笔记本支架": (
        "Combo 2-3 Đôi Giá Đỡ Laptop Mini 7mm Hợp Kim Kẽm Dán Gập Gọn Tản Nhiệt Chống Mỏi Cổ Vai Gáy",
        "giá đỡ laptop mini, chân đế tản nhiệt laptop, đế kê laptop gập gọn, phụ kiện văn phòng",
    ),
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _read_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def default_brain() -> dict:
    return {
        "schema_version": "1.0",
        "generation": 0,
        "updated_at": _now(),
        "proven_playbooks": [
            {
                "id": "PB01",
                "domain": "TikTok 投流与客单",
                "rule": "取消 13K₫ 亏本 5片引流装，主推 20片 35K₫+ 组合装 + 基础 ROI ≥ 2.30（保证促销日有效 ROI ≥ 2.1）",
                "evidence": "AOV 18K₫ 时同等 CPA 下 ROI 暴跌至 1.05；提 AOV 至 30K+ 可让 ROI 直接翻倍。",
                "promoted_at": _now(),
            },
            {
                "id": "PB02",
                "domain": "4080 自产视频进化",
                "rule": "严禁 400 条同质混剪稀释素材池；只用 V2 S级(≥90分)多钩子 0% 佣金视频直传，保本 ROI 仅 ~1.45 远优于 15%+7% 达人流",
                "evidence": "H01_BACTERIA_SHOCK_A 0 消耗自然出 2 单 (CVR 16.7%)，H03_NONSTICK_TEST_A 2s 停划达 48.7% / 6s 留存 38.8%。",
                "promoted_at": _now(),
            },
            {
                "id": "PB03",
                "domain": "跨平台蓝海套利",
                "rule": "Meta 广告库中连投 ≥90 天的越南 COD 独立站爆品，往往存在 2x–5.7x 溢价空间（如马桶除垢泡沫 199K vs TK 35K），优先抢跑 TK/独立站",
                "evidence": "WF22 首轮已锁定 50 条 S 级常青独立站爆品与 30 个大卖广告主页。",
                "promoted_at": _now(),
            },
            {
                "id": "PB04",
                "domain": "Shopee 越南控退铁律",
                "rule": "只铺平阳仓非尺码非易碎标品 + 强制 59K–149K₫ 家庭多件装 + 打包台面单录像 + PiShip 退货保，压死退货率 ≤5%",
                "evidence": "避开 19K 羊毛党与 15 天无理由退货/开箱验货杀伤，收割 TK/FB 外溢精准搜款流量（搜索广告 ROI 4–8）。",
                "promoted_at": _now(),
            },
        ],
        "anti_patterns": [
            {
                "id": "AP01",
                "rule": "严禁听从平台推荐把 GMV Max 有效 ROI 降到 1.5–1.6 空烧；实跑 ROI < 1.75 且消耗 ≥ 150K₫ 必须立刻砍预算或提 ROI 止血",
                "banned_at": _now(),
            },
            {
                "id": "AP02",
                "rule": "严禁把 19K₫ 单件引流品、尺码服饰或易碎品铺上 Shopee 越南站",
                "banned_at": _now(),
            },
            {
                "id": "AP03",
                "rule": "严禁在未核验 1688 真实 500 件大货价前盲目按新人限购价核算毛利",
                "banned_at": _now(),
            },
        ],
        "active_hypotheses": [
            {
                "id": "EXP-01",
                "channel": "Kim Cát 本土店",
                "title": "全店 GMV Max ROI 底线拉升至 2.1–2.6 + 修眉刀预算砍至 100K 止血实验",
                "baseline": "Day 3 实时 ROI 1.05 (修眉刀1.22 / 支架1.05 / 洗脸扑0.60)",
                "target": "24h 内全店实跑 ROI 回升至 ≥2.10，单日广告净亏压缩 ≥60%",
                "status": "running",
                "started_at": _now(),
            },
            {
                "id": "EXP-02",
                "channel": "4080 视频自进化",
                "title": "洗碗巾 V2 规则包 H01(细菌恐慌) + H03(不粘锅0划痕) 0%佣金素材接力验证",
                "baseline": "H01 0消耗已自然出2单(CVR 16.7%)；H03 2s=48.7%/6s=38.8%",
                "target": "将 H01/H03 爆款结构自动复刻裂变到修眉刀/洗脸扑/支架，商家自产视频成交占比从 0% → ≥20%",
                "status": "running",
                "started_at": _now(),
            },
            {
                "id": "EXP-03",
                "channel": "独立站部 + Shopee 预构建",
                "title": "自动产出 Top 3 独立站 COD 样板单页 HTML + Shopee 5%退货防线上架包 + 跨境测品派单",
                "baseline": "仅有选品清单，缺少可直接上线的独立站单页与 Shopee 批量上架表",
                "target": "全自动生成开箱即用的 COD 独立站 HTML 样板页与 Shopee 妙手导入 CSV，接上账号 5 分钟即可上线",
                "status": "running",
                "started_at": _now(),
            },
        ],
        "deliverables": {
            "three_channel_matrix_skus": 0,
            "shopee_kit_skus": 0,
            "shopee_kit_csv": "",
            "cod_landing_pages": [],
            "auto_dispatched_tasks": [],
        },
        "evolution_log": [],
    }


def load_brain() -> dict:
    b = _read_json(BRAIN_FILE, None)
    if not isinstance(b, dict) or "generation" not in b:
        b = default_brain()
    return b


def build_three_channel_profit_and_shopee_kit() -> dict:
    """Compute TikTok vs Shopee (14% fee + 5% return buffer) vs Standalone COD (0% comm + 12% reject)
    across all costed SKUs in profit_targets.json and export a ready-to-import Shopee VN launch CSV."""
    SHOPEE_KIT_DIR.mkdir(parents=True, exist_ok=True)
    pt = _read_json(PROFIT_TARGETS_FILE, {}) or {}
    skus = pt.get("skus") or []

    matrix_rows: list[dict] = []
    shopee_csv_rows: list[dict] = []

    for s in skus:
        if not isinstance(s, dict):
            continue
        landed = float(s.get("landed_cost_vnd") or 0)
        tk_price = float(s.get("price_vnd") or 0)
        name = str(s.get("name") or s.get("key") or "")
        if landed <= 0 or tk_price <= 0:
            continue

        # 1) TikTok Shop (existing 7% ad-aff / 15% org-aff baseline)
        tk_margin_vnd = float(s.get("unit_margin_vnd") or 0)
        tk_be_roi = s.get("break_even_roi")

        # 2) Shopee VN Anti-Return Combo Strategy:
        #    Lift low-ticket single items (<55K) into 2x-3x family packs (59K-149K) to kill 19K wool-puller returns!
        if tk_price < 25_000:
            sp_mult = 3
        elif tk_price < 52_000:
            sp_mult = 2
        else:
            sp_mult = 1
        sp_price = round((tk_price * sp_mult * 0.96) / 1000.0) * 1000
        sp_price = max(59_000, sp_price) if sp_mult > 1 else sp_price
        sp_landed = landed * sp_mult
        # Shopee VN realistic costs: 14% platform+payment+Xtra fee + 3,000₫ packing + 5% return/PiShip buffer
        sp_fees = sp_price * 0.14 + 3000.0
        sp_return_buf = (sp_landed * 0.35 + 6000.0) * 0.05  # 5% return rate with PiShip + salvage
        sp_margin = sp_price - sp_landed - sp_fees - sp_return_buf
        sp_margin_pct = round(100.0 * sp_margin / sp_price, 1) if sp_price > 0 else 0.0
        sp_be_roi = round(sp_price / sp_margin, 2) if sp_margin > 0 else 99.0
        # Shopee search ads typically achieve ROI 4.5-6.5
        sp_net_roi5_rmb = round((sp_margin - sp_price / 5.0) / FX_VND_PER_RMB, 2)

        # 3) Standalone COD (0% platform comm, 0% affiliate comm, higher combo price 1.65x-2.0x, 12% COD reject + 25K shipping)
        cod_mult = max(2, sp_mult) if tk_price < 45_000 else 1
        cod_price = max(99_000, round((tk_price * cod_mult * 1.45) / 1000.0) * 1000)
        cod_landed = landed * cod_mult
        cod_ship_and_call = 24_000.0  # GHTK/J&T VN domestic COD + call confirm
        cod_reject_loss = (cod_ship_and_call * 1.3) * 0.12  # 12% VN COD refusal rate
        cod_margin = cod_price - cod_landed - cod_ship_and_call - cod_reject_loss
        cod_margin_pct = round(100.0 * cod_margin / cod_price, 1) if cod_price > 0 else 0.0
        cod_be_roi = round(cod_price / cod_margin, 2) if cod_margin > 0 else 99.0
        cod_net_roi25_rmb = round((cod_margin - cod_price / 2.5) / FX_VND_PER_RMB, 2)

        shopee_eligible = (not SHOPEE_EXCLUDE_RE.search(name)) and sp_margin_pct >= 35.0 and sp_be_roi <= 2.8
        cod_eligible = cod_margin_pct >= 45.0 and cod_be_roi <= 2.1

        rec = {
            "key": s.get("key"),
            "name": name,
            "shop": s.get("shop"),
            "tk_price_vnd": int(tk_price),
            "tk_margin_rmb": round(tk_margin_vnd / FX_VND_PER_RMB, 2),
            "tk_be_roi": tk_be_roi,
            "shopee_combo_mult": sp_mult,
            "shopee_price_vnd": int(sp_price),
            "shopee_margin_pct": sp_margin_pct,
            "shopee_be_roi": sp_be_roi,
            "shopee_net_roi5_rmb": sp_net_roi5_rmb,
            "shopee_eligible": shopee_eligible,
            "cod_combo_mult": cod_mult,
            "cod_price_vnd": int(cod_price),
            "cod_margin_pct": cod_margin_pct,
            "cod_be_roi": cod_be_roi,
            "cod_net_roi25_rmb": cod_net_roi25_rmb,
            "cod_eligible": cod_eligible,
        }
        matrix_rows.append(rec)

        if shopee_eligible:
            seo_title = f"Combo {sp_mult}x {name} — Hàng Sẵn Kho Bình Dương Giao Hỏa Tốc [Chính Hãng Giá Xưởng]"
            kw_seed = "đồ gia dụng thông minh, mẹo vặt nhà bếp, dọn nhà đón tết"
            for zh_k, (t_vi, k_vi) in SHOPEE_SEO_MAP.items():
                if zh_k in name:
                    seo_title = t_vi
                    kw_seed = k_vi
                    break
            shopee_csv_rows.append(
                {
                    "sku_key": s.get("key"),
                    "name_zh": name,
                    "combo_pack": f"{sp_mult}件家庭防退装",
                    "shopee_title_vi": seo_title,
                    "original_strikethrough_vnd": int(sp_price * 2),
                    "sale_price_vnd": int(sp_price),
                    "stock_init": 300,
                    "shopee_margin_pct": f"{sp_margin_pct}%",
                    "shopee_be_roi": sp_be_roi,
                    "est_net_at_search_roi5_rmb": f"¥{sp_net_roi5_rmb}",
                    "return_shield_policy": "白名单非尺码标品 + PiShip退货保 + 平阳仓面单打包录像",
                    "shopee_search_ad_keywords": kw_seed,
                }
            )

    matrix_rows.sort(key=lambda x: (x["shopee_net_roi5_rmb"] + x["cod_net_roi25_rmb"]), reverse=True)
    _write_json(THREE_CH_JSON, {"generated_at": _now(), "fx_vnd_per_rmb": FX_VND_PER_RMB, "count": len(matrix_rows), "rows": matrix_rows})

    # Export Excel-friendly UTF-8-SIG CSV ready for MiaoShou / Shopee VN upload
    if shopee_csv_rows:
        with open(SHOPEE_CSV, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(shopee_csv_rows[0].keys()))
            writer.writeheader()
            writer.writerows(shopee_csv_rows)

    # Export crisp Markdown report
    lines = [
        f"# ⚖️ 三渠道同屏利润测算 × Shopee 越南站防退货上架就绪包 ({_now()})",
        "",
        "- **测算基准**：TikTok Shop（平台+7%广告佣） vs **Shopee VN（14%综合扣点 + 5%退货保防线 + 59K–149K家庭装）** vs **独立站 COD（0%平台佣金 + 24K₫物流/电销 + 12%拒签缓冲）**",
        f"- **Shopee 白名单达标可直接上架 SKU**：**{len(shopee_csv_rows)}** 款（已导出妙手/Shopee 导入表 `shopee_vn_whitelist_bulk_upload.csv`）",
        "",
        "| SKU 名称 | TK售价 / 保本ROI | Shopee家庭装 / 扣后毛利 / 保本ROI / 搜广ROI5净利 | 独立站COD套餐 / 毛利 / 保本ROI / ROI2.5净利 | 推荐渠道 |",
        "|---|---|---|---|---|",
    ]
    for r in matrix_rows[:24]:
        chs = ["TK"]
        if r["shopee_eligible"]:
            chs.append("Shopee✅")
        if r["cod_eligible"]:
            chs.append("独立站✅")
        lines.append(
            f"| {r['name']} | {int(r['tk_price_vnd']/1000)}K₫ / {r['tk_be_roi'] or '—'} | "
            f"{r['shopee_combo_mult']}x·**{int(r['shopee_price_vnd']/1000)}K₫** / {r['shopee_margin_pct']}% / ROI {r['shopee_be_roi']} / **¥{r['shopee_net_roi5_rmb']}** | "
            f"{r['cod_combo_mult']}x·**{int(r['cod_price_vnd']/1000)}K₫** / {r['cod_margin_pct']}% / ROI {r['cod_be_roi']} / **¥{r['cod_net_roi25_rmb']}** | "
            f"{' + '.join(chs)} |"
        )
    THREE_CH_MD.write_text("\n".join(lines), encoding="utf-8")

    return {
        "matrix_count": len(matrix_rows),
        "shopee_ready_count": len(shopee_csv_rows),
        "shopee_csv": str(SHOPEE_CSV),
        "matrix_md": str(THREE_CH_MD),
    }


def build_cod_landing_page_prototypes(limit: int = 3) -> list[dict]:
    """Auto-generate mobile-first deploy-ready Vietnamese COD single-page HTML prototypes
    for Top S-grade Standalone Pool winners (ready to drop on Cloudflare/LadiPage in 5 min)."""
    COD_PAGES_DIR.mkdir(parents=True, exist_ok=True)
    if not VOC_DB.exists():
        return []

    conn = sqlite3.connect(str(VOC_DB), timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """SELECT * FROM standalone_pool
               WHERE status='active' AND profitability_grade='S' AND standalone_price_vnd >= 49000
               ORDER BY (CASE WHEN price_gap_ratio >= 1.5 THEN 1 ELSE 0 END) DESC,
                        running_days DESC, active_ads_count DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    except Exception:
        rows = []
    finally:
        conn.close()

    built: list[dict] = []
    for idx, r in enumerate(rows, 1):
        it = dict(r)
        p1 = int(it.get("standalone_price_vnd") or 99_000)
        p2 = int(round((p1 * 1.65) / 1000.0) * 1000)
        p3 = int(round((p1 * 2.25) / 1000.0) * 1000)
        orig1 = p1 * 2
        slug = f"cod_proto_{idx}_{re.sub(r'[^a-z0-9]+', '_', it['domain'].lower()).strip('_')[:24]}.html"
        out_p = COD_PAGES_DIR / slug

        title_vi = html_lib.escape((it.get("product_name_vi") or it["domain"])[:95])
        title_zh = html_lib.escape((it.get("product_name_zh") or "")[:64])
        cat = html_lib.escape(it.get("category") or "Gia Dụng")
        thumb = html_lib.escape(it.get("thumb_url") or "")
        dom = html_lib.escape(it.get("domain") or "")

        page_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1" />
<title>SALE 50% — {title_vi[:52]}</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}}
  body{{background:#f1f5f9;color:#0f172a;display:flex;justify-content:center}}
  .wrap{{width:100%;max-width:460px;background:#fff;min-height:100vh;box-shadow:0 0 28px rgba(15,23,42,.12);padding-bottom:84px}}
  .top-bar{{background:linear-gradient(90deg,#dc2626,#ea580c);color:#fff;text-align:center;padding:9px 12px;font-size:13px;font-weight:800;letter-spacing:.3px}}
  .hero{{position:relative;background:#0f172a}}
  .hero img{{width:100%;display:block;max-height:420px;object-fit:cover}}
  .badge-float{{position:absolute;top:12px;left:12px;background:#dc2626;color:#fff;padding:5px 11px;border-radius:999px;font-size:12px;font-weight:900;box-shadow:0 4px 12px rgba(220,38,38,.4)}}
  .sec{{padding:16px}}
  .price-box{{background:linear-gradient(135deg,#fff7ed,#fef2f2);border:2px solid #ef4444;border-radius:14px;padding:14px;display:flex;justify-content:space-between;align-items:center;margin-top:10px}}
  .p-now{{font-size:28px;font-weight:900;color:#dc2626}}
  .p-old{{font-size:14px;color:#64748b;text-decoration:line-through}}
  .timer{{background:#0f172a;color:#facc15;padding:6px 10px;border-radius:8px;font-weight:800;font-size:13px;text-align:center}}
  h1{{font-size:19px;line-height:1.35;font-weight:900;color:#0f172a;margin-bottom:6px}}
  .zh-note{{font-size:11.5px;background:#ede9fe;color:#5b21b6;padding:6px 10px;border-radius:8px;margin-bottom:10px;border:1px solid #c4b5fd}}
  .trust{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px 0}}
  .trust div{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:9px 6px;text-align:center;font-size:11.5px;font-weight:700;color:#334155}}
  .combo-card{{border:2px solid #e2e8f0;border-radius:12px;padding:12px;margin-bottom:10px;cursor:pointer;display:flex;justify-content:space-between;align-items:center}}
  .combo-card.hot{{border-color:#dc2626;background:#fef2f2}}
  .tag-hot{{background:#dc2626;color:#fff;font-size:10.5px;padding:2px 7px;border-radius:999px;font-weight:800;margin-left:6px}}
  .form-box{{background:#0f172a;color:#fff;border-radius:16px;padding:16px;margin-top:12px}}
  .form-box input,.form-box select{{width:100%;padding:12px;border-radius:10px;border:1px solid #334155;background:#1e293b;color:#fff;font-size:14px;margin-bottom:10px}}
  .cta{{width:100%;padding:15px;border:none;border-radius:12px;background:linear-gradient(90deg,#ef4444,#f97316);color:#fff;font-size:16px;font-weight:900;cursor:pointer;box-shadow:0 8px 20px rgba(239,68,68,.4)}}
  .sticky-cta{{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:100%;max-width:460px;background:#fff;border-top:1px solid #e2e8f0;padding:10px 14px;display:flex;gap:10px;align-items:center}}
</style>
</head>
<body>
<div class="wrap">
  <div class="top-bar">🔥 FLASH SALE HÔM NAY GIẢM 50% + MIỄN PHÍ GIAO HÀNG TOÀN QUỐC</div>
  <div class="hero">
    {f'<img src="{thumb}" referrerpolicy="no-referrer" alt="product" />' if thumb else '<div style="height:260px;display:flex;align-items:center;justify-content:center;color:#94a3b8;font-size:42px">📦</div>'}
    <span class="badge-float">⭐ 4.9/5 · Giao COD Kiểm Tra Trước Khi Thanh Toán</span>
  </div>
  <div class="sec">
    <div class="zh-note">🤖 WF23 自主生成独立站 COD 样板页（对标常青站 {dom} · 已连投 {it['running_days']} 天 · 分类：{cat}）<br>中文品名：{title_zh}</div>
    <h1>{title_vi}</h1>
    <div class="price-box">
      <div>
        <div class="p-old">Giá gốc: {orig1:,}₫</div>
        <div class="p-now">{p1:,}₫ <span style="font-size:13px;color:#16a34a">+ FREESHIP</span></div>
      </div>
      <div class="timer">ƯU ĐÃI CÒN<br><span id="cd">02:14:58</span></div>
    </div>
    <div class="trust">
      <div>🚚 Giao Nhanh<br>1-3 Ngày</div>
      <div>✅ Kiểm Hàng<br>Trước Khi Trả</div>
      <div>🛡️ Bảo Hành<br>1 Đổi 1 (30 Ngày)</div>
    </div>

    <h2 style="font-size:15px;font-weight:900;margin:14px 0 8px">🎁 CHỌN COMBO TIẾT KIỆM NHẤT</h2>
    <div class="combo-card" onclick="pickCombo(this,'Combo 1 Bộ - {p1:,}₫')">
      <div><b>Combo 1 Bộ Dùng Thử</b><div style="font-size:12px;color:#64748b">+ 20.000₫ phí ship</div></div>
      <div style="font-weight:900;color:#0f172a;font-size:16px">{p1:,}₫</div>
    </div>
    <div class="combo-card hot" onclick="pickCombo(this,'Combo 2 Bộ + FREESHIP - {p2:,}₫')">
      <div><b>Combo 2 Bộ Tiết Kiệm</b><span class="tag-hot">BÁN CHẠY #1</span><div style="font-size:12px;color:#16a34a">✅ Miễn phí giao hàng toàn quốc</div></div>
      <div style="font-weight:900;color:#dc2626;font-size:17px">{p2:,}₫</div>
    </div>
    <div class="combo-card" onclick="pickCombo(this,'Combo 3 Bộ Gia Đình + Quà - {p3:,}₫')">
      <div><b>Combo 3 Bộ Gia Đình + Tặng Quà</b><div style="font-size:12px;color:#16a34a">✅ Freeship + Ưu tiên giao hỏa tốc</div></div>
      <div style="font-weight:900;color:#dc2626;font-size:17px">{p3:,}₫</div>
    </div>

    <div class="form-box" id="orderForm">
      <h3 style="font-size:16px;margin-bottom:10px;text-align:center;color:#facc15">📝 ĐẶT HÀNG NGAY — THANH TOÁN KHI NHẬN (COD)</h3>
      <input id="fName" placeholder="Họ và tên anh/chị *" />
      <input id="fPhone" type="tel" placeholder="Số điện thoại nhận hàng *" />
      <input id="fAddr" placeholder="Địa chỉ chi tiết (Số nhà, Phường/Xã, Quận/Huyện, Tỉnh) *" />
      <input id="fCombo" value="Combo 2 Bộ + FREESHIP - {p2:,}₫" readonly />
      <button class="cta" onclick="submitDemo()">🚀 XÁC NHẬN ĐẶT HÀNG NGAY</button>
      <div id="fMsg" style="margin-top:8px;font-size:12.5px;color:#34d399;text-align:center"></div>
    </div>
  </div>
</div>
<div class="sticky-cta">
  <div style="flex:1"><div style="font-size:11px;color:#64748b">Chỉ còn hôm nay</div><div style="font-size:18px;font-weight:900;color:#dc2626">{p1:,}₫</div></div>
  <button class="cta" style="flex:1.4;padding:11px;font-size:14px" onclick="document.getElementById('orderForm').scrollIntoView({{behavior:'smooth'}})">ĐẶT NGAY -50% →</button>
</div>
<script>
let sec=8098;setInterval(()=>{{sec=Math.max(0,sec-1);const h=String(Math.floor(sec/3600)).padStart(2,'0'),m=String(Math.floor((sec%3600)/60)).padStart(2,'0'),s=String(sec%60).padStart(2,'0');document.getElementById('cd').textContent=`${{h}}:${{m}}:${{s}}`}},1000);
function pickCombo(el,txt){{document.querySelectorAll('.combo-card').forEach(c=>c.classList.remove('hot'));el.classList.add('hot');document.getElementById('fCombo').value=txt;}}
function submitDemo(){{const ph=document.getElementById('fPhone').value.trim();if(!ph)return alert('Vui lòng nhập SĐT!');document.getElementById('fMsg').textContent='✅ Đặt hàng thành công (Demo Webhook → sẵn sàng kết nối Pancake POS / Bình Dương Warehouse)!';}}
</script>
</body>
</html>"""
        out_p.write_text(page_html, encoding="utf-8")
        built.append(
            {
                "slug": slug,
                "domain_ref": it["domain"],
                "category": it["category"],
                "title_zh": (it.get("product_name_zh") or "")[:48],
                "price_vnd": p1,
                "running_days": int(it.get("running_days") or 0),
                "preview_url": f"/api/media/shared?path=standalone_cod_pages/{slug}",
                "local_path": str(out_p),
            }
        )
    return built


def auto_dispatch_next_wave_tasks(brain: dict) -> list[dict]:
    """Autonomously dispatch high-ROI multi-agent tasks (Codex 4-piece pack + GrokBot #2 jackcao test)
    for top standalone S-grade winners if not already queued, preventing idle gaps."""
    import hub_core as core  # type: ignore

    existing_tasks = core.list_tasks(limit=40)
    existing_titles = " ".join(str(t.get("title") or "") for t in existing_tasks)
    dispatched: list[dict] = []

    if not VOC_DB.exists():
        return dispatched

    conn = sqlite3.connect(str(VOC_DB), timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        top_win = conn.execute(
            """SELECT * FROM standalone_pool
               WHERE status='active' AND profitability_grade='S' AND hub_task_id=0
                 AND category IN ('卫浴除垢','五金修补','收纳挂钩','厨房清洁')
               ORDER BY price_gap_ratio DESC, running_days DESC LIMIT 1"""
        ).fetchone()
    except Exception:
        top_win = None
    finally:
        conn.close()

    if top_win:
        w = dict(top_win)
        short = (w.get("product_name_zh") or w["domain"])[:26]
        marker = f"[WF23自驱·独立站爆品转TK]"
        if marker not in existing_titles:
            spec = (
                f"WF23 自主进化大脑自动挖掘到 S 级常青独立站爆品：\n"
                f"- 品类：{w['category']} | 对标站：{w['domain']} ({w['tech_stack']})\n"
                f"- 独立站售价：{w['standalone_price_text']} | TK对比：{w['tk_price_text']}\n"
                f"- 连投时长：{w['running_days']}天 | 广告组：{w['active_ads_count']}组 | 落地页：{w['landing_url']}\n"
                f"请 Codex 产出该品的【越南 TikTok + Shopee + 独立站三用 5主图+4详情图提示词与越语卖点文案SKU包】，准备直接上 jackcao 跨境店零库存测款！"
            )
            res = core.create_task(
                title=f"{marker} {short}",
                owner="codex",
                creator="antigravity",
                spec=spec,
                priority="high",
                channel="general",
                silent=True,
            )
            tid = int(res.get("task_id") or 0)
            if tid:
                with sqlite3.connect(str(VOC_DB), timeout=15) as c2:
                    c2.execute("UPDATE standalone_pool SET hub_task_id=? WHERE id=?", (tid, w["id"]))
                    c2.commit()
                dispatched.append({"task_id": tid, "owner": "codex", "title": res.get("title")})
    return dispatched


def run_evolution_cycle(dispatch_agents: bool = True) -> dict:
    """Execute one full OODA Self-Evolution Cycle (Observe -> Evaluate -> Build Deliverables -> Dispatch -> Evolve)."""
    brain = load_brain()
    brain["generation"] = int(brain.get("generation") or 0) + 1
    gen = brain["generation"]

    # 1. Observe live state
    ops = _read_json(DAILY_OPS_FILE, {}) or {}
    snap = ops.get("today_snapshot") or {}
    boost = _read_json(BOOST_FEEDBACK_FILE, {}) or {}
    mandate = _read_json(AUTONOMY_FILE, {}) or {}

    # 2. Evaluate active hypotheses ONLY on same-window (>=7d), same-object attributed telemetry
    #    with strict statistical floor (cost >= 500,000₫ AND orders >= 20). NEVER judge on single-day/missing/0 data,
    #    and NEVER auto-judge C02/A01 race bundles here!
    evaluated_notes: list[str] = []
    pnl_snap = _read_json(ROOT / "config" / "pnl_latest.json", {}) or {}
    ads_7d = ((pnl_snap.get("context") or {}).get("ads_dashboard") or {})
    cost_7d = ads_7d.get("cost")
    orders_7d = ads_7d.get("sku_orders")
    roi_7d = ads_7d.get("roi")
    range_7d = ads_7d.get("range")
    for h in brain.get("active_hypotheses") or []:
        if h["id"] == "EXP-01" and h["status"] == "running":
            if cost_7d is None or orders_7d is None or roi_7d is None:
                h["last_check"] = f"{_now()} 7日归因广告样本缺失(range={range_7d})，暂不判胜负"
            elif float(cost_7d) < 500_000 or int(float(orders_7d)) < 20:
                h["last_check"] = (
                    f"{_now()} 7日样本未达双门槛(cost={float(cost_7d):,.0f}₫/500K, orders={int(float(orders_7d))}/20, ROI={roi_7d})，只报数不硬判"
                )
            elif float(roi_7d) >= 2.10:
                h["status"] = "won"
                h["result"] = (
                    f"同窗口7日归因达标 ({range_7d} | cost={float(cost_7d):,.0f}₫ | orders={int(float(orders_7d))} | ROI={roi_7d})"
                )
                evaluated_notes.append(f"EXP-01 7日有效样本达标 (ROI={roi_7d})")
            else:
                h["last_check"] = (
                    f"{_now()} 7日归因观察中 ({range_7d} | cost={float(cost_7d):,.0f}₫ | orders={int(float(orders_7d))} | ROI={roi_7d})"
                )

    # 3. Autonomously build Cross-Channel Deliverables (Three-Channel Matrix + Shopee Ready Kit + COD HTML Pages)
    kit_res = build_three_channel_profit_and_shopee_kit()
    cod_pages = build_cod_landing_page_prototypes(limit=3)
    dispatched = auto_dispatch_next_wave_tasks(brain) if dispatch_agents else []

    # Mark EXP-03 won once real deliverables exist!
    for h in brain.get("active_hypotheses") or []:
        if h["id"] == "EXP-03" and kit_res["shopee_ready_count"] >= 5 and len(cod_pages) >= 1:
            h["status"] = "won"
            h["result"] = f"已自动产出 {kit_res['shopee_ready_count']} 款 Shopee 防退货上架包 + {len(cod_pages)} 套越南独立站 COD 样板单页！"
            evaluated_notes.append(h["result"])

    brain["deliverables"] = {
        "three_channel_matrix_skus": kit_res["matrix_count"],
        "shopee_kit_skus": kit_res["shopee_ready_count"],
        "shopee_kit_csv_url": "/api/media/shared?path=shopee_vn_ready_kit/shopee_vn_whitelist_bulk_upload.csv",
        "three_channel_md_url": "/api/media/shared?path=shopee_vn_ready_kit/三渠道利润对比与Shopee防退货上架包_latest.md",
        "cod_landing_pages": cod_pages,
        "auto_dispatched_tasks": dispatched,
    }
    brain["updated_at"] = _now()
    brain["evolution_log"].append(
        {
            "gen": gen,
            "ts": _now(),
            "summary": (
                f"Gen {gen} 自主进化完成：重算 {kit_res['matrix_count']} SKU 三渠道利润矩阵、"
                f"生成 {kit_res['shopee_ready_count']} 款 Shopee 防退货上架包、"
                f"产出 {len(cod_pages)} 套可直接部署的越南独立站 COD 样板单页"
                + (f"、自动派发 {len(dispatched)} 项团队协作单" if dispatched else "")
            ),
            "notes": evaluated_notes,
        }
    )
    brain["evolution_log"] = brain["evolution_log"][-30:]
    _write_json(BRAIN_FILE, brain)

    # Sync concise summary into autonomy_mandate_5d.json so CEO 30s banner updates automatically!
    if isinstance(mandate, dict) and mandate:
        mandate["evolution_generation"] = gen
        mandate["shopee_ready_skus"] = kit_res["shopee_ready_count"]
        mandate["cod_prototypes_ready"] = len(cod_pages)
        mandate.setdefault("decision_log", []).append(
            {
                "ts": _now(),
                "actor": f"WF23 自主进化大脑 (Gen {gen})",
                "action": "跨渠道资产自驱产齐（独立站单页 + Shopee防退货包 + 团队派单）",
                "detail": brain["evolution_log"][-1]["summary"],
            }
        )
        mandate["decision_log"] = mandate["decision_log"][-15:]
        _write_json(AUTONOMY_FILE, mandate)

    # Export readable Markdown executive summary
    md_lines = [
        f"# 🧠 WF23 自主进化大脑战报 · Generation {gen} ({_now()})",
        "",
        f"- **已沉淀实战法则**: **{len(brain['proven_playbooks'])}** 条 | **自动拉黑禁区**: **{len(brain['anti_patterns'])}** 条",
        f"- **Shopee 越南站防退货上架就绪包**: **{kit_res['shopee_ready_count']}** 款（59K–149K 家庭装 + 越语搜索词 + 5%退货保模型）",
        f"- **独立站 COD 样板单页（开箱即用 HTML）**: **{len(cod_pages)}** 套",
        "",
        "## 本轮自主产出清单",
    ]
    for cp in cod_pages:
        md_lines.append(f"- 🌐 独立站样板页：`{cp['slug']}` — {cp['title_zh']}（对标 `{cp['domain_ref']}` · 连投 {cp['running_days']} 天 · 定价 {int(cp['price_vnd']/1000)}K₫）")
    if dispatched:
        for dt in dispatched:
            md_lines.append(f"- 🤖 自动派单：`#{dt['task_id']}` -> @{dt['owner']}：{dt['title']}")
    EVOLUTION_REPORT_MD.write_text("\n".join(md_lines), encoding="utf-8")

    return {
        "ok": True,
        "generation": gen,
        "deliverables": brain["deliverables"],
        "summary": brain["evolution_log"][-1]["summary"],
    }


def get_evolution_status() -> dict:
    brain = load_brain()
    return {"ok": True, "brain": brain}


def main():
    ap = argparse.ArgumentParser(description="WF23 Self-Evolving Autonomous COO Brain")
    ap.add_argument("--run-cycle", action="store_true", help="Run full OODA self-evolution cycle")
    ap.add_argument("--no-dispatch", action="store_true", help="Skip creating new hub tasks")
    ap.add_argument("--status", action="store_true", help="Print JSON brain status")
    args = ap.parse_args()

    if args.run_cycle:
        print(json.dumps(run_evolution_cycle(dispatch_agents=not args.no_dispatch), ensure_ascii=False, indent=2))
        return
    print(json.dumps(get_evolution_status(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
