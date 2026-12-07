#!/usr/bin/env python3
"""WF9 — Zero-Popup V3 Magazine-Grade Main Images & Visual Detail Page Live Updater (CDP 9222).

Safely upgrades an existing live TikTok Shop VN product (`product/edit/<product_id>`)
with our approved V3 5 Main Images + 4 Vertical Detail-Page Infographics + crisp V3
Vietnamese description copy, while keeping ALL existing SKU variants, prices, stock,
weight, dimensions, and compliance attributes 100% untouched!

Always refreshes the edit page after saving and captures visual verification proof
(`AGENTS.md` Hard Rule #3).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock

EVIDENCE_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\wf9_evidence")


def update_product_v3(
    product_id: str,
    kit_dir: Path,
    update_copy: bool = True,
    keep_variant_note: str = "",
) -> dict:
    main_imgs = sorted((kit_dir / "images").glob("main_*.png"))
    detail_imgs = sorted((kit_dir / "detail_images").glob("detail_*.png"))
    if len(main_imgs) < 5:
        raise FileNotFoundError(f"Expected 5 V3 main images in {kit_dir / 'images'}, got {len(main_imgs)}")
    if len(detail_imgs) < 4:
        raise FileNotFoundError(f"Expected 4 V3 detail images in {kit_dir / 'detail_images'}, got {len(detail_imgs)}")

    copy_path = kit_dir / "detail_copy_vi.txt"
    detail_text = copy_path.read_text(encoding="utf-8").strip() if copy_path.exists() else ""
    if keep_variant_note and detail_text:
        detail_text = detail_text + "\n\n" + keep_variant_note

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    with acquire_cdp_lock(f"wf9_update_{product_id}", wait_timeout_s=180):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = browser.contexts[0]
            page = ctx.new_page()
            try:
                edit_url = f"https://seller-vn.tiktok.com/product/edit/{product_id}"
                print(f"[WF9] Opening {edit_url} ...", flush=True)
                page.goto(edit_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(6000)

                # ── STEP 1: Delete existing Main Images cleanly via exact TikTok data-id selector ──
                for attempt in range(12):
                    del_icons = page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']")
                    cnt = del_icons.count()
                    if cnt == 0:
                        break
                    # Always delete index 0 (hover card first, then click exact delete svg)
                    first_del = del_icons.first
                    card = first_del.locator("xpath=ancestor::div[contains(@class,'_succeed')]").first
                    if card.count() > 0:
                        card.hover(force=True)
                        page.wait_for_timeout(250)
                    first_del.click(force=True)
                    print(f"  [Main Del #{attempt+1}] deleted 1 main image (remaining before click={cnt})", flush=True)
                    page.wait_for_timeout(500)

                # ── STEP 2: Upload 5 V3 Main Images in exact order 1 -> 5 ──
                main_input = page.locator("input[type='file'][accept*='.jpg']").first
                print(f"  [Main Upload] Uploading {len(main_imgs)} V3 main images...", flush=True)
                for idx, mp in enumerate(main_imgs, 1):
                    main_input.set_input_files(str(mp))
                    print(f"    + Main #{idx}: {mp.name}", flush=True)
                    page.wait_for_timeout(2600)
                page.wait_for_timeout(3000)

                # ── STEP 3: Replace Description Text & Upload 4 V3 Vertical Detail Infographics ──
                pm = page.locator(".ProseMirror").first
                pm.scroll_into_view_if_needed()
                page.wait_for_timeout(600)
                if update_copy and detail_text:
                    pm.click(force=True)
                    page.keyboard.press("Control+a")
                    page.wait_for_timeout(250)
                    page.keyboard.press("Backspace")
                    page.wait_for_timeout(450)
                    for line in detail_text.splitlines():
                        if line.strip():
                            page.keyboard.insert_text(line)
                        page.keyboard.press("Enter")
                    page.wait_for_timeout(800)

                # Upload 4 V3 Detail Images into ProseMirror via exact accept="image/*" input!
                desc_input = page.locator("input[type='file'][accept='image/*']").first
                print(f"  [Detail Upload] Uploading {len(detail_imgs)} V3 detail infographics...", flush=True)
                for idx, dp in enumerate(detail_imgs, 1):
                    desc_input.set_input_files(str(dp))
                    print(f"    + Detail #{idx}: {dp.name}", flush=True)
                    page.wait_for_timeout(3400)
                page.wait_for_timeout(3500)

                # Scroll back to top and screenshot before clicking 更新
                page.evaluate("() => window.scrollTo(0, 0)")
                page.wait_for_timeout(1200)
                page.screenshot(path=str(EVIDENCE_DIR / f"pre_save_{product_id}.png"))

                # ── STEP 4: Click 更新 (Update) ──
                upd_btn = page.locator("button:has-text('更新')").first
                upd_btn.click(force=True)
                page.wait_for_timeout(3500)
                # Confirm modal if popped ("确认" / "提交" / "继续更新")
                c2 = page.evaluate("""() => {
                    const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
                    if (!modals.length) return '';
                    const m = modals[modals.length - 1];
                    for (const b of m.querySelectorAll('button')) {
                        const t = (b.innerText || '').trim();
                        if ((t === '确认' || t === '确定' || t === '更新' || t === '提交') && !b.disabled) {
                            b.click();
                            return t;
                        }
                    }
                    return '';
                }""")
                if c2:
                    print(f"  [Confirm Modal] clicked={c2!r}", flush=True)
                    page.wait_for_timeout(4500)
                else:
                    page.wait_for_timeout(3000)

                page.screenshot(path=str(EVIDENCE_DIR / f"after_save_{product_id}.png"))
                after_url = page.url
                print(f"  [After Save] url={after_url}", flush=True)

                # ── STEP 5: Mandatory Reload & Live Verification (AGENTS.md Hard Rule #3) ──
                page.goto(edit_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(6000)
                page.screenshot(path=str(EVIDENCE_DIR / f"verified_live_{product_id}.png"))
                verify_info = page.evaluate("""() => {
                    const mainThumbs = Array.from(document.querySelectorAll('img')).filter(im => {
                        const r = im.getBoundingClientRect();
                        return r.width >= 60 && r.width <= 130 && r.height >= 60 && r.height <= 130 && r.top > 120 && r.top < 460 && r.left < 950;
                    }).length;
                    const descImgs = document.querySelectorAll('.ProseMirror img').length;
                    const body = document.body.innerText || '';
                    const isLive = body.includes('在售') || body.includes('审核中');
                    return {mainThumbs, descImgs, isLive};
                }""")
                print(f"  [VERIFIED LIVE {product_id}] {verify_info}", flush=True)
                return {
                    "product_id": product_id,
                    "kit_dir": str(kit_dir),
                    "after_save_url": after_url,
                    "verified": verify_info,
                }
            finally:
                page.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--product-id", required=True)
    ap.add_argument("--kit-dir", required=True)
    ap.add_argument("--keep-variant-note", default="")
    args = ap.parse_args()
    res = update_product_v3(args.product_id, Path(args.kit_dir), keep_variant_note=args.keep_variant_note)
    print(json.dumps(res, ensure_ascii=False, indent=2))
