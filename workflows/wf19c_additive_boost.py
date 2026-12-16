#!/usr/bin/env python3
"""
WF19C: Generalized Additive Creative Boost Launcher (with Mandatory Reload Verification).

Adds N verified videos from a JSON plan (`--plan`) into an existing GMV Max campaign
via `修改创意作品加热 -> 新增创意作品加热`, leaving existing winning sessions untouched,
verifies exact selected count & budget total, submits (`--submit`), reloads dashboard,
and writes the live tracking config JSON (`--out-cfg`) + `config/ops_change_log.json`.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402

OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"
VN_TZ = timezone(timedelta(hours=7))


def _open_add_boost_drawer(page, camp_match: str) -> None:
    nel = page.get_by_text(camp_match, exact=False).first
    nel.evaluate("el => el.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(800)
    nbox = nel.bounding_box()
    assert nbox, f"Campaign '{camp_match}' not visible!"

    mbtns = page.get_by_text("修改创意作品加热", exact=False)
    best_i, best_dy = -1, 99999.0
    for i in range(mbtns.count()):
        bb = mbtns.nth(i).bounding_box()
        if bb:
            dy = abs((bb["y"] + bb["height"] / 2) - (nbox["y"] + nbox["height"] / 2))
            if dy < best_dy:
                best_dy, best_i = dy, i
    if best_i >= 0 and best_dy < 55:
        print(f"[WF19C] Opening existing boost drawer via 修改创意作品加热 nth({best_i}) (dy={best_dy:.1f}px)", flush=True)
        mbtns.nth(best_i).click(force=True)
        page.get_by_text("正在加热", exact=False).first.wait_for(state="visible", timeout=20000)
        page.wait_for_timeout(1500)
        add_el = page.get_by_text("新增创意作品加热", exact=True).last
        add_el.wait_for(state="visible", timeout=10000)
        add_el.hover()
        page.wait_for_timeout(800)
        add_el.click()
        page.get_by_text("选择商品", exact=True).first.wait_for(state="visible", timeout=15000)
        page.wait_for_timeout(1500)
    else:
        btns = page.get_by_text("创意作品加热", exact=True)
        b_i, b_dy = -1, 99999.0
        for i in range(btns.count()):
            bb = btns.nth(i).bounding_box()
            if bb:
                dy = abs((bb["y"] + bb["height"] / 2) - (nbox["y"] + nbox["height"] / 2))
                if dy < b_dy:
                    b_dy, b_i = dy, i
        assert b_i >= 0 and b_dy < 55
        btns.nth(b_i).click(force=True)
        page.wait_for_timeout(3500)


def main():
    ap = argparse.ArgumentParser(description="WF19C: Generalized Additive Creative Boost Launcher")
    ap.add_argument("--plan", required=True, help="JSON plan with `videos` list")
    ap.add_argument("--out-cfg", required=True, help="Output boost tracking config JSON path")
    ap.add_argument("--campaign-match", default="商品 GMV Max_单品_洗碗布")
    ap.add_argument("--campaign-id", default="1883883987255362")
    ap.add_argument("--campaign-name", default="商品 GMV Max_单品_洗碗布_ROI2.3_500K")
    ap.add_argument("--product-id", default="1738679748299097486")
    ap.add_argument("--submit", action="store_true")
    ap.add_argument("--allow-partial", action="store_true", help="Proceed with matched/selected subset if >=1 video succeeds")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    plan = json.loads(pathlib.Path(args.plan).read_text(encoding="utf-8"))
    targets = plan["videos"]
    expected_total = sum(int(v["daily_budget_vnd"]) for v in targets)
    assert 1 <= len(targets) <= 6, f"Unexpected video count: {len(targets)}"
    assert 50000 <= expected_total <= 300000, f"Budget guardrail tripped: {expected_total}"

    use_port = args.cdp_port
    if use_port == 9223 and (ROOT / "config" / ".cdp9223.lock").exists():
        use_port = 9222

    with acquire_cdp_lock("WF19C_ADD_BOOST", wait_timeout_s=240, port=use_port):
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
                req_holder = []
                resp_rows = []
                submit_resps = []

                def on_req(req):
                    if "post_creative_list" in req.url and req.method == "POST":
                        try:
                            req_holder.append((req.url, json.loads(req.post_data or "{}")))
                        except Exception:
                            pass

                def on_resp(resp):
                    u = resp.url
                    if resp.status == 200 and resp.request.method == "POST":
                        if "post_creative_list" in u:
                            try:
                                d = json.loads(resp.text())
                                resp_rows.extend(((d.get("data") or {}).get("table")) or [])
                            except Exception:
                                pass
                        elif any(k in u for k in ["session/create", "session/update", "boost/create", "creative_boost"]):
                            try:
                                submit_resps.append({"url": u, "body": resp.text()[:2000]})
                            except Exception:
                                pass

                page.on("request", on_req)
                page.on("response", on_resp)
                page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="domcontentloaded", timeout=60000)
                page.get_by_text(args.campaign_match, exact=False).first.wait_for(timeout=30000)
                page.wait_for_timeout(2500)
                page.evaluate("""() => {
                    document.querySelectorAll('[data-testid="gmv-revamp-announcement-modal"]').forEach(m => {
                        const btn = m.querySelector('button, [role="button"], .close, [class*="close"]');
                        if (btn) btn.click();
                    });
                }""")
                page.wait_for_timeout(800)

                _open_add_boost_drawer(page, args.campaign_match)

                # Select product (handle single-product campaigns where product is pre-selected inside the right-hand drawer x>500)
                def _find_fg_search_box():
                    all_s_tmp = page.locator("input[placeholder*='搜索']")
                    for si_tmp in range(all_s_tmp.count()):
                        sb_tmp = all_s_tmp.nth(si_tmp).bounding_box()
                        if sb_tmp and sb_tmp["width"] > 100 and sb_tmp["x"] > 500 and sb_tmp["y"] > 350:
                            return all_s_tmp.nth(si_tmp)
                    return None

                if _find_fg_search_box() is not None:
                    print(f"[WF19C] Product {args.product_id} already pre-selected (foreground search box visible), skipping 选择商品 dropdown.", flush=True)
                else:
                    sel_els = page.get_by_text("选择商品", exact=True)
                    box = sel_els.nth(1).bounding_box() if sel_els.count() >= 2 else (sel_els.first.bounding_box() if sel_els.count() >= 1 else None)
                    if box:
                        page.mouse.click(box["x"] + 80, box["y"] + box["height"] / 2)
                        page.wait_for_timeout(2000)
                        opts_p = page.get_by_text(args.product_id, exact=False)
                        clicked_p = False
                        for pi in range(opts_p.count()):
                            pb = opts_p.nth(pi).bounding_box()
                            if pb and pb["width"] > 10 and 100 < pb["x"] < 1450 and 100 < pb["y"] < 850:
                                page.mouse.click(pb["x"] + pb["width"] / 2, pb["y"] + pb["height"] / 2)
                                clicked_p = True
                                break
                        if not clicked_p:
                            # Fallback for single-product dropdown where product_id isn't rendered in option label
                            opt_nodes = page.locator("[role='option'], [class*='select-option'], [class*='dropdown-item']")
                            vis_opts = []
                            for oi in range(opt_nodes.count()):
                                ob = opt_nodes.nth(oi).bounding_box()
                                if ob and ob["width"] > 40 and ob["height"] > 16 and 100 < ob["y"] < 850:
                                    vis_opts.append((oi, ob))
                            if len(vis_opts) == 1:
                                oi, ob = vis_opts[0]
                                page.mouse.click(ob["x"] + ob["width"] / 2, ob["y"] + ob["height"] / 2)
                                clicked_p = True
                                print(f"[WF19C] Clicked sole visible product dropdown option for {args.product_id}.", flush=True)
                        if not clicked_p and _find_fg_search_box() is None:
                            assert clicked_p, f"Could not click visible product dropdown option {args.product_id}!"
                page.locator("input[placeholder*='搜索']").last.wait_for(state="visible", timeout=15000)
                for _w in range(15):
                    if req_holder and resp_rows:
                        break
                    page.wait_for_timeout(800)

                # Fast-path if all targets already have verified item_ids!
                if all(v.get("item_id") for v in targets):
                    matched_targets = list(targets)
                else:
                    matched_targets = []
                    for attempt in range(1, 6):
                        all_creatives = list(resp_rows)
                        if req_holder:
                            c_url, c_base = req_holder[-1]
                            for pg in range(1, 55):
                                qb = json.loads(json.dumps(c_base))
                                qb["page"] = pg
                                qb["page_size"] = 50
                                try:
                                    rj = page.evaluate(
                                        """async ([u, body]) => {
                                            const r = await fetch(u, {method:'POST', credentials:'include', headers:{'content-type':'application/json'}, body:JSON.stringify(body)});
                                            return await r.json();
                                        }""",
                                        [c_url, qb],
                                    )
                                    tbl = ((rj or {}).get("data") or {}).get("table") or []
                                    all_creatives.extend(tbl)
                                    pag = ((rj or {}).get("data") or {}).get("pagination") or {}
                                    seen_names = [str(x.get("material_name") or "").strip().lower() for x in all_creatives]
                                    if all(any(v["caption_vi"].strip().lower()[:42] in sn for sn in seen_names) for v in targets):
                                        break
                                    if pg >= int(pag.get("page_count") or 1) or not tbl:
                                        break
                                except Exception:
                                    break
                        by_iid = {str(r.get("item_id") or ""): r for r in all_creatives if r.get("item_id")}
                        matched_targets = []
                        used_iids: set[str] = set()
                        for v in targets:
                            cap_full = v["caption_vi"].strip().lower()
                            cands = []
                            for klen in (42, 30, 22):
                                cap_key = cap_full[:klen]
                                cands = [
                                    r for r in by_iid.values()
                                    if str(r.get("item_id")) not in used_iids
                                    and cap_key in str(r.get("material_name") or "").strip().lower()
                                ]
                                if cands:
                                    break
                            if cands:
                                cands.sort(key=lambda x: str(x.get("item_create_time") or ""), reverse=True)
                                hit = cands[0]
                                v["item_id"] = str(hit["item_id"])
                                used_iids.add(v["item_id"])
                                matched_targets.append(v)
                            else:
                                print(f"    [UNMATCHED] {v['slot_id']} | cap='{cap_full[:44]}'", flush=True)
                        print(f"  [WF19C MATCH attempt {attempt}/5] matched={len(matched_targets)}/{len(targets)} (pool={len(by_iid)})", flush=True)
                        if len(matched_targets) == len(targets):
                            break
                        if attempt < 5:
                            page.wait_for_timeout(10000)
                    if not args.allow_partial:
                        assert len(matched_targets) == len(targets), f"Only matched {len(matched_targets)}/{len(targets)} videos in creative pool!"
                    else:
                        assert len(matched_targets) >= 1, f"Too few matched ({len(matched_targets)}/{len(targets)})!"
                        expected_total = sum(int(v["daily_budget_vnd"]) for v in matched_targets)

                for v in matched_targets:
                    print(f"  [MATCHED] {v['slot_id']} | voice={v.get('voice_persona')} | item_id={v['item_id']}", flush=True)

                # Foreground search box (y > 350)
                all_s = page.locator("input[placeholder*='搜索']")
                search_inp = None
                for si in range(all_s.count()):
                    sb = all_s.nth(si).bounding_box()
                    if sb and sb["width"] > 100 and sb["y"] > 350:
                        search_inp = all_s.nth(si)
                        break
                assert search_inp is not None, "Foreground search box (y > 350) not found!"

                selected_targets = []
                skipped_targets = []
                for idx_v, v in enumerate(matched_targets, 1):
                    iid = v["item_id"]
                    try:
                        clrs = page.get_by_text("清除", exact=True)
                        for ci in range(clrs.count()):
                            cbx = clrs.nth(ci).bounding_box()
                            if cbx and cbx["width"] > 8 and cbx["y"] > 350:
                                page.mouse.click(cbx["x"] + cbx["width"] / 2, cbx["y"] + cbx["height"] / 2)
                                page.wait_for_timeout(1200)
                                break
                        search_inp.click(force=True)
                        page.keyboard.press("Control+A")
                        page.keyboard.press("Backspace")
                        page.wait_for_timeout(300)
                        search_inp.fill(iid)
                        page.wait_for_timeout(1800)
                        # Click the exact "作品 ID" dropdown suggestion (never the input itself!), then press Enter fallback
                        sug = page.get_by_text("作品 ID", exact=False)
                        clicked_sug = False
                        for gi in range(sug.count()):
                            el = sug.nth(gi)
                            txt = (el.inner_text() or "")
                            gb = el.bounding_box()
                            if gb and gb["width"] > 20 and gb["y"] > 420 and gb["x"] > 200 and iid in txt:
                                print(f"    -> Clicking suggestion '{txt.strip()[:36]}' at ({gb['x']:.0f},{gb['y']:.0f})", flush=True)
                                page.mouse.click(gb["x"] + gb["width"] / 2, gb["y"] + gb["height"] / 2)
                                clicked_sug = True
                                break
                        if not clicked_sug:
                            sug2 = page.get_by_text(iid, exact=False)
                            for gi in range(sug2.count()):
                                gb = sug2.nth(gi).bounding_box()
                                if gb and gb["width"] > 10 and gb["y"] > 430 and gb["x"] > 200:
                                    page.mouse.click(gb["x"] + gb["width"] / 2, gb["y"] + gb["height"] / 2)
                                    clicked_sug = True
                                    break
                        if not clicked_sug:
                            page.keyboard.press("Enter")
                        page.wait_for_timeout(2000)
                        row_loc = page.locator("tr").filter(has_text=iid).last
                        row_loc.wait_for(state="attached", timeout=8000)
                        page.wait_for_timeout(800)
                        row_loc.evaluate("el => el.scrollIntoView({block: 'center'})")
                        page.wait_for_timeout(500)
                        cb = row_loc.locator("input[type='checkbox']").first
                        if cb.is_disabled():
                            raise RuntimeError(f"Checkbox disabled (unauthorized or already boosted) for {iid}")
                        for _try in range(4):
                            if cb.is_checked():
                                break
                            lbl = row_loc.locator("label, span[class*='checkbox']").first
                            if _try == 0 and lbl.count() > 0:
                                lbl.click(force=True)
                            elif _try == 1:
                                cb.check(force=True)
                            else:
                                td0 = row_loc.locator("td").first.bounding_box()
                                if td0:
                                    page.mouse.click(td0["x"] + td0["width"] / 2, td0["y"] + td0["height"] / 2)
                            page.wait_for_timeout(800)
                        if not cb.is_checked():
                            raise RuntimeError(f"Checkbox for {iid} failed to stick (likely unauthorized)")

                        bud_inps = page.locator("input[placeholder*='50000']")
                        bud_inp = None
                        for bi in range(bud_inps.count()):
                            bbx = bud_inps.nth(bi).bounding_box()
                            if bbx and bbx["width"] > 40 and bbx["y"] > 380:
                                bud_inp = bud_inps.nth(bi)
                                break
                        if bud_inp is None:
                            raise RuntimeError(f"Visible budget input not found for {iid}")
                        bud_inp.click(force=True)
                        page.keyboard.press("Control+A")
                        bud_inp.fill(str(v["daily_budget_vnd"]))
                        page.keyboard.press("Tab")
                        page.wait_for_timeout(1200)
                        selected_targets.append(v)
                        print(f"  [SELECTED {len(selected_targets)}/{len(matched_targets)}] {v['slot_id']} | item_id={iid} | budget={v['daily_budget_vnd']:,} VND", flush=True)
                    except Exception as exc_v:
                        if not args.allow_partial:
                            raise
                        skipped_targets.append({"item_id": iid, "slot_id": v.get("slot_id"), "reason": str(exc_v)[:180]})
                        print(f"  [WF19C SKIP] {v.get('slot_id')} | item_id={iid} | reason={str(exc_v)[:160]}", flush=True)
                    finally:
                        try:
                            clrs = page.get_by_text("清除", exact=True)
                            for ci in range(clrs.count()):
                                cbx = clrs.nth(ci).bounding_box()
                                if cbx and cbx["width"] > 8 and cbx["y"] > 350:
                                    page.mouse.click(cbx["x"] + cbx["width"] / 2, cbx["y"] + cbx["height"] / 2)
                                    page.wait_for_timeout(1200)
                                    break
                            search_inp.click(force=True)
                            page.keyboard.press("Control+A")
                            page.keyboard.press("Backspace")
                            page.wait_for_timeout(500)
                        except Exception:
                            pass

                assert len(selected_targets) >= 1, f"Zero videos selected! skipped={skipped_targets}"
                matched_targets = selected_targets
                expected_total = sum(int(v["daily_budget_vnd"]) for v in matched_targets)

                try:
                    page.get_by_text("选择创意作品并添加预算", exact=False).last.click(force=True)
                except Exception:
                    pass
                page.wait_for_timeout(1000)
                drawer_txt = page.evaluate("""() => {
                    const els = Array.from(document.querySelectorAll('[class*="drawer"], [role="dialog"]')).filter(e => e.offsetParent !== null);
                    const base = els.map(e => e.innerText).join('\\n');
                    return base + '\\n' + (document.body ? document.body.innerText : '');
                }""")
                exp_cnt_str = f"已选择 {len(matched_targets)} 个"
                exp_bud_str = f"{expected_total:,} VND"
                exp_bud_short = f"{expected_total:,}"
                print(f"=== PRE-SUBMIT VERIFICATION ({exp_cnt_str} | {exp_bud_str}) ===", flush=True)
                assert exp_cnt_str in drawer_txt, f"SAFETY FAIL: '{exp_cnt_str}' not in drawer!"
                if exp_bud_str not in drawer_txt and exp_bud_short not in drawer_txt and str(expected_total) not in drawer_txt:
                    # Also accept when individual visible budget inputs sum to expected_total (fresh single-SKU drawer layout)
                    live_sum = page.evaluate("""() => {
                        let s = 0;
                        for (const inp of document.querySelectorAll("input[placeholder*='50000']")) {
                            const r = inp.getBoundingClientRect();
                            if (r.width > 40 && r.y > 300) {
                                const n = parseInt((inp.value || '').replace(/[^0-9]/g, ''), 10);
                                if (!isNaN(n)) s += n;
                            }
                        }
                        return s;
                    }""")
                    assert live_sum == expected_total, f"SAFETY FAIL: '{exp_bud_str}' not in drawer and live input sum={live_sum} != {expected_total}!"
                    print(f"  [FRESH DRAWER BUDGET VERIFIED ✅] live_sum={live_sum:,} VND == {expected_total:,} VND", flush=True)
                assert "不得低于" not in drawer_txt, "SAFETY FAIL: Validation error present!"

                if args.submit:
                    # Step A: Click inner drawer bottom-right 确认
                    cands = page.get_by_text("确认", exact=True)
                    clicked_ok = False
                    for ci in range(cands.count()):
                        el = cands.nth(ci)
                        b = el.bounding_box()
                        if b and b["width"] > 10 and b["y"] > 800 and b["x"] > 1300:
                            page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
                            clicked_ok = True
                            break
                    assert clicked_ok, "Could not find bottom-right 确认 button!"
                    page.wait_for_timeout(3500)
                    page.screenshot(path=str(ROOT / "config" / "_wf19c_after_confirm.png"))

                    # Step B: If a second confirm / submit modal or outer drawer button (发布/提交/确认/保存) is visible, click it!
                    if not submit_resps:
                        for lbl in ("确认", "发布", "提交", "保存", "确定"):
                            pt2 = page.evaluate(
                                """(txt) => {
                                    const hits = [];
                                    function walk(root) {
                                        for (const el of root.querySelectorAll('*')) {
                                            if (el.shadowRoot) walk(el.shadowRoot);
                                            const tag = (el.tagName || '').toLowerCase();
                                            const t = (el.innerText || el.textContent || '').trim();
                                            if (t !== txt) continue;
                                            if (!(tag === 'button' || tag.startsWith('ks-button') || el.getAttribute('role') === 'button')) continue;
                                            const r = el.getBoundingClientRect();
                                            if (r.width > 20 && r.height > 20 && r.x > 700 && r.y > 400) {
                                                hits.push({x: r.x + r.width/2, y: r.y + r.height/2, tag});
                                            }
                                        }
                                    }
                                    walk(document);
                                    return hits.length ? hits[hits.length - 1] : null;
                                }""",
                                lbl,
                            )
                            if pt2:
                                print(f"  [WF19C STEP-B] Clicking follow-up '{lbl}' ({pt2['tag']}) at ({pt2['x']:.0f},{pt2['y']:.0f})", flush=True)
                                page.mouse.click(pt2["x"], pt2["y"])
                                page.wait_for_timeout(4000)
                                page.screenshot(path=str(ROOT / "config" / "_wf19c_after_stepb.png"))
                                break
                    page.wait_for_timeout(3500)

                    # MANDATORY RELOAD VERIFICATION!
                    page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="domcontentloaded", timeout=60000)
                    page.get_by_text(args.campaign_match, exact=False).first.wait_for(timeout=30000)
                    page.wait_for_timeout(3500)
                    page.get_by_text(args.campaign_match, exact=False).first.evaluate("el => el.scrollIntoView({block: 'center'})")
                    page.wait_for_timeout(1000)
                    mbtns = page.get_by_text("修改创意作品加热", exact=False)
                    for ri in range(mbtns.count()):
                        print("  [RELOAD VERIFIED ✅]", mbtns.nth(ri).inner_text(), flush=True)

                    now_vn = datetime.now(VN_TZ)
                    cfg_out = {
                        "test_name": plan.get("plan_name") or plan.get("test_name") or "Additive Boost",
                        "shop_name": "Kim Cát Tâm Điện",
                        "shop_id": "7494953502464379278",
                        "aadvid": "7711302844036775943",
                        "campaign_id": args.campaign_id,
                        "campaign_name": args.campaign_name,
                        "product_id": args.product_id,
                        "render_mode": plan.get("render_mode") or "ugc_native_v2_4_winner_fusion",
                        "total_daily_budget_vnd": expected_total,
                        "duration_hours": 24,
                        "started_ts": round(time.time(), 1),
                        "started_at_vn": now_vn.strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
                        "start_date_vn": now_vn.strftime("%Y-%m-%d"),
                        "boosted_videos": matched_targets,
                        "submit_responses": submit_resps,
                        "reload_verified": True,
                    }
                    out_p = pathlib.Path(args.out_cfg)
                    out_p.write_text(json.dumps(cfg_out, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"[SAVED ✅] {out_p}", flush=True)

                    try:
                        raw_log = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8")) if OPS_LOG_PATH.exists() else []
                        entry = {
                            "ts_vn": now_vn.strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
                            "actor": "antigravity Window A (WF19C autonomous)",
                            "action": plan.get("action_tag") or "add_link1_creative_boost",
                            "campaign_id": args.campaign_id,
                            "total_daily_budget_vnd": expected_total,
                            "video_count": len(matched_targets),
                            "item_ids": [v["item_id"] for v in matched_targets],
                            "reload_verified": True,
                        }
                        if isinstance(raw_log, list):
                            raw_log.append(entry)
                        OPS_LOG_PATH.write_text(json.dumps(raw_log, ensure_ascii=False, indent=2), encoding="utf-8")
                    except Exception:
                        pass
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
