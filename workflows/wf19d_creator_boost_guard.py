#!/usr/bin/env python3
"""
WF19D: 0-Token 30-Minute Autonomous Creative Boost Guard (本土店A「探索中加热 -> 探索完成即关转自然/自动池」+ 止损/达标毕业).

Runs every 30 minutes (`:00` and `:30` VN time, 48x/day) inside WF0's local 0-Token scheduler (`--apply --cdp-port 9222`).
Enforces Boss's & 本土店A's 3 ironclad Creative Boost rules — hitting ANY rule IMMEDIATELY shuts off manual boost via WF19B:
  1. EXPLORED AUTO-OFF (本土店A核心法则):
     Manual Creative Boost is ONLY for pushing `探索中` (exploring) creator videos through initial exploration.
     The moment TikTok GMV Max marks the video `已探索` (`item_delivery_status_category == "3"` / `表现出色` / `表现稳定` / `表现欠佳`),
     IMMEDIATELY turn off manual boost via `wf19b_boost_autonomy_executor.py --delete-items` so it runs on natural traffic + ROI-protected auto-pool with ZERO manual boost bleed!
  2. HARD STOP-LOSS:
     Any active boosted video with `spend >= 40,000₫` and `orders == 0` -> IMMEDIATELY KILL manual boost!
  3. WINNER EARLY GRADUATION:
     Any active boosted video with `orders >= 2` and `ROI >= 2.0` -> IMMEDIATELY turn off manual boost and graduate into ROI-protected auto-pool!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
import codex_isolation_guard as codex_guard  # noqa: E402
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


def fetch_exploration_status_map(
    campaign_match: str, product_id: str, item_ids: list[str], cdp_port: int = 9222
) -> dict[str, dict]:
    """Query TikTok GMV Max Product Analytics `post_creative_list` to read the EXACT live exploration status
    (`探索中` vs `已探索` / `表现出色` / `表现稳定` / `表现欠佳`) for each `item_id`."""
    out: dict[str, dict] = {}
    if not item_ids:
        return out
    target_set = {str(x) for x in item_ids}

    with acquire_cdp_lock("WF19D_EXPLORE_STATUS", wait_timeout_s=180, port=cdp_port):
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=10000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 1000})
            try:
                c_reqs: list[tuple[str, str]] = []

                def on_req(req):
                    if "post_creative_list" in req.url and req.method == "POST":
                        c_reqs.append((req.url, req.post_data or "{}"))

                page.on("request", on_req)
                page.goto(
                    "https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN",
                    wait_until="domcontentloaded",
                    timeout=40000,
                )
                page.wait_for_timeout(5000)
                pt1 = page.evaluate(
                    """(cm) => {
                        for (const r of document.querySelectorAll('tr, [role="row"], div')) {
                            const t = r.innerText || '';
                            const low = t.toLowerCase();
                            if (low.includes('[codex]') || low.includes('1739153086755603854') || low.includes('7720186255975204616')) continue;
                            if (t.includes(cm) && t.includes('数据分析') && t.length < 450) {
                                const els = Array.from(r.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '数据分析');
                                if (els.length) {
                                    els[0].scrollIntoView({block: 'center'});
                                    const rc = els[0].getBoundingClientRect();
                                    return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
                                }
                            }
                        }
                        return null;
                    }""",
                    campaign_match,
                )
                if not pt1:
                    return out
                page.mouse.click(pt1["x"], pt1["y"])
                page.wait_for_timeout(4500)
                pt2 = page.evaluate(
                    """(pid) => {
                        for (const tr of document.querySelectorAll('tr, [role="row"]')) {
                            const t = tr.innerText || '';
                            if (t.includes(pid) && t.includes('数据分析')) {
                                const els = Array.from(tr.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '数据分析');
                                if (els.length) {
                                    els[0].scrollIntoView({block: 'center'});
                                    const rc = els[0].getBoundingClientRect();
                                    return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
                                }
                            }
                        }
                        return null;
                    }""",
                    product_id,
                )
                if not pt2:
                    return out
                page.mouse.click(pt2["x"], pt2["y"])
                page.wait_for_timeout(5500)

                if not c_reqs:
                    return out
                url, body_str = c_reqs[0]
                base = json.loads(body_str)
                # Paginated scan (after AI-video pruning, each campaign is only 1-15 pages at page_size=50, takes ~2-4s!)
                # Note: `search_keyword` is ignored by TikTok `post_creative_list`, so scanning pages guarantees finding both
                # high-spend `已探索` items on page 1 AND 0-spend `探索中` items on later pages!
                rows: list[dict] = []
                found_ids: set[str] = set()
                for pg in range(1, 45):
                    q2 = json.loads(json.dumps(base))
                    q2["page"] = pg
                    q2["page_size"] = 50
                    rj2 = page.evaluate(
                        """async ([u, b]) => {
                            const r = await fetch(u, {method:'POST', credentials:'include', headers:{'content-type':'application/json'}, body:JSON.stringify(b)});
                            return await r.json();
                        }""",
                        [url, q2],
                    )
                    tbl = ((rj2 or {}).get("data") or {}).get("table") or []
                    if not tbl:
                        break
                    for r in tbl:
                        rid = str(r.get("item_id") or "")
                        if rid in target_set and rid not in found_ids:
                            found_ids.add(rid)
                            rows.append(r)
                    if len(found_ids) >= len(target_set):
                        break
                    pag = ((rj2 or {}).get("data") or {}).get("pagination") or {}
                    if pg >= int(pag.get("page_count") or 1):
                        break

                for r in rows:
                    iid = str(r.get("item_id") or "")
                    if iid not in target_set:
                        continue
                    cat = str(r.get("item_delivery_status_category") or "")
                    st = str(r.get("item_delivery_status") or "").strip()
                    sec = str(r.get("item_delivery_secondary_status") or "").strip()
                    v2 = str(r.get("item_delivery_status_v2") or "").strip()
                    # Empirically verified against live TikTok Shop VN GMV Max UI DOM (2026-12-14):
                    #   - item_delivery_status == "3" -> 已探索 (表现出色 / 表现稳定 / 表现欠佳) -> AUTO TURN OFF MANUAL BOOST!
                    #   - item_delivery_status in ("1", "2") -> 探索中 (still exploring) -> KEEP MANUAL BOOST RUNNING!
                    is_explored = (st == "3") or (cat == "3")
                    label = "已探索" if is_explored else ("探索中" if st in ("1", "2") else f"status_{st or 'unknown'}")
                    out[iid] = {
                        "explored": is_explored,
                        "label": label,
                        "category": cat,
                        "status": st,
                        "secondary_status": sec,
                        "status_v2": v2,
                        "account": str(r.get("tt_account_name") or ""),
                    }
            finally:
                page.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF19D: 30-Min 本土店A Explored-Auto-Off & Stop-Loss Boost Guard")
    ap.add_argument("--apply", action="store_true", help="Actually execute WF19B stop-loss / explored-graduation removals")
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
        prod_id = str(cfg.get("product_id") or "")
        blk_c, why_c = codex_guard.is_codex_protected(camp_name)
        blk_p, why_p = codex_guard.is_codex_protected(prod_id)
        if blk_c or blk_p:
            print(f"[WF19D ISOLATION SKIP] {cf.name} ({camp_name} | {why_c or why_p})", flush=True)
            continue
        print(f"\n[WF19D 30m GUARD] Checking {cf.name} ({camp_name})...", flush=True)
        live = wf19.fetch_live_boost_metrics(cfg, cdp_port=args.cdp_port)
        sessions = live.get("sessions") or []

        active_sessions = []
        active_iids: list[str] = []
        for s in sessions:
            sinfo = s.get("session_info") or {}
            st_raw = sinfo.get("status")
            # In TikTok post_session_list, `session_info.status == 1` (int!) means ACTIVE (`正在加热`);
            # `session_info.status == 0` (falsy in Python!) means STOPPED / HISTORICAL!
            if st_raw is not None:
                if str(st_raw).strip() != "1":
                    continue
            else:
                status = str(s.get("status") or s.get("session_status") or "").lower()
                if any(k in status for k in ("stop", "end", "delete", "finish", "cancel", "pause", "inactive", "0")):
                    continue
            iid = str(s.get("item_id") or "")
            if not iid:
                continue
            active_iids.append(iid)
            active_sessions.append(s)

        # Fetch live TikTok 探索状态 (`探索中` vs `已探索`) for every active boosted video!
        explore_map: dict[str, dict] = {}
        if active_iids and prod_id:
            try:
                explore_map = fetch_exploration_status_map(camp_hint, prod_id, active_iids, cdp_port=args.cdp_port)
            except Exception as exc:
                print(f"  [WF19D WARN] Exploration status lookup failed: {exc}", flush=True)

        to_kill: list[dict] = []
        to_graduate_explored: list[dict] = []
        to_graduate_winner: list[dict] = []
        watching: list[dict] = []

        for s in active_sessions:
            iid = str(s.get("item_id") or "")
            cost = _num(s.get("mixed_real_cost") or s.get("cost") or s.get("stats_total_cost") or s.get("spend"))
            orders = int(round(_num(s.get("onsite_roi2_shopping_sku") or s.get("orders") or s.get("sku_orders"))))
            gmv = _num(s.get("onsite_roi2_shopping_value") or s.get("gross_revenue") or s.get("gmv"))
            roi = _num(s.get("onsite_roi2_shopping") or s.get("roi"))
            if roi <= 0 and cost > 0 and gmv > 0:
                roi = round(gmv / cost, 2)
            ex = explore_map.get(iid) or {}
            is_explored = bool(ex.get("explored"))
            rec = {
                "item_id": iid,
                "caption": str(s.get("material_name") or "")[:48],
                "cost_vnd": round(cost),
                "orders": orders,
                "gmv_vnd": round(gmv),
                "roi": round(roi, 2),
                "explore_label": ex.get("label") or "unknown",
                "explore_raw": {k: ex.get(k) for k in ("category", "status", "secondary_status", "status_v2")},
            }
            if is_explored:
                to_graduate_explored.append(rec)
            elif cost >= args.kill_spend_vnd and orders == 0:
                to_kill.append(rec)
            elif orders >= args.grad_min_orders and roi >= args.grad_min_roi:
                to_graduate_winner.append(rec)
            else:
                watching.append(rec)

        camp_rep = {
            "config": cf.name,
            "campaign_name": camp_name,
            "active_count": len(active_sessions),
            "to_graduate_explored": to_graduate_explored,
            "to_kill": to_kill,
            "to_graduate_winner": to_graduate_winner,
            "watching": watching,
            "executed_removals": [],
        }

        remove_ids = list(dict.fromkeys([r["item_id"] for r in (to_graduate_explored + to_kill + to_graduate_winner)]))
        if remove_ids and args.apply:
            cmd = [
                sys.executable,
                str(ROOT / "workflows" / "wf19b_boost_autonomy_executor.py"),
                "--campaign-match", camp_hint,
                "--delete-items", ",".join(remove_ids),
                "--apply",
                "--cdp-port", str(args.cdp_port),
            ]
            print(f"  [WF19D ACTION] Turning off manual boost for {len(remove_ids)} items via WF19B: {remove_ids}", flush=True)
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            camp_rep["wf19b_exit"] = res.returncode
            camp_rep["wf19b_tail"] = (res.stdout or "")[-400:]
            if res.returncode == 0:
                camp_rep["executed_removals"] = remove_ids
                lines = []
                for r in to_graduate_explored:
                    lines.append(f"🚀 本土店A探索毕业关加热 `{r['item_id']}` (已探索! 花 {r['cost_vnd']:,}₫ / {r['orders']}单 / ROI {r['roi']:.2f} → 交回自然流+自动池)")
                for r in to_kill:
                    lines.append(f"🔪 40K 0单止损掐断 `{r['item_id']}` (花 {r['cost_vnd']:,}₫ / 0单)")
                for r in to_graduate_winner:
                    lines.append(f"🎓 达标毕业转自动池 `{r['item_id']}` ({r['orders']}单 / ROI {r['roi']:.2f})")
                _post_hub(
                    f"[WF19D 30分钟加热守卫] {camp_hint} 执行 {len(remove_ids)} 项动作",
                    "\n".join(lines),
                )

        if not active_sessions:
            started_ts = float(cfg.get("started_ts") or 0)
            zero_hits = int(cfg.get("zero_active_checks") or 0) + 1
            cfg["zero_active_checks"] = zero_hits
            expired_by_age = started_ts > 0 and (datetime.now(timezone.utc).timestamp() - started_ts) > 26 * 3600
            # RSI fix: never loop-open Chrome tabs forever when started_ts is missing or active==0 twice in a row!
            if expired_by_age or (started_ts == 0) or (zero_hits >= 2):
                cfg["guard_completed"] = True
                cfg["guard_completed_at_vn"] = _now_vn()
                camp_rep["marked_completed"] = True
            cf.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

        summary["campaigns"].append(camp_rep)
        print(
            f"  [SUMMARY] active={len(active_sessions)} | explored_off={len(to_graduate_explored)} | kill_40k={len(to_kill)} | winner_grad={len(to_graduate_winner)} | watching_exploring={len(watching)}",
            flush=True,
        )

    REPORT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[WF19D DONE] Saved -> {REPORT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
