#!/usr/bin/env python3
"""
WF19D: 0-Token Autonomous Real-Creator 50K₫ Boost Stop-Loss & Auto-Graduation Guard.

Runs every 3 hours inside WF0's local 0-Token scheduler (`--apply --cdp-port 9222`).
Enforces Boss's & 本土店A's ironclad ramp-up Creative Boost discipline:
  1. HARD STOP-LOSS: Any active boosted creator video with `spend >= 40,000₫` and `orders == 0`
     -> Immediately KILL manual boost via `wf19b_boost_autonomy_executor.py --delete-items`!
  2. AUTO-GRADUATION: Any active boosted creator video with `orders >= 2` and `ROI >= 2.0`
     -> Immediately GRADUATE (turn off manual boost via `wf19b`) so the video keeps printing
        orders inside the ROI-protected GMV Max automatic pool with ZERO manual boost bleed!
  3. Zero LLM tokens consumed; logs every decision to `config/wf19d_creator_boost_guard_latest.json`
     and posts Hub alerts on kills/graduations.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import wf19_v2_boost_feedback as wf19  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
REPORT_PATH = ROOT / "config" / "wf19d_creator_boost_guard_latest.json"
CFG_GLOB = "wf19_active_creator_boost_*.json"


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _num(v, default=0.0) -> float:
    try:
        if v is None or v == "" or v == "-":
            return default
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return default


def _post_hub(topic: str, content: str) -> None:
    try:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tri_agent_hub" / "hub_cli.py"),
                "post",
                "--from", "antigravity",
                "--to", "all",
                "--topic", topic,
                "--content", content,
            ],
            timeout=15,
            check=False,
        )
    except Exception:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description="WF19D: Creator 50K₫ Boost Stop-Loss & Auto-Graduation Guard")
    ap.add_argument("--apply", action="store_true", help="Actually execute WF19B stop-loss / graduation removals")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--kill-spend-vnd", type=float, default=40000.0)
    ap.add_argument("--grad-min-orders", type=int, default=2)
    ap.add_argument("--grad-min-roi", type=float, default=2.0)
    args = ap.parse_args()

    cfg_files = sorted((ROOT / "config").glob(CFG_GLOB))
    if not cfg_files:
        print("[WF19D] No active creator boost configs found. Nothing to guard.", flush=True)
        return 0

    summary = {"checked_at_vn": _now_vn(), "apply": args.apply, "campaigns": []}

    for cf in cfg_files:
        try:
            cfg = json.loads(cf.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[WF19D WARN] Cannot read {cf.name}: {exc}", flush=True)
            continue
        if cfg.get("guard_completed"):
            continue

        camp_name = str(cfg.get("campaign_name") or "")
        camp_hint = camp_name[:16]
        print(f"\n[WF19D] Checking {cf.name} ({camp_name})...", flush=True)
        live = wf19.fetch_live_boost_metrics(cfg, cdp_port=args.cdp_port)
        sessions = live.get("sessions") or []

        active_sessions = []
        to_kill: list[dict] = []
        to_graduate: list[dict] = []
        watching: list[dict] = []

        for s in sessions:
            status = str(s.get("status") or s.get("session_status") or "").lower()
            # Skip already-stopped/deleted/ended historical sessions
            if any(k in status for k in ("stop", "end", "delete", "finish", "cancel", "pause", "inactive")):
                continue
            iid = str(s.get("item_id") or "")
            if not iid:
                continue
            cost = _num(s.get("cost") or s.get("stats_total_cost") or s.get("spend"))
            orders = int(round(_num(s.get("onsite_roi2_shopping_sku") or s.get("orders") or s.get("sku_orders"))))
            gmv = _num(s.get("onsite_roi2_shopping_value") or s.get("gross_revenue") or s.get("gmv"))
            roi = _num(s.get("onsite_roi2_shopping") or s.get("roi"))
            if roi <= 0 and cost > 0 and gmv > 0:
                roi = round(gmv / cost, 2)
            rec = {
                "item_id": iid,
                "caption": str(s.get("material_name") or "")[:48],
                "cost_vnd": round(cost),
                "orders": orders,
                "gmv_vnd": round(gmv),
                "roi": round(roi, 2),
                "status": status or "active",
            }
            active_sessions.append(rec)
            if cost >= args.kill_spend_vnd and orders == 0:
                to_kill.append(rec)
            elif orders >= args.grad_min_orders and roi >= args.grad_min_roi:
                to_graduate.append(rec)
            else:
                watching.append(rec)

        camp_rep = {
            "config": cf.name,
            "campaign_name": camp_name,
            "active_count": len(active_sessions),
            "to_kill": to_kill,
            "to_graduate": to_graduate,
            "watching": watching,
            "executed_removals": [],
        }

        remove_ids = [r["item_id"] for r in (to_kill + to_graduate)]
        if remove_ids and args.apply:
            cmd = [
                sys.executable,
                str(ROOT / "workflows" / "wf19b_boost_autonomy_executor.py"),
                "--campaign-hint", camp_hint,
                "--delete-items", ",".join(remove_ids),
                "--cdp-port", str(args.cdp_port),
            ]
            print(f"  [WF19D ACTION] Removing {len(remove_ids)} sessions via WF19B: {remove_ids}", flush=True)
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            camp_rep["wf19b_exit"] = res.returncode
            camp_rep["wf19b_tail"] = (res.stdout or "")[-400:]
            if res.returncode == 0:
                camp_rep["executed_removals"] = remove_ids
                lines = []
                for r in to_kill:
                    lines.append(f"🔪 止损掐断 `{r['item_id']}` (花 {r['cost_vnd']:,}₫ / 0单)")
                for r in to_graduate:
                    lines.append(f"🎓 达标毕业转自动池 `{r['item_id']}` ({r['orders']}单 / ROI {r['roi']:.2f} / 省后续手动加热扣费)")
                _post_hub(
                    f"[WF19D 达人加热自动守卫] {camp_hint} 执行 {len(remove_ids)} 项动作",
                    "\n".join(lines),
                )

        if not active_sessions:
            # Check age > 26h before marking guard_completed so brand-new sessions aren't prematurely closed
            started_ts = float(cfg.get("started_ts") or 0)
            if started_ts > 0 and (datetime.now(timezone.utc).timestamp() - started_ts) > 26 * 3600:
                cfg["guard_completed"] = True
                cfg["guard_completed_at_vn"] = _now_vn()
                cf.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
                camp_rep["marked_completed"] = True

        summary["campaigns"].append(camp_rep)
        print(
            f"  [SUMMARY] active={len(active_sessions)} | kill={len(to_kill)} | graduate={len(to_graduate)} | watch={len(watching)}",
            flush=True,
        )

    REPORT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[WF19D DONE] Saved -> {REPORT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
