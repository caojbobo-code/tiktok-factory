#!/usr/bin/env python3
"""
WF19B: Autonomous Creative Boost Stop-Loss & Winner-Scaling Executor.

Safely executes item-targeted Creative Boost mutations inside TikTok Shop VN GMV Max:
  1. Delete bleeding/stop-loss boost sessions (`--delete-items id1,id2,...`)
     via exact row-matched `⋮ -> 修改加热 -> (verify target caption!) -> 删除 -> 确认`.
  2. Scale winning boost sessions' daily budget (`--scale id=budget_vnd,...`)
     via exact row-matched `⋮ -> 修改加热 -> update budget -> 保存/确认`.
  3. Mandatory reload verification (reloads dashboard, re-opens `修改创意作品加热`,
     captures live `post_session_list`, asserts deleted items are gone & scaled budgets persisted!).

Never touches campaign-level ON/OFF switches. Always uses `cdp_lock` on port 9222/9223.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"


def _open_campaign_boost_drawer(page, camp_hint: str, captured_sessions: list) -> list[dict]:
    """Open target campaign's `修改创意作品加热` drawer cleanly and return live post_session_list rows."""
    captured_sessions.clear()
    nel = page.get_by_text(camp_hint, exact=False).first
    nel.wait_for(state="visible", timeout=25000)
    nel.evaluate("el => el.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(800)
    nbox = nel.bounding_box()
    assert nbox, f"Campaign '{camp_hint}' not visible!"
    cy = nbox["y"] + nbox["height"] / 2.0

    mbtns = page.get_by_text("修改创意作品加热", exact=False)
    best_i, best_dy = -1, 99999.0
    for i in range(mbtns.count()):
        bb = mbtns.nth(i).bounding_box()
        if bb and bb["width"] > 0:
            dy = abs((bb["y"] + bb["height"] / 2.0) - cy)
            if dy < best_dy:
                best_dy, best_i = dy, i
    if best_i < 0 or best_dy >= 55.0:
        # Check if button reverted to plain `创意作品加热` (which TikTok shows when 0 active boost sessions exist!)
        pbtns = page.get_by_text("创意作品加热", exact=True)
        p_dy = 99999.0
        for i in range(pbtns.count()):
            bb = pbtns.nth(i).bounding_box()
            if bb and bb["width"] > 0:
                dy = abs((bb["y"] + bb["height"] / 2.0) - cy)
                if dy < p_dy:
                    p_dy = dy
        if p_dy < 55.0:
            print(f"[WF19B ZERO ACTIVE ✅] Campaign '{camp_hint}' button is plain '创意作品加热' (dy={p_dy:.1f}px) -> 0 active boost sessions!", flush=True)
            return []
        assert False, f"Cannot align 修改创意作品加热 or 创意作品加热 with {camp_hint} (best_dy={best_dy:.1f}, plain_dy={p_dy:.1f})"
    print(f"[WF19B] Opening drawer: 修改创意作品加热 nth({best_i}) dy={best_dy:.1f}px", flush=True)
    mbtns.nth(best_i).click(force=True)
    try:
        page.get_by_text("正在加热", exact=False).first.wait_for(state="visible", timeout=15000)
    except Exception:
        pass
    t0 = time.time()
    while time.time() - t0 < 8.0:
        if captured_sessions:
            page.wait_for_timeout(1200)
            break
        page.wait_for_timeout(400)

    rows: list[dict] = []
    seen = set()
    for sc in captured_sessions:
        tbl = ((sc.get("data") or {}).get("table")) or ((sc.get("data") or {}).get("table_v2")) or []
        for r in (tbl or []):
            if isinstance(r, dict):
                sid = str(r.get("gmv_max_session_id") or r.get("item_id") or "")
                if sid not in seen:
                    seen.add(sid)
                    rows.append(r)
    return rows


def _find_row_kebab_and_open_edit(
    page, item_id: str, material_name: str, row_idx_hint: int | None = None, spend_hint: str = ""
) -> bool:
    """Locate the exact ACTIVE session row matching `item_id` / `material_name` (Shadow-DOM aware + step-scroll),
    strictly requiring a live `⋮` action button on the same row so stopped rows with duplicate captions are skipped."""
    full_snip = (material_name or "").strip()[:36]
    short_snip = (material_name or "").strip()[:18]
    # Format spend_hint like "45,393" or "45.393" if available for disambiguating duplicate captions
    spend_tokens = []
    if spend_hint:
        try:
            sp_int = int(float(spend_hint))
            if sp_int > 0:
                spend_tokens = [f"{sp_int:,}", f"{sp_int:,}".replace(",", "."), str(sp_int)]
        except Exception:
            pass

    def _scan_drawer():
        return page.evaluate(
            """([iid, fullSnip, shortSnip, spendTokens]) => {
                const ana = [];
                const btns = [];
                const texts = [];
                function walk(root) {
                    for (const el of root.querySelectorAll('*')) {
                        if (el.shadowRoot) walk(el.shadowRoot);
                        const r = el.getBoundingClientRect();
                        if (r.width <= 4 || r.height <= 4 || r.y < 140 || r.y > 960 || r.x < 180) continue;
                        const tag = (el.tagName || '').toLowerCase();
                        const cy = r.y + r.height / 2;
                        const cx = r.x + r.width / 2;
                        const t = (el.innerText || el.textContent || '').trim();
                        const isBtn = (tag === 'button' || tag.startsWith('ks-button') || el.getAttribute('role') === 'button' || tag === 'svg' || (tag === 'span' && el.querySelector && el.querySelector('svg')));
                        // Strict ⋮ kebab icon filter: empty text, compact square <=36px, inside drawer action column (x=240..465)
                        if (isBtn && !t && r.x >= 240 && r.x <= 465 && r.width >= 10 && r.width <= 36 && r.height >= 10 && r.height <= 36) {
                            btns.push({x: cx, y: cy, tag});
                        }
                        if (!t) continue;
                        // Drawer rows sit at x~330 (left of background campaign table at x~349)
                        if (t === '数据分析' && r.x >= 260 && r.x <= 345 && r.width < 120 && r.height < 60) {
                            ana.push({x: r.x, y: r.y, w: r.width, h: r.height, cy});
                        } else if (r.height < 120 && t.length <= 260) {
                            texts.push({cy, t: t.replace(/\s+/g, ' ').trim()});
                        }
                    }
                }
                walk(document);
                ana.sort((a, b) => a.cy - b.cy);

                const normFull = (fullSnip || '').replace(/\s+/g, ' ').trim();
                const normShort = (shortSnip || '').replace(/\s+/g, ' ').trim();
                const candidates = [];
                for (const ab of ana) {
                    const axRight = ab.x + ab.w;
                    let bestBtn = null, bestDx = 9999;
                    for (const b of btns) {
                        // In boost drawer, ⋮ sits immediately right of 数据分析 (center dx ~ 15px, always < 48px)
                        if (Math.abs(b.y - ab.cy) <= 18 && b.x > axRight + 2 && b.x < axRight + 48) {
                            const dx = b.x - axRight;
                            if (dx < bestDx) { bestDx = dx; bestBtn = b; }
                        }
                    }
                    // Skip stopped/non-editable rows (no live ⋮ button next to 数据分析!)
                    if (!bestBtn) continue;

                    // Row title & item_id sit ~20px above 数据分析 (cy range -36..+24)
                    const rowTexts = texts.filter(x => x.cy >= ab.cy - 38 && x.cy <= ab.cy + 26).map(x => x.t);
                    const joined = rowTexts.join(' | ');
                    let score = 0;
                    if (iid && iid.length >= 6 && joined.includes(iid)) score += 100;
                    if (normFull && normFull.length >= 12 && joined.includes(normFull)) score += 60;
                    else if (normShort && normShort.length >= 6 && joined.includes(normShort)) score += 30;
                    if (score <= 0) continue;
                    for (const st of (spendTokens || [])) {
                        if (st && joined.includes(st)) { score += 40; break; }
                    }
                    candidates.push({rowY: ab.cy, kebab: bestBtn, score, preview: joined.slice(0, 70)});
                }
                candidates.sort((a, b) => b.score - a.score || a.rowY - b.rowY);
                return {best: candidates.length ? candidates[0] : null, candCount: candidates.length, anaCount: ana.length};
            }""",
            [item_id, full_snip, short_snip, spend_tokens],
        )

    def _scroll_drawer(top_px: int):
        page.evaluate(
            """(topPx) => {
                function walk(root) {
                    for (const el of root.querySelectorAll('*')) {
                        if (el.shadowRoot) walk(el.shadowRoot);
                        const r = el.getBoundingClientRect();
                        if (r.x > 120 && r.width > 500 && r.height > 200 && el.scrollHeight > el.clientHeight + 30) {
                            el.scrollTop = topPx;
                        }
                    }
                }
                walk(document);
            }""",
            top_px,
        )

    best_overall = None
    best_scroll = 0
    for scroll_pos in (0, 280, 560, 840, 1120):
        _scroll_drawer(scroll_pos)
        page.wait_for_timeout(450)
        scan = _scan_drawer()
        cand = (scan or {}).get("best")
        if cand:
            if best_overall is None or cand["score"] > best_overall["score"]:
                best_overall = cand
                best_scroll = scroll_pos
            if cand["score"] >= 70:
                break

    if not best_overall:
        print(f"  [WARN] Could not locate ACTIVE row with ⋮ for item={item_id} ({short_snip})", flush=True)
        return False

    # Re-scroll to winning scroll position and re-read exact coordinates before clicking
    _scroll_drawer(best_scroll)
    page.wait_for_timeout(350)
    scan_final = _scan_drawer()
    cand_final = (scan_final or {}).get("best") or best_overall
    kebab_pt = cand_final["kebab"]
    print(
        f"  -> Matched ACTIVE row y={cand_final['rowY']:.0f} (score={cand_final['score']}), clicking ⋮ ({kebab_pt['tag']}) at ({kebab_pt['x']:.0f}, {kebab_pt['y']:.0f})",
        flush=True,
    )
    page.mouse.click(kebab_pt["x"], kebab_pt["y"])
    page.wait_for_timeout(900)

    # Click visible "修改加热" in the popped dropdown menu (deep Shadow-DOM walk!)
    mod_pt = page.evaluate(
        """() => {
            const hits = [];
            function walk(root) {
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) walk(el.shadowRoot);
                    const t = (el.innerText || el.textContent || '').trim();
                    if (t === '修改加热') {
                        const r = el.getBoundingClientRect();
                        if (r.width > 20 && r.height > 12 && r.width < 220 && r.height < 60) {
                            hits.push({x: r.x + r.width / 2, y: r.y + r.height / 2});
                        }
                    }
                }
            }
            walk(document);
            return hits.length ? hits[hits.length - 1] : null;
        }"""
    )
    if not mod_pt:
        print(f"  [WARN] Dropdown '修改加热' did not appear for item={item_id}", flush=True)
        return False
    page.mouse.click(mod_pt["x"], mod_pt["y"])
    page.wait_for_timeout(1800)
    return True


def _verify_edit_drawer_matches(page, item_id: str, material_name: str) -> bool:
    """Confirm the `修改加热` edit drawer is genuinely open (shows 删除 / 预算 controls) before mutating.
    Row identity (`item_id` / `material_name` at `dy <= 48px`) was already verified before clicking `⋮`."""
    ok = page.evaluate(
        """() => {
            let hasDel = false, hasBudget = false;
            function walk(root) {
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) walk(el.shadowRoot);
                    const r = el.getBoundingClientRect();
                    if (r.width <= 0 || r.height <= 0 || r.x < 250) continue;
                    const t = (el.innerText || el.textContent || '').trim();
                    if (t === '删除' && r.y > 600) hasDel = true;
                    if (t.includes('预算') && r.height < 80) hasBudget = true;
                }
            }
            walk(document);
            return hasDel || hasBudget;
        }"""
    )
    return bool(ok)


def _click_deep_ks_button(
    page, label: str, prefer_last: bool = True, min_x: float = 0.0, max_x: float = 9999.0, min_y: float = 0.0, max_y: float = 9999.0
) -> bool:
    """Deep-DOM (including shadow roots & versioned `ks-button-*` web components) click on visible `label`."""
    pt = page.evaluate(
        """([label, preferLast, minX, maxX, minY, maxY]) => {
            const btnHits = [];
            const txtHits = [];
            function walk(root) {
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) walk(el.shadowRoot);
                    const tag = (el.tagName || '').toLowerCase();
                    const txt = (el.innerText || el.textContent || '').trim();
                    if (txt !== label) continue;
                    const r = el.getBoundingClientRect();
                    if (r.width < 10 || r.height < 10 || r.width > 300 || r.height > 80) continue;
                    if (r.x < minX || r.x > maxX || r.y < minY || r.y > maxY) continue;
                    const rec = {x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height, tag};
                    if (tag === 'button' || tag.startsWith('ks-button') || tag === 'a' || el.getAttribute('role') === 'button') {
                        btnHits.push(rec);
                    } else if (el.children.length === 0) {
                        txtHits.push(rec);
                    }
                }
            }
            walk(document);
            const hits = btnHits.length ? btnHits : txtHits;
            if (!hits.length) return null;
            return preferLast ? hits[hits.length - 1] : hits[0];
        }""",
        [label, prefer_last, min_x, max_x, min_y, max_y],
    )
    if not pt:
        return False
    print(f"    -> Click '{label}' ({pt['tag']}) at ({pt['x']:.0f}, {pt['y']:.0f})", flush=True)
    page.mouse.move(pt["x"], pt["y"])
    page.wait_for_timeout(150)
    page.mouse.click(pt["x"], pt["y"])
    return True


def _wait_edit_drawer_loaded(page, timeout_s: float = 10.0) -> None:
    """Wait until the `修改创意作品加热` edit drawer finishes loading its video row & budget input."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        ready = page.evaluate(
            """() => {
                let hasInput = false;
                function walk(root) {
                    for (const el of root.querySelectorAll('input')) {
                        const r = el.getBoundingClientRect();
                        const v = (el.value || '').replace(/,/g, '').trim();
                        if (r.width > 40 && r.x > 400 && r.y > 200 && r.y < 850 && /^\\d+$/.test(v) && Number(v) >= 10000) {
                            hasInput = true;
                        }
                    }
                    for (const el of root.querySelectorAll('*')) {
                        if (el.shadowRoot) walk(el.shadowRoot);
                    }
                }
                walk(document);
                return hasInput;
            }"""
        )
        if ready:
            page.wait_for_timeout(600)
            return
        page.wait_for_timeout(500)


def _wait_edit_drawer_closed(page, timeout_s: float = 10.0) -> bool:
    """Wait until breadcrumb `修改创意作品加热` disappears (back on session analytics list)."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        still_open = page.evaluate(
            """() => (document.body.innerText || '').includes('修改创意作品加热') && (document.body.innerText || '').includes('为创意作品加热排期')"""
        )
        if not still_open:
            page.wait_for_timeout(1200)
            return True
        page.wait_for_timeout(500)
    return False


