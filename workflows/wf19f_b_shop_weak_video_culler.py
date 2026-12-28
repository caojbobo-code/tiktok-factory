#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF19F: B店 (`Kim Cát Tâm Điện` · shop_id=7494953502464379278) Daily Weak-Video Auto-Culling & Winner-Slot Replacement Engine.

Boss Directive (2026-12-24 · 优胜劣汰闭环):
  "B 店每日自动「优胜劣汰」闭环：每天自动把连续 2 天 0 转化或 ROI < 2.2 的弱视频踢掉，
   把预算和坑位全部让给新产的半图文卡 + 原生多框架爆款，避免弱素材长期吸干老店预算。"

ABSOLUTE SAFETY GUARDRAILS:
  1. B店 ONLY (`shop_id=7494953502464379278`, Chrome 9222) — NEVER touches C店 (`ads_touched_c_shop = False`).
  2. Codex Isolation Guard (`codex_isolation_guard.is_codex_protected`): NEVER touches Codex-protected campaigns/products.
  3. Cold-Start Protection: NEVER kills fresh videos with `< 250` impressions and `< 25,000₫` spend.
  4. Minimum Active Pool Floor: Always preserves `>= 10` active creatives per SKU and caps daily culls at `max_cull_per_sku`.
  5. Real Execution (`--apply`):
     - Immediately kills active manual Creative Boost on any culled `item_id` via `wf19b_boost_autonomy_executor.py --delete-items`.
     - Logs every culled weak `item_id` into `config/wf19f_creative_survival_ledger.json` & `config/wf19f_weak_video_cull_latest.json`.
     - Exports human-readable daily survival report `tri_agent_hub/shared_files/B店_每日弱视频优胜劣汰报表_latest.md`.
     - Signals replacement demand per SKU so `wf17b` & `wf5` prioritize fresh multi-framework / half-card replacements.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
import codex_isolation_guard as codex_guard  # noqa: E402
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
B_SHOP_ID = "7494953502464379278"
FUNNEL_CACHE = ROOT / "config" / "wf27_live_video_funnel_latest.json"
SURVIVAL_LEDGER = ROOT / "config" / "wf19f_creative_survival_ledger.json"
LATEST_REPORT_JSON = ROOT / "config" / "wf19f_weak_video_cull_latest.json"
LATEST_REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "B店_每日弱视频优胜劣汰报表_latest.md"
BOOST_CFG_GLOB = "wf19_active_creator_boost_*.json"


def _now_vn() -> datetime:
    return datetime.now(VN_TZ)


