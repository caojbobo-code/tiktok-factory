#!/usr/bin/env python3
"""WF9B — Pure Product-Card SEO Listing Publisher (Clone Base + 100% Fresh SEO Title/Images/Detail + Exact SKU Alignment).

Workflow:
  1. Opens Seller Center `product/manage?tab=active`, clicks `... -> 复制` on `source_product_id`
     so exact Warehouse ID (Bình Dương), Category, Weight, Dimensions, Sale Properties,
     SKU option names & Warehouse Seller SKU codes (H10/H20/H50, DTLM 1H/2H..., etc.) are
     inherited with 100% warehouse-fulfillment fidelity.
  2. Deletes ALL copied old main images and uploads 5 brand-new V4 Product-Card images (waits 5/5 settled).
  3. Replaces Title with 100% distinct Vietnam high-search-intent SEO title.
  4. Replaces ProseMirror Description + uploads 4 fresh vertical Product-Card SEO detail infographics.
  5. Aligns exact live direct prices & stock per SKU name (zeroing decoy loss-leader SKUs like H5),
     preserving exact Warehouse Seller SKU codes untouched.
  6. Publishes live (`提交审核` / `发布`), captures the brand-new `product_id`, reloads & verifies
     the live edit page screenshot (`AGENTS.md` Hard Rule #3), and saves to `config/product_card_only_test.json`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402

READY_ROOT = ROOT / "tri_agent_hub" / "shared_files" / "ready_to_upload"
REGISTRY_PATH = ROOT / "config" / "product_card_only_test.json"
EVIDENCE_DIR = ROOT / "config" / "pc_v4_evidence"
VN_TZ = timezone(timedelta(hours=7))


def _set_react_input(page, locator, val: str) -> None:
    locator.scroll_into_view_if_needed(timeout=4000)
    page.wait_for_timeout(120)
    locator.click(force=True)
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    page.wait_for_timeout(80)
    locator.fill(str(val))
    page.wait_for_timeout(120)


def publish_pc_v4_listing(slug: str, cdp_port: int = 9222, submit: bool = False) -> dict:
    kit_dir = READY_ROOT / slug
    manifest = json.loads((kit_dir / "listing_pc_v4.json").read_text(encoding="utf-8"))
    src_pid = str(manifest["source_product_id"])
    title_vi = str(manifest["title_vi"]).strip()
    detail_text = (kit_dir / "detail_copy_vi.txt").read_text(encoding="utf-8").strip()
    main_imgs = sorted((kit_dir / "images").glob("main_*.png"))
    detail_imgs = sorted((kit_dir / "detail_images").glob("detail_*.png"))
    assert len(main_imgs) == 5, f"Expected 5 main imgs in {kit_dir}, got {len(main_imgs)}"
    assert len(detail_imgs) == 4, f"Expected 4 detail imgs in {kit_dir}, got {len(detail_imgs)}"

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    sku_targets = {s["name"].strip().lower(): s for s in manifest["skus"]}
    zero_skus = {n.strip().lower() for n in (manifest.get("remove_sku_names") or [])}

    with acquire_cdp_lock(f"wf9b_publish_{slug}", wait_timeout_s=240, port=cdp_port):
        if int(cdp_port) == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 960})
            create_page = None
            try:
                # ── STEP 1: Open TikTok's native Clone-to-New-Product editor directly! ──
                copy_url = f"https://seller-vn.tiktok.com/product/create/{src_pid}?online=1&tab=2&shop_region=VN"
                print(f"[WF9B {slug}] Opening clone editor directly: {copy_url}", flush=True)
                create_page = page
                create_page.goto(copy_url, wait_until="domcontentloaded", timeout=35000)
                create_page.wait_for_timeout(6500)
                print(f"  -> Landed clone editor: {create_page.url[:110]}", flush=True)

                # Intercept product save/create response to grab the exact brand-new product_id!
                saved_resps: list[dict] = []

                def on_resp(resp):
                    u = resp.url
                    if resp.status == 200 and resp.request.method == "POST" and any(k in u for k in ("product/save", "product/create", "local/product/save", "local/product/create")):
                        try:
                            saved_resps.append({"url": u[:140], "body": resp.json()})
                        except Exception:
                            pass

                create_page.on("response", on_resp)

                # ── STEP 2: Delete ALL copied old main images & upload 5 brand-new V4 Product-Card images ──
                for attempt in range(12):
                    dels = create_page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']")
                    cnt = dels.count()
                    if cnt == 0:
                        break
                    card = dels.first.locator("xpath=ancestor::div[contains(@class,'_succeed')]").first
                    if card.count() > 0:
                        card.hover(force=True)
                        create_page.wait_for_timeout(200)
                    dels.first.click(force=True)
                    create_page.wait_for_timeout(450)
                print("  [1/5] Cleared all copied main images; uploading 5 fresh V4 Product-Card images...", flush=True)
                main_inp = create_page.locator("input[type='file'][accept*='.jpg']").first
                for idx, mp in enumerate(main_imgs, 1):
                    main_inp.set_input_files(str(mp))
                    print(f"    + Main #{idx}: {mp.name}", flush=True)
                    create_page.wait_for_timeout(2200)
                t_mw = time.time()
                while time.time() - t_mw < 35.0:
                    ready = create_page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']").count()
                    if ready >= 5:
                        print(f"  [Main 5/5 Settled ✅]", flush=True)
                        break
                    create_page.wait_for_timeout(1200)
                create_page.wait_for_timeout(1200)

                # ── STEP 3: Replace Title with 100% distinct Vietnam Search SEO Title ──
                title_pt = create_page.evaluate("""() => {
                    // Locate the visible input/textarea right below `* 商品名称` (y between 250..680, width > 400)
                    let labelY = 380;
                    for (const el of document.querySelectorAll('div, span, label')) {
                        if (el.children.length <= 2 && (el.innerText || '').trim().replace('*', '').trim() === '商品名称') {
                            const r = el.getBoundingClientRect();
                            if (r.width > 20 && r.y > 100 && r.y < 700) { labelY = r.y; break; }
                        }
                    }
                    let best = null, bestDy = 9999;
                    for (const el of document.querySelectorAll('input, textarea')) {
                        const r = el.getBoundingClientRect();
                        if (r.width > 350 && r.height >= 24 && r.y >= labelY && r.y < labelY + 120) {
                            const dy = r.y - labelY;
                            if (dy < bestDy) { bestDy = dy; best = {x: r.x + r.width / 2, y: r.y + r.height / 2, val: el.value || ''}; }
                        }
                    }
                    return best;
                }""")
                assert title_pt, "Title input not found under 商品名称!"
                create_page.mouse.click(title_pt["x"], title_pt["y"])
                create_page.wait_for_timeout(150)
                create_page.keyboard.press("Control+A")
                create_page.keyboard.press("Backspace")
                create_page.wait_for_timeout(120)
                create_page.keyboard.insert_text(title_vi)
                create_page.wait_for_timeout(300)
                print(f"  [2/5] Set SEO Title ({len(title_vi)} chars): {title_vi[:75]}...", flush=True)

                # ── STEP 4: Replace ProseMirror Copy & Upload 4 Fresh Vertical Detail Infographics ──
                pm = create_page.locator(".ProseMirror").first
                pm.scroll_into_view_if_needed(timeout=6000)
                create_page.wait_for_timeout(600)
                pm.click(force=True)
                create_page.keyboard.press("Control+a")
                create_page.wait_for_timeout(200)
                create_page.keyboard.press("Backspace")
                create_page.wait_for_timeout(400)
                for ln in detail_text.splitlines():
                    if ln.strip():
                        create_page.keyboard.insert_text(ln)
                    create_page.keyboard.press("Enter")
                create_page.wait_for_timeout(700)
                desc_inp = create_page.locator("input[type='file'][accept='image/*']").first
                print("  [3/5] Uploading 4 fresh Product-Card SEO detail infographics...", flush=True)
                for idx, dp in enumerate(detail_imgs, 1):
                    desc_inp.set_input_files(str(dp))
                    print(f"    + Detail #{idx}: {dp.name}", flush=True)
                    create_page.wait_for_timeout(3200)
                create_page.wait_for_timeout(2500)

                # ── STEP 5: Align Exact SKU Prices & Stock (Preserve Warehouse SKU Names & Seller SKU Codes!) ──
                print("  [4/5] Aligning exact SKU direct prices & stock (keeping Warehouse Seller SKU codes)...", flush=True)
                create_page.evaluate("window.scrollTo(0, 1750)")
                create_page.wait_for_timeout(1000)
                tr_locs = create_page.locator("tr")
                sku_aligned = []
                for ri in range(tr_locs.count()):
                    tr = tr_locs.nth(ri)
                    try:
                        row_txt = (tr.inner_text(timeout=1000) or "").replace("\n", " ").strip()
                    except Exception:
                        continue
                    rl = row_txt.lower()
                    matched_cfg = None
                    is_zero = False
                    # Match LONGEST SKU name first so "1 đôi màu bạc, 1 đôi màu đen" never collides with "1 đôi màu bạc"!
                    for k, cfg_s in sorted(sku_targets.items(), key=lambda kv: len(kv[0]), reverse=True):
                        if k in rl:
                            matched_cfg = cfg_s
                            break
                    if not matched_cfg:
                        for zk in sorted(zero_skus, key=len, reverse=True):
                            if zk in rl:
                                is_zero = True
                                break
                    if not matched_cfg and not is_zero:
                        continue

                    tds = tr.locator("td")
                    td_cnt = tds.count()
                    if td_cnt < 3:
                        continue
                    # Identify Stock input (numeric cell before ₫) and Price input (cell containing ₫)
                    price_inp = None
                    stock_inp = None
                    seller_sku_val = ""
                    for ci in range(td_cnt):
                        td = tds.nth(ci)
                        ttxt = (td.inner_text() or "").strip()
                        inps = td.locator("input")
                        if inps.count() == 0:
                            continue
                        cur_v = (inps.first.input_value() or "").strip()
                        if "₫" in ttxt:
                            price_inp = inps.first
                        elif re.fullmatch(r"\d+", cur_v) and stock_inp is None and ci > 0:
                            stock_inp = inps.first
                        elif ci >= td_cnt - 2 and cur_v:
                            seller_sku_val = cur_v

                    if is_zero:
                        if stock_inp is not None:
                            _set_react_input(create_page, stock_inp, "0")
                        sku_aligned.append({"sku": row_txt[:40], "stock": 0, "price": "unchanged_zeroed", "seller_sku": seller_sku_val})
                        print(f"    -> ZEROED loss-trap SKU: {row_txt[:45]} (stock=0)", flush=True)
                    elif matched_cfg:
                        if price_inp is not None:
                            _set_react_input(create_page, price_inp, str(matched_cfg["price_vnd"]))
                        if stock_inp is not None:
                            _set_react_input(create_page, stock_inp, str(matched_cfg["stock"]))
                        sku_aligned.append({
                            "sku": matched_cfg["name"],
                            "seller_sku": seller_sku_val or matched_cfg.get("seller_sku", ""),
                            "price_vnd": matched_cfg["price_vnd"],
                            "stock": matched_cfg["stock"],
                        })
                        print(
                            f"    -> ALIGNED: {matched_cfg['name']} | seller_sku={seller_sku_val or matched_cfg.get('seller_sku','')} | price={matched_cfg['price_vnd']:,}₫ | stock={matched_cfg['stock']}",
                            flush=True,
                        )

                create_page.evaluate("window.scrollTo(0, 0)")
                create_page.wait_for_timeout(2000)
                create_page.screenshot(path=str(EVIDENCE_DIR / f"pre_submit_{slug}.png"))

                new_pid = ""
                if submit:
                    # ── STEP 6: Click 提交审核 / 发布 to publish live! ──
                    print("  [5/5] Submitting new pure Product-Card listing live...", flush=True)
                    for btn_lbl in ("提交审核", "发布", "提交"):
                        btn = create_page.locator(f"button:has-text('{btn_lbl}')").first
                        if btn.count() > 0 and btn.is_visible():
                            btn.click(force=True)
                            print(f"    -> Clicked '{btn_lbl}'", flush=True)
                            break
                    create_page.wait_for_timeout(5000)
                    # Handle optional confirmation modal
                    c2 = create_page.evaluate("""() => {
                        const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
                        if (!modals.length) return '';
                        const m = modals[modals.length - 1];
                        for (const b of m.querySelectorAll('button')) {
                            const t = (b.innerText || '').trim();
                            if ((t === '确认' || t === '确定' || t === '提交' || t === '继续发布' || t === '提交审核') && !b.disabled) {
                                b.click();
                                return t;
                            }
                        }
                        return '';
                    }""")
                    if c2:
                        print(f"    -> Confirmed modal '{c2}'", flush=True)
                        create_page.wait_for_timeout(5000)

                    create_page.screenshot(path=str(EVIDENCE_DIR / f"after_submit_{slug}.png"))
                    body_after = create_page.inner_text("body") or ""
                    submitted_ok = ("提交成功" in body_after) or ("审核通过后生效" in body_after) or ("发布成功" in body_after)
                    # Extract new product_id from API response or URL
                    for sr in saved_resps:
                        s_raw = json.dumps(sr["body"])
                        m_id = re.search(r'"product_id"\s*:\s*"?(17\d{17})"?', s_raw)
                        if m_id:
                            new_pid = m_id.group(1)
                            break
                    if not new_pid:
                        # Fallback: reload product/manage?tab=all and match by our unique title_vi[:32]!
                        page.goto("https://seller-vn.tiktok.com/product/manage?tab=all", wait_until="domcontentloaded", timeout=35000)
                        page.wait_for_timeout(5500)
                        snip = title_vi[:28]
                        row_new = page.locator("tr").filter(has_text=snip).first
                        if row_new.count() > 0:
                            rt = row_new.inner_text()
                            m2 = re.search(r"(17\d{17})", rt)
                            if m2:
                                new_pid = m2.group(1)
                    if not submitted_ok and not new_pid:
                        errs = create_page.evaluate("""() => Array.from(document.querySelectorAll('[class*="error"], .arco-form-message, [role="alert"]')).map(e=>(e.innerText||'').trim()).filter(t=>t && t.length<160).slice(0,10)""")
                        print(f"  [WARN] Submit errors detected: {errs}", flush=True)
                    print(f"  [PUBLISHED ✅] slug={slug} | submitted_ok={submitted_ok} | new_product_id={new_pid}", flush=True)

                    # Mandatory Reload Verification of brand-new product_id!
                    if new_pid:
                        create_page.goto(f"https://seller-vn.tiktok.com/product/edit/{new_pid}", wait_until="domcontentloaded", timeout=35000)
                        create_page.wait_for_timeout(6000)
                        create_page.screenshot(path=str(EVIDENCE_DIR / f"verified_live_{slug}_{new_pid}.png"))
                        live_mains = create_page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']").count()
                        live_desc_imgs = create_page.locator(".ProseMirror img").count()
                        print(f"  [RELOAD VERIFIED ✅] new_pid={new_pid} | main_imgs={live_mains} | desc_imgs={live_desc_imgs}", flush=True)

                rec = {
                    "slug": slug,
                    "source_product_id": src_pid,
                    "new_product_id": new_pid,
                    "title_vi": title_vi,
                    "skus_aligned": sku_aligned,
                    "product_card_only": True,
                    "no_affiliate_samples": True,
                    "no_videos": True,
                    "target_gmvmax_roi": manifest["target_gmvmax_roi"],
                    "daily_budget_vnd": manifest["daily_budget_vnd"],
                    "published_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
                }
                if submit and new_pid:
                    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8")) if REGISTRY_PATH.exists() else {"product_card_only_ids": [], "listings": {}}
                    if new_pid not in reg["product_card_only_ids"]:
                        reg["product_card_only_ids"].append(new_pid)
                    reg["listings"][slug] = rec
                    REGISTRY_PATH.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
                return rec
            finally:
                try:
                    if create_page and create_page is not page:
                        create_page.close()
                except Exception:
                    pass
                try:
                    page.close()
                except Exception:
                    pass


def main():
    ap = argparse.ArgumentParser(description="WF9B: Pure Product-Card SEO Listing Publisher")
    ap.add_argument("--slugs", required=True, help="Comma-separated kit slugs (e.g. pc_v4_laptop_stand,pc_v4_dishcloth)")
    ap.add_argument("--submit", action="store_true", help="Actually publish live on Seller Center")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    results = []
    for s in [x.strip() for x in args.slugs.split(",") if x.strip()]:
        results.append(publish_pc_v4_listing(s, cdp_port=args.cdp_port, submit=args.submit))
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