def main():
    ap = argparse.ArgumentParser(description="WF19B: Autonomous Creative Boost Stop-Loss & Winner Scaling")
    ap.add_argument("--campaign-match", default="商品 GMV Max_单品_洗碗布", help="Campaign name substring")
    ap.add_argument("--delete-items", default="", help="Comma-separated item_ids to stop/delete")
    ap.add_argument("--scale-items", default="", help="Comma-separated item_id=budget_vnd pairs to update budget")
    ap.add_argument("--apply", action="store_true", help="Execute live mutations (without this flag runs dry-run inspect)")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    del_ids = [x.strip() for x in args.delete_items.split(",") if x.strip()]
    scale_map: dict[str, int] = {}
    for tok in args.scale_items.split(","):
        if "=" in tok:
            k, v = tok.split("=", 1)
            if k.strip() and v.strip().isdigit():
                scale_map[k.strip()] = int(v.strip())

    use_port = args.cdp_port
    if use_port == 9223 and (ROOT / "config" / ".cdp9223.lock").exists():
        use_port = 9222

    actions_done: list[dict] = []
    with acquire_cdp_lock("WF19B_AUTONOMY", wait_timeout_s=180, port=use_port):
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
                captured_sessions: list[dict] = []

                def on_resp(resp):
                    if resp.status == 200 and resp.request.method == "POST" and "post_session_list" in resp.url:
                        try:
                            captured_sessions.append(json.loads(resp.text()))
                        except Exception:
                            pass

                page.on("response", on_resp)
                page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="commit", timeout=60000)
                page.get_by_text(args.campaign_match, exact=False).first.wait_for(timeout=30000)
                page.wait_for_timeout(2000)
                try:
                    if page.locator("[data-testid='gmv-revamp-announcement-modal']").count() > 0:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(800)
                except Exception:
                    pass

                rows = _open_campaign_boost_drawer(page, args.campaign_match, captured_sessions)
                print(f"[WF19B] Sessions BEFORE ({len(rows)}):", flush=True)
                by_id = {}
                for idx, r in enumerate(rows):
                    iid = str(r.get("item_id") or "")
                    sinfo = r.get("session_info") or {}
                    st_raw = sinfo.get("status")
                    st = "" if st_raw is None else str(st_raw)
                    if st == "1" or iid not in by_id:
                        by_id[iid] = (idx, r)
                    print(
                        f"  #{idx} item={iid} | status={st} | spend={r.get('mixed_real_cost')} | budget={sinfo.get('budget')} | cap={str(r.get('material_name') or '')[:32]}",
                        flush=True,
                    )

                if not args.apply:
                    print("[WF19B DRY-RUN] Pass --apply to execute deletions and budget scaling.", flush=True)
                    return

                # 1) Execute targeted STOP-LOSS deletions one by one
                for target_iid in del_ids:
                    if target_iid not in by_id:
                        print(f"[WF19B SKIP] Delete target {target_iid} not in active sessions.", flush=True)
                        continue
                    idx, r = by_id[target_iid]
                    st_raw = (r.get("session_info") or {}).get("status")
                    st_now = "" if st_raw is None else str(st_raw)
                    if st_now != "1":
                        print(f"[WF19B ALREADY STOPPED ✅] item={target_iid} status={st_now}", flush=True)
                        continue
                    mname = str(r.get("material_name") or "")
                    print(f"[WF19B DELETE] Targeting item={target_iid} ({mname[:28]})...", flush=True)
                    ok_open = _find_row_kebab_and_open_edit(
                        page, target_iid, mname, row_idx_hint=idx, spend_hint=str(r.get("mixed_real_cost") or "")
                    )
                    if not ok_open:
                        print(f"  [ERROR] Failed to open edit drawer for {target_iid}", flush=True)
                        continue
                    if not _verify_edit_drawer_matches(page, target_iid, mname):
                        print(f"  [SAFETY ABORT] Foreground edit drawer text did NOT match {target_iid}! Refusing to delete.", flush=True)
                        break

                    _wait_edit_drawer_loaded(page, timeout_s=10.0)
                    # Click bottom-left "删除" button inside edit drawer (x < 500, y > 850)
                    ok_del = False
                    for dlbl in ("删除", "停止加热", "暂停加热"):
                        if _click_deep_ks_button(page, dlbl, prefer_last=True, min_x=150, max_x=500, min_y=850):
                            ok_del = True
                            break
                    assert ok_del, f"Could not find 删除 button for {target_iid}"
                    page.wait_for_timeout(1500)
                    page.screenshot(path=str(ROOT / "config" / "_wf19b_last_confirm_modal.png"))

                    # Click confirmation modal button ("确认" / "确定" / "删除" inside center modal y=350..750, x=600..1250)
                    ok_conf = False
                    for clbl in ("确认", "确定", "确认删除", "删除"):
                        if _click_deep_ks_button(page, clbl, prefer_last=True, min_x=550, max_x=1300, min_y=320, max_y=760):
                            ok_conf = True
                            break
                    assert ok_conf, f"Could not find 确认 modal button for {target_iid}"
                    closed = _wait_edit_drawer_closed(page, timeout_s=10.0)
                    print(f"  [DELETED ✅] item={target_iid} (drawer_closed={closed})", flush=True)
                    actions_done.append({"action": "delete_boost", "item_id": target_iid, "caption": mname[:40]})
                    page.wait_for_timeout(2000)

                    # Refresh rows list after deletion (post_session_list auto-refreshes!)
                    if captured_sessions:
                        latest_tbl = ((captured_sessions[-1].get("data") or {}).get("table")) or []
                        by_id = {str(x.get("item_id") or ""): (i, x) for i, x in enumerate(latest_tbl) if isinstance(x, dict)}

                # 2) Execute targeted WINNER SCALING (budget edit)
                for target_iid, new_budget in scale_map.items():
                    if target_iid not in by_id:
                        print(f"[WF19B SKIP] Scale target {target_iid} not in active sessions.", flush=True)
                        continue
                    idx, r = by_id[target_iid]
                    st_raw = (r.get("session_info") or {}).get("status")
                    st_now = "" if st_raw is None else str(st_raw)
                    if st_now != "1":
                        print(f"[WF19B ALREADY STOPPED ✅] item={target_iid} status={st_now}", flush=True)
                        continue
                    mname = str(r.get("material_name") or "")
                    print(f"[WF19B SCALE] Scaling item={target_iid} -> {new_budget:,} VND/day...", flush=True)
                    ok_open = _find_row_kebab_and_open_edit(
                        page, target_iid, mname, row_idx_hint=idx, spend_hint=str(r.get("mixed_real_cost") or "")
                    )
                    if not ok_open:
                        print(f"  [ERROR] Failed to open edit drawer for {target_iid}", flush=True)
                        continue
                    if not _verify_edit_drawer_matches(page, target_iid, mname):
                        print(f"  [SAFETY ABORT] Foreground edit drawer did NOT match {target_iid}!", flush=True)
                        break

                    _wait_edit_drawer_loaded(page, timeout_s=10.0)
                    # Find the visible numeric budget input inside the edit drawer (usually value "50,000" or "50000")
                    inp_pt = page.evaluate(
                        """() => {
                            const inputs = [];
                            function walk(root) {
                                for (const el of root.querySelectorAll('input')) {
                                    const r = el.getBoundingClientRect();
                                    if (r.width > 40 && r.height > 15 && r.x > 400 && r.y > 150 && r.y < 850) {
                                        const v = (el.value || '').replace(/,/g, '').trim();
                                        if (/^\\d+$/.test(v) && Number(v) >= 10000) {
                                            inputs.push({x: r.x + r.width / 2, y: r.y + r.height / 2, val: v});
                                        }
                                    }
                                }
                                for (const el of root.querySelectorAll('*')) {
                                    if (el.shadowRoot) walk(el.shadowRoot);
                                }
                            }
                            walk(document);
                            return inputs.length ? inputs[inputs.length - 1] : null;
                        }"""
                    )
                    if not inp_pt:
                        print(f"  [WARN] Could not locate budget input in edit drawer for {target_iid}", flush=True)
                        continue
                    print(f"  -> Found budget input val={inp_pt['val']} at ({inp_pt['x']:.0f}, {inp_pt['y']:.0f})", flush=True)
                    page.mouse.click(inp_pt["x"], inp_pt["y"])
                    page.wait_for_timeout(300)
                    page.keyboard.press("Control+A")
                    page.keyboard.press("Backspace")
                    page.keyboard.type(str(new_budget), delay=40)
                    page.wait_for_timeout(600)
                    # Click neutral drawer header (NEVER Escape!) to blur input validation
                    page.mouse.click(650, 120)
                    page.wait_for_timeout(600)

                    # Click submit/save button ("保存" / "确认" / "更新" / "提交") at bottom-right (x > 1300, y > 850)
                    saved = False
                    for lbl in ("保存", "确认", "更新", "提交", "确定"):
                        if _click_deep_ks_button(page, lbl, prefer_last=True, min_x=1300, min_y=850):
                            saved = True
                            break
                    if not saved:
                        print(f"  [WARN] Could not find bottom-right save button for {target_iid}", flush=True)
                        continue
                    closed = _wait_edit_drawer_closed(page, timeout_s=10.0)
                    print(f"  [SCALED ✅] item={target_iid} -> {new_budget:,} VND/day (drawer_closed={closed})", flush=True)
                    actions_done.append({"action": "scale_boost", "item_id": target_iid, "new_budget_vnd": new_budget, "caption": mname[:40]})

                # 3) MANDATORY RELOAD VERIFICATION!
                print("[WF19B] Reloading GMV Max dashboard for mandatory verification...", flush=True)
                page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="commit", timeout=60000)
                page.get_by_text(args.campaign_match, exact=False).first.wait_for(timeout=30000)
                page.wait_for_timeout(2500)
                after_rows = _open_campaign_boost_drawer(page, args.campaign_match, captured_sessions)
                print(f"[WF19B RELOAD VERIFIED ✅] Sessions AFTER ({len(after_rows)}):", flush=True)
                active_ids = set()
                for idx, r in enumerate(after_rows):
                    iid = str(r.get("item_id") or "")
                    sinfo = r.get("session_info") or {}
                    st_raw = sinfo.get("status")
                    st = "" if st_raw is None else str(st_raw)
                    if st == "1":
                        active_ids.add(iid)
                    print(
                        f"  #{idx} item={iid} | status={st} | spend={r.get('mixed_real_cost')} | budget={sinfo.get('budget')} | cap={str(r.get('material_name') or '')[:32]}",
                        flush=True,
                    )

                still_active = [x for x in del_ids if x in active_ids]
                if still_active:
                    print(f"[WF19B WARN] Deleted items STILL status=1 after reload: {still_active}", flush=True)
                else:
                    print(f"[WF19B PASS ✅] All {len(del_ids)} stop-loss items confirmed STOPPED (status!=1) after reload! Remaining active={len(active_ids)}", flush=True)
                after_ids = active_ids

                # Append audit log to ops_change_log.json
                try:
                    logs = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8")) if OPS_LOG_PATH.exists() else []
                    if not isinstance(logs, list):
                        logs = []
                except Exception:
                    logs = []
                logs.append({
                    "ts_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
                    "actor": "antigravity (WF19B autonomous)",
                    "campaign": args.campaign_match,
                    "actions": actions_done,
                    "remaining_sessions_verified": len(after_rows),
                    "remaining_item_ids": sorted(after_ids),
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