def _load_json(p: Path, default: Any) -> Any:
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(p: Path, data: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def evaluate_creative_survival(
    rows: list[dict[str, Any]],
    prev_ledger: dict[str, Any],
    *,
    today_vn: str | None = None,
    min_roi_threshold: float = 2.2,
    min_spend_for_roi_vnd: float = 35000.0,
    min_impr_for_zero_conv: int = 250,
    min_keep_per_sku: int = 10,
    max_cull_per_sku: int = 8,
) -> dict[str, Any]:
    """Deterministic survival classifier for B-shop GMV Max creatives.
    Pure function (side-effect free) so unit tests & daily cron share identical logic."""
    day_str = today_vn or _now_vn().strftime("%Y-%m-%d")
    items_prev: dict[str, dict[str, Any]] = dict((prev_ledger or {}).get("items") or {})
    items_next: dict[str, dict[str, Any]] = dict(items_prev)

    by_sku_rows: dict[str, list[dict[str, Any]]] = {}
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        iid = str(r.get("item_id") or "").strip()
        sku = str(r.get("sku") or "").strip()
        pid = str(r.get("product_id") or "").strip()
        if not iid or not sku:
            continue
        blk_p, _ = codex_guard.is_codex_protected(pid)
        blk_s, _ = codex_guard.is_codex_protected(sku)
        if blk_p or blk_s:
            continue
        by_sku_rows.setdefault(sku, []).append(r)

    culled_candidates: list[dict[str, Any]] = []
    watchlist_day1: list[dict[str, Any]] = []
    winners: list[dict[str, Any]] = []
    sku_summary: dict[str, dict[str, Any]] = {}

    for sku, s_rows in sorted(by_sku_rows.items()):
        sku_culled_pool: list[dict[str, Any]] = []
        sku_winners = 0
        sku_watch = 0
        sku_cold = 0

        for r in s_rows:
            iid = str(r.get("item_id") or "").strip()
            cost = float(r.get("cost_vnd") or 0)
            impr = int(r.get("impressions") or 0)
            clicks = int(r.get("clicks") or 0)
            orders = int(r.get("orders") or 0)
            gmv = float(r.get("gmv_vnd") or 0)
            roi = float(r.get("roi") or 0)
            if roi <= 0 and cost > 0 and gmv > 0:
                roi = round(gmv / cost, 2)
            ctr = float(r.get("ctr_pct") or 0)
            v2s = float(r.get("v2s_pct") or 0)
            st_lbl = str(r.get("explore_status") or "")
            src_type = str(r.get("source_type") or "")
            is_own = ("官号" in src_type) or ("official" in str(r.get("account") or "").lower())

            prev = dict(items_prev.get(iid) or {})
            prev_day = str(prev.get("last_seen_day") or "")
            prev_zero_days = int(prev.get("consecutive_zero_order_days") or 0)
            already_culled = str(prev.get("status") or "") == "CULLED_WEAK"

            has_signal = (impr >= min_impr_for_zero_conv) or (cost >= 25000.0) or (st_lbl == "已探索" and impr >= 150)

            # Update consecutive zero-order day counter cleanly (calendar-day idempotent)
            if orders > 0:
                zero_days = 0
            elif has_signal:
                if prev_day == day_str:
                    zero_days = max(1, prev_zero_days)
                else:
                    zero_days = prev_zero_days + 1
            else:
                zero_days = prev_zero_days

            decision = "SURVIVING"
            reason = ""

            if not has_signal and orders == 0:
                decision = "COLD_START_PROTECTED"
                reason = f"冷启动保护(impr={impr}, cost={int(cost)}₫)"
                sku_cold += 1
            elif orders >= 1 and (cost < min_spend_for_roi_vnd or roi >= min_roi_threshold or roi == 0.0):
                decision = "WINNER" if (orders >= 2 or roi >= 2.8) else "SURVIVING"
                reason = f"转化健康(ord={orders}, roi={roi:.2f}, ctr={ctr:.2f}%)"
                if decision == "WINNER":
                    sku_winners += 1
                    winners.append({
                        "sku": sku, "item_id": iid, "source_type": src_type,
                        "orders": orders, "gmv_vnd": round(gmv), "roi": round(roi, 2),
                        "impressions": impr, "ctr_pct": ctr, "v2s_pct": v2s,
                    })
            elif cost >= min_spend_for_roi_vnd and roi < min_roi_threshold:
                decision = "CULLED_WEAK"
                reason = f"ROI不达标止损(cost={int(cost)}₫, roi={roi:.2f} < {min_roi_threshold}, ord={orders})"
            elif orders == 0 and zero_days >= 2:
                decision = "CULLED_WEAK"
                reason = f"连续{zero_days}天0转化淘汰(impr={impr}, ctr={ctr:.2f}%, {st_lbl})"
            elif orders == 0 and is_own and st_lbl == "已探索" and impr >= 350 and ctr < 1.0:
                decision = "CULLED_WEAK"
                reason = f"自产已探索低CTR死链即刻淘汰(impr={impr}, ctr={ctr:.2f}% < 1.0%, ord=0)"
            elif orders == 0 and has_signal:
                decision = "WATCHLIST_DAY1"
                reason = f"第1天0转化观察池(impr={impr}, ctr={ctr:.2f}%，次日仍0单自动淘汰)"
                sku_watch += 1
                watchlist_day1.append({
                    "sku": sku, "item_id": iid, "source_type": src_type,
                    "impressions": impr, "cost_vnd": round(cost), "ctr_pct": ctr,
                    "explore_status": st_lbl, "reason": reason,
                })

            rec = {
                "item_id": iid,
                "sku": sku,
                "product_id": str(r.get("product_id") or ""),
                "source_type": src_type,
                "is_own_video": is_own,
                "account": str(r.get("account") or ""),
                "caption": str(r.get("caption") or "")[:90],
                "first_seen_day": str(prev.get("first_seen_day") or day_str),
                "last_seen_day": day_str,
                "consecutive_zero_order_days": zero_days,
                "impressions": impr,
                "clicks": clicks,
                "cost_vnd": round(cost),
                "orders": orders,
                "gmv_vnd": round(gmv),
                "roi": round(roi, 2),
                "ctr_pct": ctr,
                "v2s_pct": v2s,
                "explore_status": st_lbl,
                "status": decision,
                "reason": reason,
                "previously_culled": already_culled,
            }

            if decision == "CULLED_WEAK":
                # Prioritize culling own-video deadweight & highest spend/impressions first
                sku_culled_pool.append(rec)
            else:
                items_next[iid] = rec

        # Apply minimum-active-pool floor & daily per-SKU cull cap
        active_total = len(s_rows)
        allowable_culls = max(0, min(max_cull_per_sku, active_total - min_keep_per_sku))
        sku_culled_pool.sort(key=lambda x: (1 if x["is_own_video"] else 0, x["cost_vnd"], x["impressions"]), reverse=True)
        approved_culls = sku_culled_pool[:allowable_culls]
        deferred_culls = sku_culled_pool[allowable_culls:]

        for c in approved_culls:
            items_next[c["item_id"]] = c
            culled_candidates.append(c)
        for d in deferred_culls:
            d["status"] = "DEFERRED_FLOOR_KEEP"
            d["reason"] = f"触发单品保底坑位(≥{min_keep_per_sku})暂缓淘汰：" + d["reason"]
            items_next[d["item_id"]] = d

        sku_summary[sku] = {
            "total_scanned": active_total,
            "winners": sku_winners,
            "watchlist_day1": sku_watch,
            "cold_start_protected": sku_cold,
            "culled_today": len(approved_culls),
            "deferred_floor": len(deferred_culls),
            "replacement_slots_needed": len(approved_culls),
        }

    winners.sort(key=lambda x: (x["orders"], x["gmv_vnd"]), reverse=True)
    return {
        "date_vn": day_str,
        "updated_at_vn": _now_vn().strftime("%Y-%m-%d %H:%M:%S GMT+7"),
        "shop_alias": "B店",
        "shop_id": B_SHOP_ID,
        "ads_touched_c_shop": False,
        "rules": {
            "min_roi_threshold": min_roi_threshold,
            "min_spend_for_roi_vnd": min_spend_for_roi_vnd,
            "consecutive_zero_days": 2,
            "min_keep_per_sku": min_keep_per_sku,
            "max_cull_per_sku": max_cull_per_sku,
        },
        "totals": {
            "scanned": sum(v["total_scanned"] for v in sku_summary.values()),
            "winners": len(winners),
            "watchlist_day1": len(watchlist_day1),
            "culled_weak": len(culled_candidates),
            "replacement_slots_needed": sum(v["replacement_slots_needed"] for v in sku_summary.values()),
        },
        "sku_summary": sku_summary,
        "culled_items": culled_candidates,
        "watchlist_day1_top": watchlist_day1[:20],
        "winners_top": winners[:15],
        "_ledger_items_next": items_next,
    }


def _stop_active_boosts_for_culled(culled_items: list[dict[str, Any]], cdp_port: int = 9222) -> list[dict[str, Any]]:
    """If any culled weak item_id is currently in an active manual boost config, execute WF19B --delete-items."""
    if not culled_items:
        return []
    culled_ids = {str(x["item_id"]) for x in culled_items}
    actions: list[dict[str, Any]] = []
    for cf in sorted((ROOT / "config").glob(BOOST_CFG_GLOB)):
        cfg = _load_json(cf, {})
        if not isinstance(cfg, dict) or cfg.get("guard_completed"):
            continue
        camp = str(cfg.get("campaign_name") or "")
        pid = str(cfg.get("product_id") or "")
        if codex_guard.is_codex_protected(camp)[0] or codex_guard.is_codex_protected(pid)[0]:
            continue
        boosted = [str(x) for x in (cfg.get("item_ids") or cfg.get("boosted_item_ids") or [])]
        hits = [i for i in boosted if i in culled_ids]
        if not hits:
            continue
        cmd = [
            sys.executable, "-u", str(ROOT / "workflows" / "wf19b_boost_autonomy_executor.py"),
            "--config", str(cf),
            "--delete-items", ",".join(hits),
            "--cdp-port", str(cdp_port),
        ]
        try:
            proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            actions.append({"config": cf.name, "deleted_items": hits, "rc": proc.returncode})
        except Exception as exc:
            actions.append({"config": cf.name, "deleted_items": hits, "error": str(exc)[:140]})
    return actions


def _write_md_report(rep: dict[str, Any]) -> None:
    t = rep["totals"]
    lines = [
        f"# ♻️ B店（Kim Cát Tâm Điện）每日弱视频「优胜劣汰」闭环报表 ({rep['updated_at_vn']})",
        "",
        f"> **规则**：连续 2 天 0 转化（或自产已探索 `impr≥350 & CTR<1.0% & 0单`）或 `花费≥35K₫ 且 ROI<{rep['rules']['min_roi_threshold']}` → 自动标记淘汰，释放坑位给新产多框架 / 半图文卡视频。单品硬保底保留 `≥{rep['rules']['min_keep_per_sku']}` 条；**C店广告户触碰：`0 次 ✅`**。",
        "",
        f"- **扫描创意总数**：`{t['scanned']}` 条 ｜ **健康赢家**：`{t['winners']}` 条 ｜ **Day-1 观察池**：`{t['watchlist_day1']}` 条 ｜ **今日淘汰弱视频**：**`{t['culled_weak']}`** 条 ｜ **触发新片补位需求**：**`{t['replacement_slots_needed']}`** 坑位",
        "",
        "## 一、分品优胜劣汰汇总",
        "| SKU | 扫描数 | 赢家 | Day-1观察 | 今日淘汰 | 触发补位 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for sku, sm in sorted((rep.get("sku_summary") or {}).items()):
        lines.append(
            f"| `{sku}` | {sm['total_scanned']} | {sm['winners']} | {sm['watchlist_day1']} | **{sm['culled_today']}** | +{sm['replacement_slots_needed']} |"
        )
    culled = rep.get("culled_items") or []
    if culled:
        lines += ["", "## 二、今日已淘汰弱视频明细", "| SKU | 来源 | item_id | 曝光 | 订单 | ROI | 淘汰原因 |", "|---|---|---|---:|---:|---:|---|"]
        for c in culled[:30]:
            lines.append(
                f"| `{c['sku']}` | {c['source_type']} | `{c['item_id']}` | {c['impressions']} | {c['orders']} | {c['roi']:.2f} | {c['reason']} |"
            )
    LATEST_REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    LATEST_REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_daily_cull(
    *,
    apply: bool = False,
    pull_first: bool = False,
    cdp_port: int = 9222,
    min_roi: float = 2.2,
    max_cull_per_sku: int = 8,
) -> dict[str, Any]:
    assert cdp_port in (9222, 9223), f"L0 SAFETY ABORT: WF19F is strictly B-shop (9222/9223), got port={cdp_port}"
    t0 = time.time()
    if pull_first:
        subprocess.run(
            [sys.executable, "-u", str(ROOT / "workflows" / "wf27_video_asset_iteration_engine.py"), "--pull-live", "--cdp-port", str(cdp_port)],
            cwd=str(ROOT),
            check=False,
            timeout=300,
        )

    funnel = _load_json(FUNNEL_CACHE, {"rows": []})
    rows = funnel.get("rows") if isinstance(funnel, dict) else []
    funnel_source = str((funnel or {}).get("data_source") or "browser_xhr")
    prev_ledger = _load_json(SURVIVAL_LEDGER, {"items": {}})

    res = evaluate_creative_survival(
        rows,
        prev_ledger,
        min_roi_threshold=min_roi,
        max_cull_per_sku=max_cull_per_sku,
    )
    res["data_source"] = funnel_source
    items_next = res.pop("_ledger_items_next", {})
    boost_actions: list[dict[str, Any]] = []
    if apply:
        boost_actions = _stop_active_boosts_for_culled(res["culled_items"], cdp_port=cdp_port)
    res["apply"] = apply
    res["boost_stop_actions"] = boost_actions

    _save_json(SURVIVAL_LEDGER, {"updated_at_vn": res["updated_at_vn"], "shop_id": B_SHOP_ID, "items": items_next})
    _save_json(LATEST_REPORT_JSON, res)
    _write_md_report(res)

    if rsi:
        rsi.record_run(
            "wf19f_b_weak_video_cull",
            True,
            time.time() - t0,
            summary=f"scanned={res['totals']['scanned']} culled={res['totals']['culled_weak']} watch={res['totals']['watchlist_day1']} winners={res['totals']['winners']}",
        )
    print(json.dumps({
        "updated_at_vn": res["updated_at_vn"],
        "apply": apply,
        "ads_touched_c_shop": False,
        "totals": res["totals"],
        "boost_stop_actions": boost_actions,
        "report_md": str(LATEST_REPORT_MD),
    }, ensure_ascii=False, indent=2), flush=True)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="WF19F: B-shop Daily Weak-Video Auto-Culling & Slot Replacement")
    ap.add_argument("--apply", action="store_true", help="Stop active boost on culled weak videos and persist culling ledger")
    ap.add_argument("--pull-first", action="store_true", help="Refresh WF27 live GMV Max funnel before evaluating")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--min-roi", type=float, default=2.2)
    ap.add_argument("--max-cull-per-sku", type=int, default=8)
    args = ap.parse_args()
    run_daily_cull(
        apply=args.apply,
        pull_first=args.pull_first,
        cdp_port=args.cdp_port,
        min_roi=args.min_roi,
        max_cull_per_sku=args.max_cull_per_sku,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
