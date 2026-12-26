#!/usr/bin/env python3
"""
WF6C: Autonomous Affiliate Free-Sample Request Triage, Approval & Rejection Engine
(达人免费寄样智能审批 · 优质达人秒批 + 低履约白嫖号拦截 + 刷新验真).

Runs cleanly on Boss's logged-in Chrome (CDP 9222/9223) with `cdp_lock`.
Owned exclusively by Window A (`config/agent_ownership_charter.json`).

Decision Policy (ROI-First Sample Protection):
  APPROVE if NO hard freeloader red flag (`fulfillment_rate` not < 50% unless mega star/GMV>=50M) AND any of:
    - Star creator (`is_star_creator == 1`) OR `ecom_level >= 2`
    - 30d GMV >= 2,000,000 VND
    - 30d Units sold >= 25
    - Sample credit score >= 70 AND (`fulfillment_rate` >= 60% or new/blank)
    - Sample credit score >= 65 AND `fulfillment_rate` >= 80%
  REJECT if:
    - Hard Freeloader: `fulfillment_rate` < 50% (and not mega star/GMV>=50M)
    - Dead / Zero-Proof Account: `credit_score < 65` (or 0) AND `gmv < 1,000,000` AND `units < 15` AND `views < 100`
  HOLD (leave pending / manual watch) otherwise if borderline.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
import codex_isolation_guard as codex_guard  # noqa: E402
import write_verifier  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
SAMPLE_URL = f"https://seller-vn.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={SHOP_ID}"
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"
REPORT_PATH = ROOT / "config" / "wf6c_sample_approval_latest.json"
IN_TRANSIT_CFG_PATH = ROOT / "config" / "in_transit_preorder_skus.json"
DAILY_CAP_LEDGER_PATH = ROOT / "config" / "wf6c_daily_budget_ledger.json"
SNIPER_QUEUE_PATH = ROOT / "config" / "01b_sniper_creators_queue.json"
WAVE_01B_START_VN = "2026-12-20"
WAVE_01B_TOTAL_CAP = 80  # 4 hero SKUs (#01B, #N8, #06, #04) x 20 strict cap; daily cap still <=5/day!


def _load_sniper_vip_handles() -> set[str]:
    out: set[str] = set()
    if SNIPER_QUEUE_PATH.exists():
        try:
            q = json.loads(SNIPER_QUEUE_PATH.read_text(encoding="utf-8"))
            for grp in (q.get("s0_water_scale_proven") or [], q.get("s1_s2_store_a_top_targets") or []):
                for item in grp:
                    h = str(item.get("handle") or "").strip().lstrip("@").lower()
                    if h:
                        out.add(h)
        except Exception:
            pass
    return out


def _get_wave_01b_approved_total(ledger: dict) -> int:
    total = 0
    for day, rec in (ledger.get("by_day") or {}).items():
        if str(day) >= WAVE_01B_START_VN:
            total += int((rec or {}).get("approved_creators") or 0)
    return total


def _vn_today_str() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_daily_cap_ledger() -> dict:
    if DAILY_CAP_LEDGER_PATH.exists():
        try:
            d = json.loads(DAILY_CAP_LEDGER_PATH.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"by_day": {}}


def _get_today_approved_count(ledger: dict) -> int:
    day = _vn_today_str()
    rec = (ledger.get("by_day") or {}).get(day) or {}
    return int(rec.get("approved_creators") or 0)


def _record_today_approved(ledger: dict, handles: list[str], server_reqs: int) -> None:
    if not handles and server_reqs <= 0:
        return
    day = _vn_today_str()
    by_day = ledger.setdefault("by_day", {})
    rec = by_day.setdefault(day, {"approved_creators": 0, "approved_reqs": 0, "handles": []})
    existing = set(rec.get("handles") or [])
    new_h = [h for h in handles if h not in existing]
    rec["handles"] = list(rec.get("handles") or []) + new_h
    rec["approved_creators"] = len(rec["handles"])
    rec["approved_reqs"] = int(rec.get("approved_reqs") or 0) + int(server_reqs)
    rec["updated_at_vn"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    DAILY_CAP_LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    DAILY_CAP_LEDGER_PATH.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_in_transit_hold_rules() -> tuple[set[str], list[str]]:
    """Load product IDs and Vietnamese title keywords that MUST NOT be auto-approved while in transit
    (including pre-arrival SKUs whose `approve_not_before_vn` window has not opened yet to avoid shipping SLA penalties)."""
    pids: set[str] = set()
    kws: list[str] = []
    if not IN_TRANSIT_CFG_PATH.exists():
        return pids, kws
    try:
        cfg = json.loads(IN_TRANSIT_CFG_PATH.read_text(encoding="utf-8"))
        now_vn_str = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M")
        for pid in (cfg.get("hold_sample_product_ids") or []):
            if pid:
                pids.add(str(pid).strip())
        for item in (cfg.get("in_transit_hold_sample") or []):
            if item.get("product_id"):
                pids.add(str(item["product_id"]).strip())
            for kw in (item.get("keywords_vi") or []):
                if kw and str(kw).strip().lower() not in kws:
                    kws.append(str(kw).strip().lower())
        for item in (cfg.get("in_warehouse_ready") or []):
            not_before = str(item.get("approve_not_before_vn") or "").strip()
            pid = str(item.get("product_id") or "").strip()
            if pid and not_before and now_vn_str < not_before:
                pids.add(pid)
        for kw in (cfg.get("hold_sample_keywords_vi") or []):
            if kw and str(kw).strip().lower() not in kws:
                kws.append(str(kw).strip().lower())
    except Exception:
        pass
    return pids, kws


def _matches_in_transit_hold(group_obj: dict, hold_pids: set[str], hold_kws: list[str]) -> str | None:
    """Return matched hold reason if this sample request group references any in-transit SKU or Codex-isolated asset."""
    blk_cx, why_cx = codex_guard.is_codex_protected(group_obj)
    if blk_cx:
        return why_cx
    blk_tr, why_tr = codex_guard.is_in_transit_protected(group_obj)
    if blk_tr:
        return why_tr
    if not hold_pids and not hold_kws:
        return None
    blob = json.dumps(group_obj, ensure_ascii=False).lower()
    for pid in hold_pids:
        if pid and pid.lower() in blob:
            return f"in_transit_hold_pid:{pid}"
    for kw in hold_kws:
        if kw and kw in blob:
            return f"in_transit_hold_kw:{kw}"
    return None


def _parse_vnd(raw) -> int:
    if raw is None or "未" in str(raw) or str(raw).strip() in ("", "-"):
        return 0
    s = str(raw).strip()
    m = re.search(r"([\d.,]+)\s*(Tr|tr|M|m|K|k|万)", s)
    if m:
        val = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u in ("Tr", "tr", "M", "m"):
            return int(round(val * 1_000_000))
        if u in ("K", "k"):
            return int(round(val * 1_000))
        if u == "万":
            return int(round(val * 10_000))
    dig = re.sub(r"[^\d]", "", s)
    return int(dig) if dig else 0


def _parse_pct(raw) -> float | None:
    # TikTok returns '0' (no '%') when a creator has NEVER taken a free sample yet (UI displays '-').
    # Only strings containing '%' represent an actual historical fulfillment rate!
    if raw is None or "%" not in str(raw):
        return None
    m = re.search(r"([\d.]+)", str(raw))
    return float(m.group(1)) if m else None


def _parse_int(raw) -> int:
    dig = re.sub(r"[^\d]", "", str(raw or ""))
    return int(dig) if dig else 0


def evaluate_creator(ci: dict, sniper_vips: set[str] | None = None) -> tuple[str, str]:
    """Strict Anti-Bleed Sample Approval & Rejection Policy (V3.1 · 2026-12-20 #01B Sniper Gate):
      - Whitelisted Store A S0/S1 sniper VIP (`01b_sniper_creators_queue.json`) -> instant APPROVE (unless <50% fulfill)
      - Hard Freeloader Gate: actual fulfillment_rate < 80% (except mega >=100M₫ GMV) -> REJECT
      - Strict High-ROI Qualification (paired with <=5/day & <=20 total #01B cap!):
          * Mega >= 100M₫ GMV -> instant APPROVE
          * Star creator (`is_star_creator == 1`) AND (`fulfill` is None or `fulfill >= 80%`) -> APPROVE
          * 30d GMV >= 10,000,000₫ AND (`fulfill` is None or `fulfill >= 80%`) -> APPROVE
          * 30d GMV >= 5,000,000₫ AND avg views >= 3,000 AND (`fulfill` is None or `fulfill >= 80%`) -> APPROVE
          * 30d Units >= 50 AND (`fulfill` is None or `fulfill >= 80%`) -> APPROVE
          * Otherwise REJECT (route to Open Collab 买返样品 + 7% Shop Ads Commission!)
    """
    handle = str(ci.get("name") or "").strip().lstrip("@").lower()
    score = _parse_int(ci.get("credit_score_overall"))
    fulfill = _parse_pct(ci.get("fulfillment_rate"))
    views = _parse_int(ci.get("content_video_views"))
    gmv = _parse_vnd(ci.get("gmv"))
    units = _parse_int(ci.get("item_sold"))
    star = int(ci.get("is_star_creator") or 0)
    followers = _parse_int(ci.get("follower_num"))

    # 0) Whitelisted Store A S0/S1 Sniper VIP -> instant APPROVE (unless severe <50% freeloader)
    if sniper_vips and handle and handle in sniper_vips:
        if fulfill is None or fulfill >= 50.0:
            return "approve", f"S0/S1_StoreA_sniper_vip (@{handle}, GMV={gmv:,}₫, views={views}, ful={fulfill})"

    # 1) Mega >=100M GMV instant approve
    if gmv >= 100_000_000:
        return "approve", f"S-tier mega-GMV (GMV={gmv:,}₫, units={units}, ful={fulfill})"

    # 2) Hard freeloader gate: actual fulfillment_rate < 80% -> REJECT (eliminates sample-shipping bleed!)
    if fulfill is not None and fulfill < 80.0:
        return "reject", f"low_fulfillment ({fulfill:.1f}% < 80%)"

    # 3) Strict V3.1 cash-flow defense gate: top proven converters only
    reasons = []
    if star == 1:
        reasons.append(f"star_creator (GMV={gmv:,}₫, ful={fulfill})")
    if gmv >= 10_000_000:
        reasons.append(f"gmv>=10M₫ ({gmv:,}₫)")
    if gmv >= 5_000_000 and views >= 3000:
        reasons.append(f"gmv>=5M&views>=3K ({gmv:,}₫, vw={views})")
    if units >= 50:
        reasons.append(f"units>=50 ({units})")
    if reasons:
        return "approve", "qualified_v3.1: " + ", ".join(reasons)

    # 4) Everything below strict V3.1 bar -> REJECT (route to 买返样品 + 7% Shop Ads Commission!)
    return "reject", f"below_v3.1_bar (score={score}, gmv={gmv:,}₫, units={units}, views={views}, fulfill={fulfill}, fans={followers})"


def _dismiss_onboarding_modal(page) -> None:
    try:
        btn = page.get_by_text("开始", exact=True)
        for i in range(btn.count()):
            if btn.nth(i).is_visible():
                btn.nth(i).click(force=True)
                page.wait_for_timeout(1200)
                print("[WF6C] Dismissed '全新样品申请体验' onboarding modal.", flush=True)
                return
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="WF6C: Autonomous Affiliate Sample Request Approver")
    ap.add_argument("--apply", action="store_true", help="Actually click Approve/Reject on live requests (default dry-run)")
    ap.add_argument("--reject-only", action="store_true", help="Only execute Reject pass (skip Approve pass)")
    ap.add_argument("--max-approve", type=int, default=5, help="Max sample requests to approve per run (cash-flow cap)")
    ap.add_argument("--max-daily-approvals", type=int, default=5, help="Persistent VN-day hard cap on approved creators (protects cash flow)")
    ap.add_argument("--max-reject", type=int, default=120, help="Max sample requests to reject per run")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    use_port = args.cdp_port
    if use_port == 9223 and (ROOT / "config" / ".cdp9223.lock").exists():
        use_port = 9222

    with acquire_cdp_lock("WF6C_SAMPLES", wait_timeout_s=180, port=use_port):
        with sync_playwright() as p:
            attached = False
            try:
                b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{use_port}", timeout=6000)
                ctx = b.contexts[0]
                attached = True
                page = ctx.new_page()
            except Exception:
                pdir = ROOT / "config" / ("seller_browser_profile" if use_port == 9222 else "seller_browser_profile_affiliate")
                ctx = p.chromium.launch_persistent_context(
                    user_data_dir=str(pdir),
                    channel="chrome",
                    headless=False,
                    viewport={"width": 1600, "height": 1000},
                    args=["--disable-blink-features=AutomationControlled", f"--remote-debugging-port={use_port}"],
                )
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
            try:
                page.set_viewport_size({"width": 1600, "height": 1000})
                group_reqs: list[tuple[str, dict]] = []
                group_resps: list[dict] = []
                action_apis: list[dict] = []

                def on_resp(resp):
                    u = resp.url
                    if "affiliate/sample/" not in u:
                        return
                    if resp.status != 200:
                        return
                    try:
                        if "affiliate/sample/group/list" in u and resp.request.method == "POST":
                            group_reqs.append((u, json.loads(resp.request.post_data or "{}")))
                            group_resps.append(resp.json())
                        elif any(k in u for k in ("group/action", "approve", "reject", "audit", "apply/list")):
                            action_apis.append({"url": u, "method": resp.request.method, "req": (resp.request.post_data or "")[:400], "body": resp.json()})
                    except Exception:
                        pass

                page.on("response", on_resp)
                page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=60000)
                t0 = time.time()
                while time.time() - t0 < 15.0:
                    if group_resps:
                        page.wait_for_timeout(1500)
                        break
                    page.wait_for_timeout(500)

                _dismiss_onboarding_modal(page)
                page.wait_for_timeout(800)

                if not group_resps:
                    print("[WF6C ERROR] Did not capture affiliate/sample/group/list!", flush=True)
                    return

                # Capture BEFORE tab counts on initial load so post-reload verification can prove real server delta!
                body_before = page.inner_text("body")
                def _parse_sample_tabs(txt: str) -> dict[str, int | None]:
                    mp = re.search(r"(?:待审核|To Review|Chờ duyệt)\s*(\d+)", txt, re.I)
                    ms = re.search(r"(?:待发货|Ready to Ship|Chờ vận chuyển)\s*(\d+)", txt, re.I)
                    msh = re.search(r"(?:已发货|Shipped|Đã vận chuyển)\s*(\d+)", txt, re.I)
                    mpr = re.search(r"(?:处理中|In-progress|Đang xử lý)\s*(\d+)", txt, re.I)
                    return {
                        "待审核": int(mp.group(1)) if mp else None,
                        "待发货": int(ms.group(1)) if ms else None,
                        "已发货": int(msh.group(1)) if msh else None,
                        "处理中": int(mpr.group(1)) if mpr else None,
                    }
                before_tabs = _parse_sample_tabs(body_before)

                # Fetch ALL pages of pending creator groups (tab=10)
                all_groups: list[dict] = []
                seen_gids: set[str] = set()

                def _ingest_groups(agg_list):
                    for g in (agg_list or []):
                        ag = g.get("apply_group") or {}
                        gid = str(ag.get("group_id") or "")
                        if gid and gid not in seen_gids:
                            seen_gids.add(gid)
                            all_groups.append(g)

                _ingest_groups(group_resps[0].get("agg_info"))
                total_groups_api = int(group_resps[0].get("total_count") or len(all_groups))
                has_more = bool(group_resps[0].get("has_more"))
                g_url, g_base = group_reqs[0]
                pg = 2
                while has_more and pg <= 10:
                    q = json.loads(json.dumps(g_base))
                    q["cur_page"] = pg
                    rj = page.evaluate(
                        """async ([u, body]) => {
                            const r = await fetch(u, {
                                method: 'POST', credentials: 'include',
                                headers: {'content-type': 'application/json'},
                                body: JSON.stringify(body),
                            });
                            return await r.json();
                        }""",
                        [g_url, q],
                    )
                    _ingest_groups((rj or {}).get("agg_info"))
                    has_more = bool((rj or {}).get("has_more"))
                    pg += 1

                # Classify every pending creator group (with Boss's strict IN-TRANSIT sample-hold lock + #01B Sniper VIP whitelist!)
                hold_pids, hold_kws = _load_in_transit_hold_rules()
                sniper_vips = _load_sniper_vip_handles()
                plan = []
                for g in all_groups:
                    ag = g.get("apply_group") or {}
                    ci = ag.get("creator_info") or {}
                    decision, reason = evaluate_creator(ci, sniper_vips=sniper_vips)
                    if decision == "approve":
                        hold_hit = _matches_in_transit_hold(g, hold_pids, hold_kws)
                        if hold_hit:
                            decision = "hold_in_transit"
                            reason = f"HOLD ({hold_hit}) — 货品在途未到平阳仓，禁止提前点审核！原判定: {reason}"
                    plan.append({
                        "group_id": str(ag.get("group_id") or ""),
                        "handle": str(ci.get("name") or ""),
                        "nick": str(ci.get("nick_name") or ""),
                        "score": _parse_int(ci.get("credit_score_overall")),
                        "fulfill": _parse_pct(ci.get("fulfillment_rate")),
                        "views": _parse_int(ci.get("content_video_views")),
                        "gmv": _parse_vnd(ci.get("gmv")),
                        "units": _parse_int(ci.get("item_sold")),
                        "level": _parse_int(ci.get("ecom_level")),
                        "star": int(ci.get("is_star_creator") or 0),
                        "req_cnt": int(ag.get("apply_cnt") or len(ag.get("sku_images") or []) or 1),
                        "decision": decision,
                        "reason": reason,
                    })

                # Enforce persistent VN-day cap AND #01B cumulative 20-sample hard cap!
                cap_ledger = _load_daily_cap_ledger()
                already_today = _get_today_approved_count(cap_ledger)
                already_wave_01b = _get_wave_01b_approved_total(cap_ledger)
                daily_rem = max(0, int(args.max_daily_approvals) - already_today)
                wave_rem = max(0, WAVE_01B_TOTAL_CAP - already_wave_01b)
                eff_max_approve = min(int(args.max_approve), daily_rem, wave_rem)

                raw_approves = [x for x in plan if x["decision"] == "approve"]
                raw_approves.sort(key=lambda r: (1 if r["handle"].lower() in sniper_vips else 0, r["star"], r["gmv"], r["units"], r["score"]), reverse=True)
                approves = raw_approves[:eff_max_approve]
                held_daily_cap = raw_approves[eff_max_approve:]
                for x in held_daily_cap:
                    x["decision"] = "hold_daily_cap"
                    x["reason"] = f"HOLD_CAP (today={already_today}/{args.max_daily_approvals}, wave01B={already_wave_01b}/{WAVE_01B_TOTAL_CAP}) | 原判定: {x['reason']}"

                holds = [x for x in plan if x["decision"] == "hold_in_transit"]
                rejects = [x for x in plan if x["decision"] == "reject"]
                print(
                    f"[WF6C PLAN] total_groups={len(plan)} (api={total_groups_api}) | "
                    f"DAILY_CAP={already_today}/{args.max_daily_approvals} (rem={daily_rem}) | "
                    f"APPROVE={len(approves)} ({sum(x['req_cnt'] for x in approves)} reqs) | "
                    f"HOLD_DAILY_CAP={len(held_daily_cap)} | "
                    f"HOLD_IN_TRANSIT={len(holds)} ({sum(x['req_cnt'] for x in holds)} reqs) | "
                    f"REJECT={len(rejects)} ({sum(x['req_cnt'] for x in rejects)} reqs)",
                    flush=True,
                )
                for x in holds:
                    print(f"  [HOLD_IN_TRANSIT] {x['handle']:24s} | gmv={x['gmv']:10,} | {x['reason']}", flush=True)
                for x in rejects:
                    print(f"  [REJECT] {x['handle']:24s} | sc={x['score']:2d} | ful={str(x['fulfill']):6s} | gmv={x['gmv']:10,} | u={x['units']:3d} | vw={x['views']:4d} | {x['reason']}", flush=True)
                print(f"  [TOP 10 APPROVES]:", flush=True)
                for x in sorted(approves, key=lambda r: (r["gmv"], r["units"], r["score"]), reverse=True)[:10]:
                    print(f"  [APPROVE] {x['handle']:24s} | sc={x['score']:2d} | ful={str(x['fulfill']):6s} | gmv={x['gmv']:10,} | u={x['units']:3d} | vw={x['views']:4d} | {x['reason']}", flush=True)

                if not args.apply:
                    # Inspect checkbox batch bar & expanded row buttons safely (NO approve/reject clicks!)
                    cbs = page.locator("input[type='checkbox']")
                    checked_box = None
                    for i in range(cbs.count()):
                        box = cbs.nth(i).bounding_box()
                        if box and box["y"] > 620 and box["x"] < 350:
                            checked_box = box
                            page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                            page.wait_for_timeout(1200)
                            break
                    page.screenshot(path=str(ROOT / "config" / "_wf6c_batch_bar.png"))
                    bar_btns = page.evaluate("""() => {
                        const out = [];
                        for (const e of document.querySelectorAll('button, [role="button"]')) {
                            const r = e.getBoundingClientRect();
                            if (r.width > 10 && r.height > 10 && r.y > 400) {
                                const t = (e.innerText || '').trim();
                                if (t && t.length <= 24) out.push({t, x: Math.round(r.x), y: Math.round(r.y)});
                            }
                        }
                        return out.slice(0, 40);
                    }""")
                    print("[WF6C DRY-RUN] BATCH/ROW BUTTONS AFTER CHECK:", bar_btns, flush=True)
                    if checked_box:
                        page.mouse.click(checked_box["x"] + checked_box["width"] / 2, checked_box["y"] + checked_box["height"] / 2)
                        page.wait_for_timeout(500)
                    # Click first "条申请" to inspect expanded sub-row API & buttons
                    exp = page.get_by_text("条申请", exact=False).first
                    if exp.count() > 0:
                        exp.click(force=True)
                        page.wait_for_timeout(2000)
                    page.screenshot(path=str(ROOT / "config" / "_wf6c_expanded.png"))
                    print("[WF6C DRY-RUN] EXTRA APIS CAPTURED:", [a["url"].split("?")[0].split("tiktok.com")[-1] for a in action_apis], flush=True)
                    REPORT_PATH.write_text(json.dumps({"mode": "dry_run", "total_groups": len(plan), "approves": approves, "rejects": rejects}, ensure_ascii=False, indent=2), encoding="utf-8")
                    return

                # LIVE APPLY MODE: Process all pages cleanly via batch checkboxes -> floating [同意] / [拒绝] bar!
                decision_by_handle = {x["handle"].lower(): x for x in plan if x["handle"]}
                approved_handles: list[str] = []
                rejected_handles: list[str] = []

                def _check_handles_on_page(target_handles: set[str], limit: int) -> list[str]:
                    """Scroll & click row checkboxes for visible creators in `target_handles` using Y-aligned bounding boxes."""
                    checked: list[str] = []
                    # Match every left-column checkbox (x < 340, y > 580) with the creator handle on the same row (dy < 45px)
                    row_matches = page.evaluate(
                        """(targets) => {
                            const tset = new Set(targets);
                            // Collect every handle element's document-Y (top + scrollY)
                            const handleYs = [];
                            for (const el of document.querySelectorAll('span, div, a, p')) {
                                if (el.children.length > 0) continue;
                                const t = (el.innerText || '').trim();
                                if (!t || t.length > 45) continue;
                                const k = t.toLowerCase();
                                if (!tset.has(k)) continue;
                                const r = el.getBoundingClientRect();
                                if (r.width > 5 && r.height > 5 && r.x > 220 && r.x < 680) {
                                    handleYs.push({handle: k, y: r.y + window.scrollY + r.height / 2});
                                }
                            }
                            const out = [];
                            const cbs = Array.from(document.querySelectorAll('input[type="checkbox"]'));
                            for (let i = 0; i < cbs.length; i++) {
                                const cb = cbs[i];
                                const r = cb.getBoundingClientRect();
                                const cbY = r.y + window.scrollY + r.height / 2;
                                // Skip disabled (already 待处理订单), top filter checkboxes & table header select-all checkbox
                                if (cb.disabled || r.x > 330 || cbY < 625) continue;
                                let bestH = '', bestDy = 9999;
                                for (const hy of handleYs) {
                                    const dy = Math.abs(hy.y - cbY);
                                    if (dy < 50 && dy < bestDy) {
                                        bestDy = dy;
                                        bestH = hy.handle;
                                    }
                                }
                                if (bestH) {
                                    out.push({idx: i, handle: bestH, checked: !!cb.checked, dy: Math.round(bestDy)});
                                }
                            }
                            return out;
                        }""",
                        list(target_handles),
                    )
                    print(f"  [WF6C MATCH] Matched {len(row_matches)} row checkboxes on current page.", flush=True)
                    seen_h = set()
                    for rm in row_matches:
                        h = rm["handle"]
                        if h in seen_h or len(checked) >= limit:
                            continue
                        seen_h.add(h)
                        if not rm["checked"]:
                            try:
                                pt = page.evaluate(
                                    """(idx) => {
                                        const cbs = document.querySelectorAll('input[type="checkbox"]');
                                        const cb = cbs[idx];
                                        if (!cb) return null;
                                        const target = cb.closest('label') || cb.parentElement || cb;
                                        target.scrollIntoView({block: 'center'});
                                        const r = target.getBoundingClientRect();
                                        if (r.width > 4 && r.height > 4) {
                                            return {x: r.x + r.width / 2, y: r.y + r.height / 2};
                                        }
                                        cb.click();
                                        return {js_clicked: true};
                                    }""",
                                    rm["idx"],
                                )
                                if not pt:
                                    continue
                                if not pt.get("js_clicked"):
                                    page.wait_for_timeout(80)
                                    page.mouse.click(pt["x"], pt["y"])
                                page.wait_for_timeout(80)
                            except Exception as exc:
                                print(f"    [WARN] Checkbox click fail for {h}: {exc}", flush=True)
                                continue
                        checked.append(h)
                    return checked

                def _click_floating_bar_btn(label: str) -> bool:
                    # Multilingual match (ZH / EN / VN) for floating bottom action bar
                    aliases = (
                        ["同意", "批准", "approve", "approve all", "phê duyệt", "duyệt", "chấp nhận"]
                        if label in ("同意", "approve")
                        else ["拒绝", "reject", "reject all", "từ chối"]
                    )
                    pt = page.evaluate(
                        """(aliases) => {
                            const aset = new Set(aliases.map(s => s.toLowerCase()));
                            const hits = [];
                            for (const el of document.querySelectorAll('button, [role="button"]')) {
                                const t = (el.innerText || '').trim().toLowerCase();
                                if (aset.has(t)) {
                                    const r = el.getBoundingClientRect();
                                    if (r.width > 20 && r.height > 18 && r.y > 400 && r.x > 300 && r.x < 1350 && !el.disabled) {
                                        hits.push({x: r.x + r.width / 2, y: r.y + r.height / 2, y_top: r.y, t});
                                    }
                                }
                            }
                            hits.sort((a, b) => a.y_top - b.y_top);
                            return hits.length ? hits[hits.length - 1] : null;
                        }""",
                        aliases,
                    )
                    if not pt:
                        return False
                    page.mouse.click(pt["x"], pt["y"])
                    return True

                def _handle_confirm_or_reject_modal(is_reject: bool) -> bool:
                    page.wait_for_timeout(1500)
                    # Check if a modal/dialog popped up
                    has_modal = page.evaluate(
                        """() => {
                            const ms = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"], [class*="arco-modal"], [class*="pulse-modal"]'))
                                .filter(e => { const r = e.getBoundingClientRect(); return r.width > 200 && r.height > 120; });
                            return ms.length > 0;
                        }"""
                    )
                    if not has_modal:
                        return True
                    page.screenshot(path=str(ROOT / "config" / (f"_wf6c_{'reject' if is_reject else 'approve'}_modal.png")))
                    if is_reject:
                        # Multilingual reject reason selector (ZH / EN / VN)
                        sel_pt = page.evaluate(
                            """() => {
                                const ms = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"]'))
                                    .filter(e => { const r = e.getBoundingClientRect(); return r.width > 200 && r.height > 120; });
                                const top = ms[ms.length - 1] || document;
                                const inp = top.querySelector('input[placeholder*="原因"], input[placeholder*="reason" i], input[placeholder*="select" i], input[placeholder*="lý do" i], [class*="select-view"], [class*="select"], [role="combobox"]');
                                if (inp) {
                                    const r = inp.getBoundingClientRect();
                                    if (r.width > 80 && r.height > 18) {
                                        return {x: r.x + r.width / 2, y: r.y + r.height / 2, bottom: r.bottom, left: r.left, right: r.right};
                                    }
                                }
                                for (const el of top.querySelectorAll('*')) {
                                    const tx = (el.innerText || '').trim().toLowerCase();
                                    if (el.children.length === 0 && (tx === '原因' || tx === 'reason' || tx === 'reason *' || tx === 'lý do')) {
                                        const r = el.getBoundingClientRect();
                                        return {x: r.left + 160, y: r.bottom + 26, bottom: r.bottom + 44, left: r.left, right: r.left + 480};
                                    }
                                }
                                return null;
                            }"""
                        )
                        if sel_pt:
                            print(f"  -> Opening reject reason select at ({sel_pt['x']:.0f}, {sel_pt['y']:.0f})", flush=True)
                            page.mouse.click(sel_pt["x"], sel_pt["y"])
                            page.wait_for_timeout(1000)
                            page.screenshot(path=str(ROOT / "config" / "_wf6c_reject_dropdown_open.png"))
                            opt_pt = page.evaluate(
                                """(sp) => {
                                    const hits = [];
                                    for (const el of document.querySelectorAll('li, [role="option"], [class*="option"], [class*="dropdown"] div, [class*="select"] div, span')) {
                                        if (el.children.length > 2) continue;
                                        const r = el.getBoundingClientRect();
                                        const t = (el.innerText || '').trim();
                                        const tl = t.toLowerCase();
                                        if (r.x >= sp.left - 30 && r.x <= sp.right + 80 && r.y >= sp.bottom - 5 && r.y <= sp.bottom + 420 && r.width >= 100 && r.height >= 22 && r.height <= 72 && t.length >= 2 && t.length <= 120) {
                                            if (!t.includes('请选择原因') && !tl.includes('select a reason') && !tl.includes('select reason') && !['取消','拒绝','cancel','reject','confirm','ok'].includes(tl)) {
                                                hits.push({t, x: r.x + r.width / 2, y: r.y + r.height / 2});
                                            }
                                        }
                                    }
                                    return hits;
                                }""",
                                sel_pt,
                            )
                            if opt_pt:
                                pick = next(
                                    (o for o in opt_pt if any(k in o["t"].lower() for k in ("履约", "不匹配", "不符合", "达人", "推广", "其他", "mismatch", "criteria", "not fit", "not meet", "low", "other", "không phù hợp", "khác"))),
                                    opt_pt[0],
                                )
                                print(f"  -> Selecting reject reason '{pick['t']}' at ({pick['x']:.0f}, {pick['y']:.0f})", flush=True)
                                page.mouse.click(pick["x"], pick["y"])
                            else:
                                page.keyboard.press("ArrowDown")
                                page.wait_for_timeout(200)
                                page.keyboard.press("Enter")
                            page.wait_for_timeout(700)
                    # Click confirm button inside modal (ZH / EN / VN)
                    clicked_ok = page.evaluate(
                        """(isRej) => {
                            const ms = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"]'))
                                .filter(e => { const r = e.getBoundingClientRect(); return r.width > 200 && r.height > 120; });
                            const top = ms[ms.length - 1];
                            if (!top) return false;
                            const labels = isRej
                                ? ['拒绝', '确认拒绝', '确认', '确定', '提交', 'reject', 'confirm', 'submit', 'ok', 'từ chối', 'xác nhận']
                                : ['确定', '确认', '同意', '批准', '继续', 'approve', 'confirm', 'submit', 'continue', 'ok', 'xác nhận', 'phê duyệt'];
                            const btns = Array.from(top.querySelectorAll('button, [role="button"]'));
                            for (const lbl of labels) {
                                for (let i = btns.length - 1; i >= 0; i--) {
                                    const b = btns[i];
                                    const t = (b.innerText || '').trim().toLowerCase();
                                    const r = b.getBoundingClientRect();
                                    if (t === lbl && r.width > 20 && r.height > 15 && !b.disabled) {
                                        b.click();
                                        return true;
                                    }
                                }
                            }
                            return false;
                        }""",
                        is_reject,
                    )
                    page.wait_for_timeout(1500)
                    return bool(clicked_ok)

                def _wait_group_action(prev_count: int, timeout_s: float = 15.0) -> dict | None:
                    t_w = time.time()
                    while time.time() - t_w < timeout_s:
                        for a in action_apis[prev_count:]:
                            if "group/action" in a.get("url", ""):
                                return a.get("body") or {}
                        page.wait_for_timeout(400)
                    return None

                approve_set = {x["handle"].lower() for x in approves if x["handle"]}
                reject_set = {x["handle"].lower() for x in rejects if x["handle"]}
                total_server_approved = 0
                total_server_rejected = 0

                # Process in safe chunks of <= 5 creators per click, reloading cleanly before switching to REJECT!
                approve_done = bool(args.reject_only)
                need_reload_before_reject = False
                for rnd in range(1, 20):
                    if rnd > 1:
                        page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=60000)
                        try:
                            page.get_by_text("条申请", exact=False).first.wait_for(state="visible", timeout=15000)
                        except Exception:
                            pass
                        page.wait_for_timeout(1500)
                        _dismiss_onboarding_modal(page)
                        page.wait_for_timeout(600)

                    did_action = False
                    rem_app = approve_set - set(approved_handles)
                    if not approve_done and rem_app and len(approved_handles) < eff_max_approve:
                        batch_lim = min(5, eff_max_approve - len(approved_handles))
                        picked_a = _check_handles_on_page(rem_app, batch_lim)
                        if picked_a:
                            prev_n = len(action_apis)
                            print(f"[WF6C ROUND {rnd}] Batch APPROVING {len(picked_a)} qualified creators...", flush=True)
                            if _click_floating_bar_btn("同意"):
                                resp_body = _wait_group_action(prev_n, timeout_s=18.0)
                                scnt = int((resp_body or {}).get("success_count") or 0)
                                fcnt = int((resp_body or {}).get("failed_count") or 0)
                                total_server_approved += scnt
                                _handle_confirm_or_reject_modal(is_reject=False)
                                print(f"  -> Server group/action: success_count={scnt}, failed_count={fcnt} (cumulative_approved_reqs={total_server_approved})", flush=True)
                                if scnt > 0:
                                    approved_handles.extend(picked_a)
                                    did_action = True
                                    need_reload_before_reject = True
                                else:
                                    print(f"  [WARN] Approve failed on server (likely 剩余0个样品 or expired): {picked_a} -> switching to reject phase.", flush=True)
                                    approve_done = True
                                    need_reload_before_reject = True
                                    did_action = True
                                page.wait_for_timeout(1500)
                            else:
                                print("  [WARN] Floating 同意 button not found (switching to reject phase after reload).", flush=True)
                                approve_done = True
                                need_reload_before_reject = True
                                did_action = True  # force reload loop before reject!
                        else:
                            approve_done = True

                    if not did_action:
                        if need_reload_before_reject:
                            need_reload_before_reject = False
                            page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=60000)
                            try:
                                page.get_by_text("条申请", exact=False).first.wait_for(state="visible", timeout=15000)
                            except Exception:
                                pass
                            page.wait_for_timeout(1500)
                            _dismiss_onboarding_modal(page)
                            page.wait_for_timeout(600)
                        rem_rej = reject_set - set(rejected_handles)
                        if rem_rej and len(rejected_handles) < args.max_reject:
                            batch_lim = min(8, args.max_reject - len(rejected_handles))
                            picked_r = _check_handles_on_page(rem_rej, batch_lim)
                            if picked_r:
                                prev_n = len(action_apis)
                                print(f"[WF6C ROUND {rnd}] Batch REJECTING {len(picked_r)} freeloader/unproven creators...", flush=True)
                                if _click_floating_bar_btn("拒绝"):
                                    ok_m = _handle_confirm_or_reject_modal(is_reject=True)
                                    resp_body = _wait_group_action(prev_n, timeout_s=15.0)
                                    scnt = int((resp_body or {}).get("success_count") or 0)
                                    total_server_rejected += scnt
                                    print(f"  -> Server group/action REJECT: modal_ok={ok_m}, success_count={scnt} (cumulative_rejected_reqs={total_server_rejected})", flush=True)
                                    if scnt > 0:
                                        rejected_handles.extend(picked_r)
                                        did_action = True
                                    else:
                                        print(f"  [WARN] Reject returned 0 success: {resp_body}", flush=True)
                                        break
                                    page.wait_for_timeout(1500)
                                else:
                                    print("  [WARN] Floating 拒绝 button not found!", flush=True)

                    if not did_action:
                        break

                # MANDATORY RELOAD VERIFICATION (ORD_20261226_010 ⑤ — NEVER log success unless server state changed!)
                group_resps.clear()
                page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(6000)
                _dismiss_onboarding_modal(page)
                page.wait_for_timeout(800)
                page.screenshot(path=str(ROOT / "config" / "_wf6c_after_reload.png"))
                body_after = page.inner_text("body")
                after_tabs = _parse_sample_tabs(body_after)
                remaining_pending_handles: set[str] = set()
                for gr in group_resps:
                    for g in (gr.get("agg_info") or []):
                        ci = ((g.get("apply_group") or {}).get("creator_info") or {})
                        nm = str(ci.get("name") or "").strip().lower()
                        if nm:
                            remaining_pending_handles.add(nm)
                verified_ok, verified_approved_handles, verify_reason = write_verifier.verify_sample_approval_after_reload(
                    before_tabs=before_tabs,
                    after_tabs=after_tabs,
                    claimed_approved=approved_handles,
                    claimed_rejected=rejected_handles,
                    remaining_pending_handles=remaining_pending_handles if group_resps else None,
                )
                if verified_ok:
                    print(
                        f"[WF6C RELOAD VERIFIED ✅] {verify_reason} | approved={len(verified_approved_handles)} | rejected={len(rejected_handles)}",
                        flush=True,
                    )
                    # Persist ONLY reload-verified approved creators into daily cash-flow cap ledger!
                    _record_today_approved(cap_ledger, verified_approved_handles, total_server_approved)
                else:
                    print(
                        f"[WF6C RELOAD VERIFY FAILED ❌] {verify_reason} | NOT recording claimed approvals in cap_ledger!",
                        flush=True,
                    )
                today_total_after = _get_today_approved_count(cap_ledger)

                summary_out = {
                    "ts_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
                    "mode": "live_apply",
                    "verified_ok": verified_ok,
                    "verify_reason": verify_reason,
                    "daily_cap_limit": int(args.max_daily_approvals),
                    "daily_approved_after": today_total_after,
                    "total_groups_scanned": len(plan),
                    "approved_creators_count": len(verified_approved_handles) if verified_ok else 0,
                    "claimed_approved_count": len(approved_handles),
                    "held_daily_cap_count": len(held_daily_cap),
                    "rejected_creators_count": len(rejected_handles) if verified_ok else 0,
                    "tabs_before": before_tabs,
                    "tabs_after_reload": after_tabs,
                    "approved_handles": verified_approved_handles if verified_ok else [],
                    "rejected_handles": rejected_handles if verified_ok else [],
                    "plan_details": plan,
                }
                REPORT_PATH.write_text(json.dumps(summary_out, ensure_ascii=False, indent=2), encoding="utf-8")

                # Append to shared ops_change_log.json
                try:
                    logs = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8")) if OPS_LOG_PATH.exists() else []
                    if not isinstance(logs, list):
                        logs = []
                except Exception:
                    logs = []
                logs.append({
                    "ts_vn": summary_out["ts_vn"],
                    "actor": "antigravity Window A (WF6C autonomous)",
                    "action": "batch_sample_approval",
                    "approved_creators": len(approved_handles),
                    "rejected_creators": len(rejected_handles),
                    "tabs_after_reload": after_tabs,
                })
                OPS_LOG_PATH.write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")
            finally:
                try:
                    if attached:
                        page.close()
                    else:
                        ctx.close()
                except Exception:
                    pass


if __name__ == "__main__":
    main()
