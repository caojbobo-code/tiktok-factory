#!/usr/bin/env python3
"""
Creative Performance Feedback & Evolution Engine (素材框架 + 2s/4s/6s完播/CTR/CVR 自动进化器).
- Reads `products/<sku>/output/_output_meta.json` (which records every video's `framework_id` & `clips[0]` hook clip)
- Joins with real TikTok GMV Max / Creative Video metrics (`products/<sku>/creative_metrics.json` or CSV import):
    impressions, hook_2s_rate, hold_4s_rate, hold_6s_rate, full_watch_rate, ctr, cvr, spend_vnd, gmv_vnd, orders, roas
- Automatically diagnoses drop-off stage per video/framework and outputs:
    1) `products/<sku>/framework_weights.json` -> read by `02_mix_and_render.py` so Top 20% frameworks get 3.0x weight,
       bottom 30% get throttled to 0.2x, and new variants keep 1.0x exploration weight.
    2) `products/<sku>/hook_blacklist.json` -> 0-2s hook clips with <35% 2s retention (min 500 impr) are auto-blacklisted
       from future opening slots.
    3) `products/<sku>/creative_evolution_report.md` -> human-readable diagnostics & next-batch creative instructions.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import time


def _pct(val) -> float:
    if val is None or val == "":
        return 0.0
    s = str(val).strip().replace("%", "")
    try:
        x = float(s)
        return x / 100.0 if x > 1.0 else max(0.0, x)
    except Exception:
        return 0.0


def _num(val) -> float:
    if val is None or val == "":
        return 0.0
    s = str(val).strip().replace(",", "").replace("₫", "").replace("VND", "")
    try:
        return float(s)
    except Exception:
        return 0.0


def load_metrics(sku_dir: Path) -> dict[str, dict]:
    p = sku_dir / "creative_metrics.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_metrics(sku_dir: Path, data: dict[str, dict]):
    (sku_dir / "creative_metrics.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def import_csv_metrics(sku_dir: Path, csv_path: Path) -> int:
    metrics = load_metrics(sku_dir)
    added = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            vname = (row.get("video_name") or row.get("Video") or row.get("视频名称") or "").strip()
            if not vname:
                continue
            spend = _num(row.get("spend_vnd") or row.get("Spend") or row.get("消耗"))
            gmv = _num(row.get("gmv_vnd") or row.get("GMV") or row.get("总收入"))
            roas = _num(row.get("roas") or row.get("ROI") or row.get("ROAS")) or (round(gmv / spend, 2) if spend > 0 else 0.0)
            metrics[vname] = {
                "impressions": int(_num(row.get("impressions") or row.get("Impressions") or row.get("曝光量"))),
                "hook_2s_rate": _pct(row.get("hook_2s_rate") or row.get("2s_rate") or row.get("2秒播放率")),
                "hold_4s_rate": _pct(row.get("hold_4s_rate") or row.get("4s_rate") or row.get("4秒播放率")),
                "hold_6s_rate": _pct(row.get("hold_6s_rate") or row.get("6s_rate") or row.get("6秒播放率")),
                "full_watch_rate": _pct(row.get("full_watch_rate") or row.get("完播率")),
                "ctr": _pct(row.get("ctr") or row.get("CTR") or row.get("点击率")),
                "cvr": _pct(row.get("cvr") or row.get("CVR") or row.get("转化率")),
                "spend_vnd": spend,
                "gmv_vnd": gmv,
                "orders": int(_num(row.get("orders") or row.get("Orders") or row.get("订单数"))),
                "roas": roas,
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            added += 1
    save_metrics(sku_dir, metrics)
    return added


def analyze_and_evolve(sku_dir: Path, min_impr: int = 500) -> dict:
    meta_p = sku_dir / "output" / "_output_meta.json"
    ometa = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
    metrics = load_metrics(sku_dir)

    fw_stats: dict[str, list[dict]] = {}
    hook_stats: dict[str, list[float]] = {}
    opener_type_stats: dict[str, list[dict]] = {"ai_hook": [], "real_ugc": []}
    diagnostics: list[dict] = []

    for vname, m in metrics.items():
        info = ometa.get(vname) or {}
        fw_id = info.get("framework_id") or m.get("framework_id") or "unknown"
        clips = info.get("clips") or []
        hook_clip = info.get("hook_clip") or (clips[0] if clips else "")
        opener_type = info.get("opener_type") or ("ai_hook" if Path(str(hook_clip)).name.startswith("ai_hook_") else "real_ugc")
        impr = int(m.get("impressions", 0))
        h2 = float(m.get("hook_2s_rate", 0))
        h4 = float(m.get("hold_4s_rate", 0))
        h6 = float(m.get("hold_6s_rate", 0))
        fw_rate = float(m.get("full_watch_rate", 0))
        ctr = float(m.get("ctr", 0))
        cvr = float(m.get("cvr", 0))
        roas = float(m.get("roas", 0))

        # Diagnose funnel bottleneck
        issues = []
        if impr >= min_impr:
            if h2 > 0 and h2 < 0.35:
                issues.append("前2秒钩子弱(<35%)→拉黑首帧镜头换强痛点开场")
            if h2 >= 0.38 and h4 > 0 and h4 < 0.20:
                issues.append("2秒留住但4秒掉线→中段切片压至1.2-1.6秒快切")
            if h4 >= 0.22 and h6 > 0 and h6 < 0.12:
                issues.append("4-6秒衰减→提前结果证明画面至第3秒")
            if ctr >= 0.02 and cvr > 0 and cvr < 0.015:
                issues.append("高点击低转化→强化尾帧对标价格锚点与组合CTA")
            if roas >= 2.5:
                issues.append("爆款赢家(ROI≥2.5)→复制该框架微变体3倍扩产")

        # Composite score (0..100)
        score = (
            min(roas / 3.5, 1.2) * 35.0
            + min(cvr / 0.04, 1.2) * 25.0
            + min(ctr / 0.035, 1.2) * 20.0
            + min(h2 / 0.50, 1.2) * 12.0
            + min((h6 or h4 or fw_rate) / 0.25, 1.2) * 8.0
        )
        rec = {
            "video": vname,
            "framework_id": fw_id,
            "hook_clip": hook_clip,
            "opener_type": opener_type,
            "impressions": impr,
            "hook_2s": round(h2 * 100, 1),
            "hold_4s": round(h4 * 100, 1),
            "hold_6s": round(h6 * 100, 1),
            "ctr": round(ctr * 100, 2),
            "cvr": round(cvr * 100, 2),
            "roas": round(roas, 2),
            "score": round(score, 1),
            "diagnosis": " | ".join(issues) or ("数据积累中(<500曝光)" if impr < min_impr else "表现平稳"),
        }
        diagnostics.append(rec)
        if impr >= min_impr:
            fw_stats.setdefault(fw_id, []).append(rec)
            opener_type_stats.setdefault(opener_type, []).append(rec)
            if hook_clip and h2 > 0:
                hook_stats.setdefault(hook_clip, []).append(h2)

    # Compute framework weights (Top 20% -> 3.0x, Middle -> 1.0x, Bottom 30% -> 0.2x)
    ranked_fws = []
    for fw_id, items in fw_stats.items():
        avg_sc = sum(x["score"] for x in items) / len(items)
        avg_roas = sum(x["roas"] for x in items) / len(items)
        avg_h2 = sum(x["hook_2s"] for x in items) / len(items)
        ranked_fws.append({"framework_id": fw_id, "samples": len(items), "avg_score": round(avg_sc, 1), "avg_roas": round(avg_roas, 2), "avg_hook_2s": round(avg_h2, 1)})
    ranked_fws.sort(key=lambda x: x["avg_score"], reverse=True)

    weights: dict[str, float] = {}
    n = len(ranked_fws)
    for idx, fw in enumerate(ranked_fws):
        if n >= 3 and idx < max(1, round(n * 0.25)):
            w = 3.0
        elif n >= 3 and idx >= n - max(1, round(n * 0.30)):
            w = 0.2
        elif fw["avg_roas"] >= 2.4:
            w = 3.0
        elif fw["avg_roas"] > 0 and fw["avg_roas"] < 1.5:
            w = 0.2
        else:
            w = 1.0
        weights[fw["framework_id"]] = w

    # Blacklist weak 0-2s hook clips (<35% avg 2s retention)
    blacklist = sorted(
        clip for clip, vals in hook_stats.items() if (sum(vals) / len(vals)) < 0.35
    )

    opener_ab = {}
    for ot, items in opener_type_stats.items():
        if not items:
            continue
        opener_ab[ot] = {
            "samples": len(items),
            "avg_hook_2s": round(sum(x["hook_2s"] for x in items) / len(items), 1),
            "avg_ctr": round(sum(x["ctr"] for x in items) / len(items), 2),
            "avg_roas": round(sum(x["roas"] for x in items) / len(items), 2),
            "avg_score": round(sum(x["score"] for x in items) / len(items), 1),
        }

    fw_out = {
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "weights": weights,
        "ranked_frameworks": ranked_fws,
        "opener_ab": opener_ab,
    }
    (sku_dir / "framework_weights.json").write_text(json.dumps(fw_out, ensure_ascii=False, indent=2), encoding="utf-8")
    (sku_dir / "hook_blacklist.json").write_text(json.dumps({"updated_at": fw_out["updated_at"], "blacklisted_hooks": blacklist}, ensure_ascii=False, indent=2), encoding="utf-8")

    # Markdown report
    lines = [
        f"# 素材数据进化报告 ({sku_dir.name})",
        f"- 更新时间：`{fw_out['updated_at']}` | 已记录视频数：`{len(diagnostics)}` | 达标样本框架数：`{len(ranked_fws)}` | 自动拉黑弱开场镜头：`{len(blacklist)}`",
        "",
        "## 框架权重进化表（`02_mix_and_render.py` 下一批混剪自动读取）",
        "| 框架 ID | 样本数 | 均分 | 均 ROI | 均 2s 留存 | 下轮采样权重 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for fw in ranked_fws:
        lines.append(f"| `{fw['framework_id']}` | {fw['samples']} | {fw['avg_score']} | {fw['avg_roas']} | {fw['avg_hook_2s']}% | **{weights.get(fw['framework_id'], 1.0)}x** |")
    if opener_ab:
        lines += [
            "",
            "## 🎬 AI 原创首镜 vs 实拍 UGC 首镜 A/B 对比",
            "| 首镜来源 | 样本数 | 均 2s 留存 | 均 CTR | 均 ROI | 综合分 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for ot, st in opener_ab.items():
            lbl = "🤖 AI 原创首镜 (WF7 4080)" if ot == "ai_hook" else "🎥 实拍/混剪 UGC 首镜"
            lines.append(f"| {lbl} | {st['samples']} | {st['avg_hook_2s']}% | {st['avg_ctr']}% | {st['avg_roas']} | {st['avg_score']} |")
    if blacklist:
        lines += ["", "## 已自动拉黑的低 2s 留存首帧镜头（<35%）", *[f"- `{c}`" for c in blacklist]]
    (sku_dir / "creative_evolution_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"=== 📈 素材进化完成 ({sku_dir.name}) | 框架权重={len(weights)} | 拉黑弱钩子={len(blacklist)} ===", flush=True)
    return fw_out


def main():
    ap = argparse.ArgumentParser(description="Creative 2s/4s/6s Retention & CTR/CVR Feedback Optimizer")
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--import-csv", default="", help="Optional TikTok Creative Performance CSV export")
    ap.add_argument("--min-impr", type=int, default=500)
    args = ap.parse_args()
    sku_dir = Path(args.sku_dir)
    if args.import_csv:
        cnt = import_csv_metrics(sku_dir, Path(args.import_csv))
        print(f"Imported {cnt} video metric rows from {args.import_csv}", flush=True)
    analyze_and_evolve(sku_dir, min_impr=args.min_impr)


if __name__ == "__main__":
    main()
