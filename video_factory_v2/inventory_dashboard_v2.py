#!/usr/bin/env python3
"""
Video Factory V2 — Daily 08:00 UTC+7 Inventory & Buffer Dashboard (`ORD_20261226_007` Step 3 ⑧).

Reads ALL safety thresholds directly from `video_factory_v2/pipeline_rules_v1.json` v1.1 (`buffers`,
`library_min_per_sku`, `source_phase.sku_order`), inspects live vault counts across all 6 stages for
all 4 SKUs (`#01B`, `#06`, `#N8`, `#04`), simulates feasible video count under `auto_shot_scheduler_v2.py`,
and outputs both structured JSON and a crisp human-readable Markdown report.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from auto_shot_scheduler_v2 import SKU_SHORT_CODE, compute_sku_gap, load_shot_library, schedule_sku_batch
from bgm_mixer_v2 import load_bgm_registry, validate_bgm_registry
from config import (
    DIR_APPROVED,
    DIR_INBOX,
    DIR_PENDING,
    DIR_SHOTS,
    DIR_VERIFIED,
    load_pipeline_rules,
    load_truth,
)
from shot_usage_ledger_v2 import ShotUsageLedgerV2, now_utc7

UTC_PLUS_7 = timezone(timedelta(hours=7))


def _count_mp4s(path: Path, recursive: bool = False) -> int:
    if not path.exists():
        return 0
    it = path.rglob("*.mp4") if recursive else path.glob("*.mp4")
    return sum(1 for p in it if p.is_file() and not p.name.startswith("_"))


def _count_approved_plans(sku: str) -> int:
    pdir = DIR_PENDING / sku
    if not pdir.exists():
        return 0
    cnt = 0
    for jp in pdir.glob("*plan*.json"):
        try:
            d = json.loads(jp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if d.get("approved_by_boss") or d.get("approved_by_node_hq") or d.get("status") == "APPROVED":
            cnt += len(d.get("videos") or [])
    return cnt


def _count_render_queue(sku: str) -> int:
    """Count approved plans whose MP4 has not yet been rendered."""
    pdir = DIR_PENDING / sku
    if not pdir.exists():
        return 0
    q = 0
    for jp in pdir.glob("*plan*.json"):
        try:
            d = json.loads(jp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if not (d.get("approved_by_boss") or d.get("approved_by_node_hq") or d.get("status") == "APPROVED"):
            continue
        for v in d.get("videos") or []:
            vid = v.get("video_id")
            if vid and not (pdir / f"{vid}.mp4").exists() and not (DIR_APPROVED / sku / f"{vid}.mp4").exists():
                q += 1
    return q


def build_sku_inventory_row(sku: str, rules: dict[str, Any], shop: str = "B_shop") -> dict[str, Any]:
    buf = rules["buffers"]
    mins = rules["library_min_per_sku"]
    truth = load_truth(sku)

    raw_pending = _count_mp4s(DIR_INBOX / sku, recursive=False)
    verified_raw = _count_mp4s(DIR_VERIFIED / sku, recursive=True)
    plans_approved = _count_approved_plans(sku)
    render_queue = _count_render_queue(sku)
    qa_queue = _count_mp4s(DIR_PENDING / sku, recursive=False)
    finished_approved = _count_mp4s(DIR_APPROVED / sku, recursive=False)

    lib_p = DIR_SHOTS / sku / "shot_library_v2.json"
    if lib_p.exists():
        lib = load_shot_library(sku, library_path=lib_p)
        shots = list(lib.get("shots") or [])
        led = ShotUsageLedgerV2(sku, rules=rules)
        gap = compute_sku_gap(sku, shots, led, rules=rules, shop=shop)
        # Dry-run scheduler to compute exact feasible videos right now (0 disk mutations)
        sim = schedule_sku_batch(sku, max_videos=6, shop=shop, library_path=lib_p, ledger=led, rules=rules, truth=truth)
        feasible_now = int(sim["planned_count"])
        sim_fallbacks = len(sim["fallback_events"])
        top_deficits = sim["deficit_shoot_list"][:4]
    else:
        gap = {
            "total_clean_shots": 0,
            "eligible_shots": 0,
            "retired_or_cooling_shots": 0,
            "total_distinct_sources": 0,
            "eligible_distinct_sources": 0,
            "continuous_4s_D_eligible": 0,
            "multi_item_S_eligible": 0,
            "by_role_total": {r: 0 for r in rules["roles"]},
            "by_role_eligible": {r: 0 for r in rules["roles"]},
            "gap_by_role": {r: int(mins.get(r, 0)) for r in rules["roles"]},
            "total_gap": int(mins.get("total", 60)),
            "sources_gap": int(mins.get("distinct_sources", 12)),
            "meets_safety_floor": False,
        }
        feasible_now = 0
        sim_fallbacks = 0
        top_deficits = [{"role": "ALL", "need_more": int(mins.get("total", 60))}]

    alerts: list[str] = []
    if raw_pending < int(buf["raw_pending_min"]):
        alerts.append(f"raw_pending<{buf['raw_pending_min']}(have={raw_pending})")
    if gap["eligible_shots"] < int(mins["total"]):
        alerts.append(f"shots<{mins['total']}(have={gap['eligible_shots']})")
    if gap["eligible_distinct_sources"] < int(mins["distinct_sources"]):
        alerts.append(f"sources<{mins['distinct_sources']}(have={gap['eligible_distinct_sources']})")
    if plans_approved < int(buf["plans_approved_min"]):
        alerts.append(f"plans_approved<{buf['plans_approved_min']}(have={plans_approved})")
    if render_queue > int(buf["render_queue_max"]):
        alerts.append(f"render_queue>{buf['render_queue_max']}(have={render_queue})")
    if qa_queue > int(buf["qa_queue_max"]):
        alerts.append(f"qa_queue>{buf['qa_queue_max']}(have={qa_queue})->PAUSE_RENDER")
    if finished_approved < int(buf["finished_min"]):
        alerts.append(f"finished<{buf['finished_min']}(have={finished_approved})")

    # Recommended immediate action following SOP Section 9 ("每天先看缺口再干活")
    has_role_gap = any(v > 0 for v in gap["gap_by_role"].values())
    if qa_queue > int(buf["qa_queue_max"]):
        next_action = "暂停渲染，优先消化待质检队列；找片照常进行"
    elif gap["eligible_distinct_sources"] < 6:
        next_action = f"来源不足(<6)：主补外部新来源 + 供应商无字幕原片；当前仅可按减量/F4排 {feasible_now} 条"
    elif gap["total_gap"] > 0 or gap["sources_gap"] > 0 or has_role_gap:
        biggest = [(k, v) for k, v in sorted(gap["gap_by_role"].items(), key=lambda kv: -kv[1]) if v > 0]
        top_r = "、".join(f"{k}(缺{v})" for k, v in biggest[:4])
        prefix = "总量/来源达标，仍补单角色缺口：" if (gap["total_gap"] == 0 and gap["sources_gap"] == 0) else "优先按缺口补镜："
        next_action = f"{prefix}{top_r}；可先自动排 {feasible_now} 条"
    else:
        next_action = f"全角色镜头库达标，可排 {feasible_now} 条（{'现货可走终审上线' if truth.get('in_stock') else '在途仅存成片库禁传'}）"

    return {
        "sku": sku,
        "batch_code": truth.get("batch_code", SKU_SHORT_CODE.get(sku, sku)),
        "in_stock": bool(truth.get("in_stock", False)),
        "buffers": {
            "raw_pending": raw_pending,
            "verified_raw": verified_raw,
            "shots_eligible": gap["eligible_shots"],
            "shots_total_clean": gap["total_clean_shots"],
            "sources_eligible": gap["eligible_distinct_sources"],
            "plans_approved": plans_approved,
            "render_queue": render_queue,
            "qa_queue": qa_queue,
            "finished_approved": finished_approved,
        },
        "roles_eligible": gap["by_role_eligible"],
        "roles_gap": gap["gap_by_role"],
        "continuous_4s_D_eligible": gap["continuous_4s_D_eligible"],
        "multi_item_S_eligible": gap["multi_item_S_eligible"],
        "feasible_videos_next_batch": feasible_now,
        "scheduler_fallbacks_needed": sim_fallbacks,
        "top_deficits": top_deficits,
        "alerts": alerts,
        "next_action": next_action,
    }


def generate_inventory_dashboard(
    skus: list[str] | None = None,
    shop: str = "B_shop",
    rules: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    r = rules if rules is not None else load_pipeline_rules()
    sku_list = skus or list((r.get("source_phase") or {}).get("sku_order") or [
        "bathroom_magic_eraser_vn",
        "volume_magic_comb_vn",
        "nano_hair_remover_vn",
        "pu_lotion_applicator_vn",
    ])
    ts_str = now_utc7().strftime("%Y-%m-%d %H:%M:%S UTC+7")
    rows = [build_sku_inventory_row(s, r, shop=shop) for s in sku_list]

    bgm_ok, bgm_errs = False, ["missing_bgm_registry"]
    bgm_tracks_downloaded = 0
    bgm_tracks_total = 0
    try:
        reg = load_bgm_registry()
        bgm_ok, bgm_errs = validate_bgm_registry(reg)
        bgm_tracks_total = len(reg.get("tracks") or [])
        bgm_tracks_downloaded = sum(1 for t in (reg.get("tracks") or []) if t.get("local_file") and Path(t["local_file"]).exists())
    except FileNotFoundError:
        pass

    payload = {
        "schema_version": "v2.1",
        "generated_at": ts_str,
        "schedule_slot": "08:00 UTC+7",
        "shop": shop,
        "buffer_thresholds": r["buffers"],
        "library_min_per_sku": r["library_min_per_sku"],
        "bgm_vault": {
            "registry_valid": bgm_ok,
            "tracks_registered": bgm_tracks_total,
            "tracks_downloaded": bgm_tracks_downloaded,
            "errors": bgm_errs,
        },
        "skus": rows,
    }

    buf = r["buffers"]
    mins = r["library_min_per_sku"]
    lines = [
        f"# Video Factory V2 · 每日 08:00 库存看板 ({ts_str})",
        "",
        f"> 规则来源：`video_factory_v2/pipeline_rules_v1.json` v{r.get('version', '1.1')} | "
        f"安全库存线：待验原片 `≥{buf['raw_pending_min']}` / 可用镜头 `≥{mins['total']}` & 来源 `≥{mins['distinct_sources']}` / "
        f"已审计划 `≥{buf['plans_approved_min']}` / 待渲染 `≤{buf['render_queue_max']}` / 待质检 `≤{buf['qa_queue_max']}` / 成片库 `≥{buf['finished_min']}`",
        f"> 商用配乐库：`{bgm_tracks_total}` 首已登记（实盘下载 `{bgm_tracks_downloaded}` 首，商用校验 `{'PASS' if bgm_ok else 'FAIL'}`）",
        "",
        "## 一、四品六工位缓冲库存总览",
        "",
        "| SKU | 现货 | ①待验原片 (≥30) | ②已验真 | ③④可用镜头 (≥60) | 可用来源 (≥12) | ⑤⑥已审计划 (≥6) | ⑦⑧待渲染 (≤12) | ⑨待质检 (≤12) | ⑩成片库 (≥12) | 下一批可排条数 |",
        "|---|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        b = row["buffers"]
        st = "现货" if row["in_stock"] else "在途禁传"
        lines.append(
            f"| `{row['batch_code']}` {row['sku']} | {st} | {b['raw_pending']} | {b['verified_raw']} | "
            f"**{b['shots_eligible']}** ({b['shots_total_clean']}总) | **{b['sources_eligible']}** | "
            f"{b['plans_approved']} | {b['render_queue']} | {b['qa_queue']} | {b['finished_approved']} | "
            f"**{row['feasible_videos_next_batch']} 条** |"
        )

    lines += [
        "",
        "## 二、四品分角色（H/C/D/R/K/S）可用镜头与缺口",
        "",
        f"> 安全线：`H≥{mins['H']} · C≥{mins['C']} · D≥{mins['D']} · R≥{mins['R']} · K≥{mins['K']} · S≥{mins['S']}`（总计 `≥{mins['total']}`）",
        "",
        "| SKU | H (≥12) | C (≥8) | D (≥16) | R (≥10) | K (≥8) | S (≥6) | D≥4s连续镜 | S多件同框 | 今日优先动作 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        re_ = row["roles_eligible"]
        rg = row["roles_gap"]
        def _cell(rl: str) -> str:
            return f"{re_[rl]} (缺{rg[rl]})" if rg[rl] > 0 else f"**{re_[rl]} ✓**"
        lines.append(
            f"| `{row['batch_code']}` | {_cell('H')} | {_cell('C')} | {_cell('D')} | {_cell('R')} | {_cell('K')} | {_cell('S')} | "
            f"{row['continuous_4s_D_eligible']} | {row['multi_item_S_eligible']} | {row['next_action']} |"
        )

    lines += [
        "",
        "## 三、预警清单",
        "",
    ]
    for row in rows:
        al = "；".join(row["alerts"]) if row["alerts"] else "全部工位健康"
        lines.append(f"- **`{row['batch_code']}` ({row['sku']})**：{al}")

    md = "\n".join(lines) + "\n"
    return payload, md


def main() -> None:
    ap = argparse.ArgumentParser(description="Daily 08:00 Video Factory V2 Inventory Dashboard")
    ap.add_argument("--shop", default="B_shop")
    ap.add_argument("--out-md", default="")
    ap.add_argument("--out-json", default="")
    args = ap.parse_args()

    payload, md = generate_inventory_dashboard(shop=args.shop)
    if args.out_md:
        Path(args.out_md).write_text(md, encoding="utf-8")
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
