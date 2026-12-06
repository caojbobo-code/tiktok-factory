#!/usr/bin/env python3
"""Product Scout AI Agent (选品官 SCOUT) — Based on Gió Mát (6,300-7,000 orders/day VN Local Shop) 7-Dimension DNA Model.

Evaluates candidate products (from Gió Mát benchmark CSV, Desktop 900-SKU Excel, or custom CSV/JSON)
and outputs a prioritized GO / TEST_CROSSBORDER / NO_GO shipping decision for the Vietnam local warehouse.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
BENCH_CSV = ROOT / "tri_agent_hub/shared_files/grokbot_handoff/benchmark/商品贡献_本轮30天.csv"
OUT_DIR = ROOT / "tri_agent_hub/shared_files/product_scout"

# Risk keywords that hurt VN local fulfillment, customs, or store SPS score
RISK_KEYWORDS = {
    "liquid_cosmetic": ["kem", "serum", "dầu", "nước hoa", "tinh dầu", "sữa rửa", "gel", "son", "bột", "液体", "膏", "油", "粉", "喷雾"],
    "heavy_fragile": ["gốm", "sứ", "thủy tinh", "pha lê", "khoan", "tượng", "陶瓷", "玻璃", "电钻", "摆件", "重"],
    "size_return_risk": ["áo", "quần", "giày", "dép", "váy", "size", "衣服", "鞋", "尺码"],
}

# High-velocity visual-demo / multi-pack categories proven by Gió Mát
WINNER_SIGNALS = [
    ("多件组合/高复购", ["combo", "bộ", "gói", "10", "20", "50", "2 cây", "2 chiếc", "1 đôi", "套装", "组合", "片", "支"], 15),
    ("强前3秒视觉演示", ["cạo", "tỉa", "rửa", "lọc", "gấp", "cắt", "đèn", "thước", "lược", "bấm", "vít", "修眉", "洗碗", "折叠", "指甲", "夜灯", "卷尺", "梳", "过滤"], 20),
    ("家居/个护轻小刚需", ["bếp", "mày", "móng", "mặt", "tóc", "laptop", "vòi", "chén", "nhà", "厨房", "居家", "个护", "支架", "海绵", "收纳"], 15),
]


def score_candidate(name: str, aov_vnd: float = 0.0, orders_30d: int = 0, affiliate_ratio: float = 0.0, already_live: bool = False) -> dict:
    low = name.lower()
    score = 0
    reasons = []
    risks = []

    # 1. Price band (12k - 65k VND sweet spot for impulse VN TikTok Shop)
    if 12000 <= aov_vnd <= 65000:
        score += 20
        reasons.append(f"黄金冲动客单({int(aov_vnd):,}₫)")
    elif 65000 < aov_vnd <= 120000:
        score += 12
        reasons.append(f"中客单({int(aov_vnd):,}₫)")
    elif aov_vnd > 0:
        score += 6
        risks.append(f"客单偏离黄金带({int(aov_vnd):,}₫)")
    else:
        score += 12

    # 2. Visual demo + combo + rigid daily-use signals (max 50)
    for label, kws, pts in WINNER_SIGNALS:
        if any(k in low for k in kws):
            score += pts
            reasons.append(label)

    # 3. Proven market demand & affiliate-friendliness (max 30)
    if orders_30d >= 5000:
        score += 18
        reasons.append(f"标杆月销爆量({orders_30d:,}单)")
    elif orders_30d >= 1500:
        score += 13
        reasons.append(f"标杆已验证({orders_30d:,}单)")
    elif orders_30d >= 300:
        score += 8
        reasons.append(f"中腰部动销({orders_30d:,}单)")

    if affiliate_ratio >= 0.85:
        score += 12
        reasons.append(f"极度适合达人短视频({affiliate_ratio*100:.0f}%联盟)")
    elif affiliate_ratio >= 0.65:
        score += 7

    # 4. Risk deductions
    for rtype, kws in RISK_KEYWORDS.items():
        hit = [k for k in kws if k in low]
        if hit:
            if rtype == "heavy_fragile":
                score -= 22
                risks.append(f"易碎/重货/带电风险({','.join(hit[:2])})")
            elif rtype == "liquid_cosmetic":
                score -= 18
                risks.append(f"液体/敏货清关与售后风险({','.join(hit[:2])})")
            elif rtype == "size_return_risk":
                score -= 15
                risks.append("尺码退货率偏高")

    score = max(0, min(100, score))
    if already_live:
        verdict = "LIVE_SCALE (本店已在售 · 立刻提佣放量)"
    elif score >= 80 and not risks:
        verdict = "GO_SHIP_VN (强推 · 直接备货发越南仓 + 本土店上架)"
    elif score >= 65:
        verdict = "TEST_CROSSBORDER_FIRST (建议先跨境店零备货测5天再发越南)"
    else:
        verdict = "NO_GO (暂缓/淘汰 · 避开易碎重货或低动销)"

    return {
        "score": score,
        "verdict": verdict,
        "reasons": reasons,
        "risks": risks,
    }


def run_benchmark_scout(csv_path: Path = BENCH_CSV) -> list[dict]:
    if not csv_path.exists():
        raise FileNotFoundError(csv_path)
    results = []
    seen_groups = set()
    # Group duplicate benchmark links by core Chinese summary / normalized prefix
    with csv_path.open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            title = (row.get("标题") or "").strip()
            zh = (row.get("中文概括") or "").strip()
            pid = (row.get("商品ID") or "").strip()
            gmv = float(row.get("GMV") or 0)
            orders = int(float(row.get("订单数") or 0))
            aff_gmv = float(row.get("达人归因 GMV") or 0)
            if orders < 300:
                continue
            aov = gmv / max(1, orders)
            aff_ratio = aff_gmv / max(1.0, gmv)

            # Identify core product cluster so duplicate links don't crowd Top 10
            low = (title + " " + zh).lower()
            already_live = False
            if "lông mày" in low or "修眉" in low:
                cluster = "双头修眉刀"
                already_live = True
            elif "rửa chén" in low and "kim loại" in low:
                cluster = "20x20cm银丝洗碗抹布"
                already_live = True
            elif "laptop" in low or "支架" in low:
                cluster = "迷你折叠笔记本支架(1对)"
            elif "móng chân" in low or "指甲钳" in low:
                cluster = "鹰嘴不锈钢指甲钳"
            elif "bông rửa mặt" in low or "bọt biển rửa mặt" in low:
                cluster = "椭圆带手带洗脸海绵(组合)"
            elif "đèn led mini" in low or "夜灯" in low:
                cluster = "USB迷你护眼小夜灯"
            elif "thước cuộn" in low or "thước dây" in low or "卷尺" in low:
                cluster = "5米/16FT自锁卷尺"
            elif "lược" in low and "nút" in low:
                cluster = "一键清理按钮梳子"
            elif "lọc" in low and "vòi" in low:
                cluster = "厨房水龙头过滤棉(10-100片)"
            elif "cốc" in low or "ly gấp" in low:
                cluster = "便携折叠带盖迷你水杯"
            elif "bấm mi" in low:
                cluster = "硅胶广角+局部睫毛夹"
            elif "vịt nướng" in low:
                cluster = "UV变色烤鸭车挂/钥匙扣"
            elif "chai thủy tinh" in low or "lọ thủy tinh" in low:
                cluster = "车载木盖玻璃香薰空瓶"
            elif "tô vít" in low or "tua vít" in low or "tuốc nơ vít" in low:
                cluster = "迷你双头短柄螺丝刀"
            elif "bút thử điện" in low:
                cluster = "绿灯家用测电笔"
            elif "cắt dây thun" in low or "tháo dây thun" in low:
                cluster = "儿童拆皮筋安全钩"
            else:
                cluster = zh if zh and zh != "未逐项翻译" else title[:24]

            if cluster in seen_groups:
                continue
            seen_groups.add(cluster)

            ev = score_candidate(title + " " + cluster, aov, orders, aff_ratio, already_live=already_live)
            results.append({
                "cluster": cluster,
                "benchmark_id": pid,
                "benchmark_title": title,
                "orders_30d": orders,
                "gmv_vnd": int(gmv),
                "aov_vnd": int(aov),
                "aff_ratio_pct": round(aff_ratio * 100, 1),
                "already_live": already_live,
                **ev,
            })

    results.sort(key=lambda x: (x["already_live"], -x["score"], -x["orders_30d"]))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_json = OUT_DIR / "scout_report_20261206.json"
    out_md = OUT_DIR / "scout_report_20261206.md"
    out_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 选品官 (SCOUT) 首批爆款评估报告 — 对标 Gió Mát DNA 模型",
        "",
        "| 排名 | 品类簇 | 标杆30天单量 | 标杆客单 | 联盟占比 | 选品得分 | 决策结论 | 亮点/风险 |",
        "|---:|---|---:|---:|---:|---:|---|---|",
    ]
    for i, r in enumerate(results, 1):
        note = "、".join(r["reasons"][:3]) + (f" ⚠️{'/'.join(r['risks'])}" if r["risks"] else "")
        lines.append(
            f"| {i} | **{r['cluster']}** | {r['orders_30d']:,} | {r['aov_vnd']:,}₫ | {r['aff_ratio_pct']}% | **{r['score']}** | {r['verdict']} | {note} |"
        )
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="TikTok VN Product Scout Engine")
    ap.add_argument("--csv", default=str(BENCH_CSV))
    args = ap.parse_args()
    res = run_benchmark_scout(Path(args.csv))
    print(f"Scored {len(res)} unique product clusters -> {OUT_DIR / 'scout_report_20261206.md'}")
    for i, r in enumerate(res[:12], 1):
        print(f"  {i:02d}. [{r['score']}分] {r['cluster']} | 月{r['orders_30d']:,}单 | 客单{r['aov_vnd']:,}₫ | {r['verdict']}")
