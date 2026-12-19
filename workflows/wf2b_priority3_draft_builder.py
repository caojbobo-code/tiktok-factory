#!/usr/bin/env python3
"""WF2B — Batch-1 Priority-1 Warehouse Draft Builder (#N8, #04, #06).

HARD SAFETY LOCK:
  - STRICTLY saves listings into Seller Center `草稿箱 (Drafts)` with stock=0.
  - NEVER clicks `发布` / `提交审核` / `更新` / `Publish` / `Submit`!
  - NEVER touches active listings, C02, A01, GMV Max campaigns, or closes Chrome 9222.
  - Uses `acquire_cdp_lock(..., port=9222)` and verifies post-save on BOTH `tab=draft` and `tab=active`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, install_bytedance_blocker  # noqa: E402

READY_ROOT = ROOT / "tri_agent_hub/shared_files/ready_to_upload"
EVIDENCE_DIR = ROOT / "config/priority3_draft_evidence"
IN_TRANSIT_FILE = ROOT / "config/in_transit_preorder_skus.json"

FORBIDDEN_PUBLISH_WORDS = ("发布", "提交审核", "提交", "更新", "publish", "submit", "update", "đăng")
ALLOWED_DRAFT_WORDS = ("另存为草稿", "保存草稿", "存为草稿", "save as draft", "lưu nháp")


def _set_input(page, loc, val: str, press_enter: bool = False) -> None:
    loc.scroll_into_view_if_needed(timeout=4000)
    page.wait_for_timeout(120)
    loc.click(force=True)
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    page.wait_for_timeout(80)
    page.keyboard.type(str(val), delay=20)
    if press_enter:
        page.keyboard.press("Enter")
    else:
        page.keyboard.press("Tab")
    page.wait_for_timeout(150)


def _clear_and_upload_main_images(page, img_paths: list[Path]) -> int:
    # Delete any existing main images first
    for _ in range(18):
        dels = page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']")
        if dels.count() == 0:
            break
        card = dels.first.locator("xpath=ancestor::div[contains(@class,'_succeed') or contains(@class,'image')]").first
        if card.count() > 0:
            try:
                card.hover(force=True, timeout=1500)
                page.wait_for_timeout(160)
            except Exception:
                pass
        try:
            dels.first.click(force=True, timeout=2000)
        except Exception:
            break
        page.wait_for_timeout(320)

    main_inp = page.locator("input[type='file'][accept*='.jpg'], input[type='file'][accept*='image']").first
    for idx, mp in enumerate(img_paths, 1):
        main_inp.set_input_files(str(mp))
        print(f"    + Main #{idx}/{len(img_paths)}: {mp.name}", flush=True)
        page.wait_for_timeout(1800)

    t0 = time.time()
    ready = 0
    while time.time() - t0 < 45.0:
        ready = page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']").count()
        if ready >= len(img_paths):
            break
        page.wait_for_timeout(1200)
    print(f"    -> Main images settled: {ready}/{len(img_paths)}", flush=True)
    return ready


def _fill_title(page, title_vi: str) -> None:
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(350)
    pt = page.evaluate("""() => {
        let labelY = -1;
        for (const el of document.querySelectorAll('div, span, label')) {
            const tx = (el.innerText || '').trim().replace('*', '').trim();
            if (el.children.length <= 2 && (tx === '商品名称' || tx === 'Product name' || tx === 'Tên sản phẩm')) {
                const r = el.getBoundingClientRect();
                if (r.width > 20 && r.y > 40 && r.y < 1400) { labelY = r.y; break; }
            }
        }
        if (labelY < 0) labelY = 350;
        let best = null, bestDy = 9999;
        for (const el of document.querySelectorAll('input:not([type="file"]):not([type="checkbox"]):not([type="radio"]), textarea')) {
            const r = el.getBoundingClientRect();
            if (r.width > 280 && r.height >= 12 && r.y >= labelY && r.y < labelY + 180) {
                const dy = r.y - labelY;
                if (dy < bestDy) { bestDy = dy; best = {x: r.x + r.width / 2, y: r.y + r.height / 2}; }
            }
        }
        return best;
    }""")
    if not pt:
        raise RuntimeError("Title input not found below 商品名称!")
    page.mouse.click(pt["x"], pt["y"])
    page.wait_for_timeout(150)
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    page.wait_for_timeout(100)
    page.keyboard.insert_text(title_vi)
    page.keyboard.press("Tab")
    page.wait_for_timeout(500)
    print(f"    -> Title set ({len(title_vi)} chars): {title_vi[:68]}...", flush=True)


def _select_safe_category_if_new(page, search_kw: str, prefer_keywords: list[str]) -> str:
    """For brand-new drafts (#N8), unlock 销售信息/物流信息 by selecting a safe non-electrical category."""
    page.wait_for_timeout(2200)
    bad_words = ("电动", "电器", "激光", "光子", "仪器", "laser", "ipl", "electric", "điện")
    chosen = ""

    # 1. Try clicking the `应用` button inside the `建议` category recommendation panel
    try:
        rec_btn = page.locator("text=/\\d+\\s*条建议/").first
        if rec_btn.count() > 0 and rec_btn.is_visible():
            rec_btn.click(force=True)
            page.wait_for_timeout(1500)
        # Look for rows that have an `应用` button (as seen in Seller Center VN UI!)
        apply_btns = page.locator("button:has-text('应用')")
        for i in range(min(apply_btns.count(), 12)):
            b = apply_btns.nth(i)
            if not b.is_visible():
                continue
            row_txt = b.locator("xpath=ancestor::div[1]").inner_text() or ""
            if len(row_txt) < 6:
                row_txt = b.locator("xpath=ancestor::div[2]").inner_text() or ""
            low = row_txt.lower()
            if any(bw in low for bw in bad_words):
                continue
            if any(k.lower() in low for k in prefer_keywords + ["沐浴", "脱毛", "身体护理", "剃毛"]):
                b.click(force=True)
                chosen = row_txt.replace("\n", " ").strip()[:90]
                page.wait_for_timeout(2500)
                break
        # Fill L / W / H inputs by exact Chinese placeholders
        for ph, key in (("长度", "l"), ("宽度", "w"), ("高度", "h")):
            di = page.locator(f"input[placeholder='{ph}']").first
            if di.count() > 0 and dims.get(key):
                _set_input(page, di, str(int(dims[key])))
    except Exception:
        pass

    # 2. If `销售信息` still says `请先选择类目`, open `* 类目` dropdown and search `search_kw`
    body_now = page.inner_text("body") or ""
    if "请先选择类目" in body_now:
        cat_pt = page.evaluate("""() => {
            let labelY = -1;
            for (const el of document.querySelectorAll('div, span, label')) {
                const tx = (el.innerText || '').trim().replace('*', '').trim();
                if (el.children.length <= 2 && (tx === '类目' || tx === 'Category' || tx === 'Hạng mục')) {
                    const r = el.getBoundingClientRect();
                    if (r.width > 10 && r.y > 100 && r.y < 800) { labelY = r.y; break; }
                }
            }
            if (labelY < 0) return null;
            let best = null, bestDy = 9999;
            for (const el of document.querySelectorAll('[role="combobox"], input, [class*="cascader"], [class*="select"]')) {
                const r = el.getBoundingClientRect();
                if (r.width > 280 && r.height >= 12 && r.y >= labelY + 6 && r.y < labelY + 140) {
                    const dy = r.y - labelY;
                    if (dy < bestDy) { bestDy = dy; best = {x: r.x + r.width / 2, y: r.y + r.height / 2}; }
                }
            }
            return best;
        }""")
        if cat_pt:
            page.mouse.click(cat_pt["x"], cat_pt["y"])
            page.wait_for_timeout(900)
            page.keyboard.insert_text(search_kw)
            page.wait_for_timeout(1800)
            opts = page.locator("[role='option'], [class*='option'], [class*='cascader'] li, [class*='select-option']")
            for i in range(min(opts.count(), 15)):
                try:
                    if not opts.nth(i).is_visible():
                        continue
                    txt = (opts.nth(i).inner_text() or "").strip()
                except Exception:
                    continue
                if not txt or len(txt) < 3:
                    continue
                low = txt.lower()
                if any(b in low for b in bad_words):
                    continue
                if any(k.lower() in low for k in prefer_keywords + [search_kw, "脱毛", "护理", "美容", "身体"]):
                    try:
                        opts.nth(i).click(force=True, timeout=2500)
                        chosen = txt
                        page.wait_for_timeout(2000)
                        break
                    except Exception:
                        continue

    print(f"    -> Category auto-select: {chosen or '(kept existing or fallback)'}", flush=True)
    return chosen


def _fill_description_and_detail_images(page, desc_vi: str, detail_imgs: list[Path]) -> None:
    pm = page.locator(".ProseMirror").first
    if pm.count() == 0:
        pm = page.locator("div[contenteditable='true']").first
    pm.scroll_into_view_if_needed(timeout=6000)
    page.wait_for_timeout(400)
    pm.click(force=True)
    page.keyboard.press("Control+a")
    page.wait_for_timeout(150)
    page.keyboard.press("Backspace")
    page.wait_for_timeout(350)
    for ln in desc_vi.splitlines():
        if ln.strip():
            page.keyboard.insert_text(ln)
        page.keyboard.press("Enter")
    page.wait_for_timeout(500)

    desc_inps = page.locator("input[type='file'][accept='image/*']")
    if desc_inps.count() > 0:
        for idx, dp in enumerate(detail_imgs, 1):
            desc_inps.first.set_input_files(str(dp))
            print(f"    + Detail #{idx}/{len(detail_imgs)}: {dp.name}", flush=True)
            page.wait_for_timeout(2600)
        page.wait_for_timeout(1400)


def _upload_sku_thumb_if_possible(page, tr, img_path: Path) -> bool:
    """Upload or replace the SKU thumbnail inside a variant table row (clears old thumbnail first!)."""
    if not img_path.exists():
        return False
    try:
        first_td = tr.locator("td").first
        first_td.scroll_into_view_if_needed(timeout=3000)
        page.wait_for_timeout(200)

        # If an existing thumbnail <img> is already present, hover it and click the delete/trash icon on the overlay!
        if first_td.locator("img").count() > 0:
            img_el = first_td.locator("img").first
            img_el.hover(force=True, timeout=1500)
            page.wait_for_timeout(350)
            # In TikTok Seller Center Arco image box, hover reveals icons (preview=left, delete=right)
            del_clicked = False
            del_loc = first_td.locator("svg[data-id*='delete'], [class*='delete'], [aria-label*='delete'], [class*='remove']")
            if del_loc.count() > 0:
                try:
                    del_loc.last.click(force=True, timeout=1500)
                    del_clicked = True
                except Exception:
                    pass
            if not del_clicked:
                # Hover overlay inside the thumbnail box typically has 2 SVGs (eye + trash); click the rightmost visible SVG inside the image wrapper!
                pt = first_td.evaluate("""(td) => {
                    const img = td.querySelector('img');
                    if (!img) return null;
                    const ir = img.getBoundingClientRect();
                    const svgs = Array.from(td.querySelectorAll('svg, button, span[role="button"]')).filter(el => {
                        const r = el.getBoundingClientRect();
                        return r.width >= 8 && r.width <= 36 && r.height >= 8 && r.x >= ir.x - 6 && r.x <= ir.right + 6 && r.y >= ir.y - 6 && r.y <= ir.bottom + 6;
                    });
                    if (!svgs.length) return null;
                    svgs.sort((a, b) => b.getBoundingClientRect().x - a.getBoundingClientRect().x);
                    const r = svgs[0].getBoundingClientRect();
                    return {x: r.x + r.width / 2, y: r.y + r.height / 2, n: svgs.length};
                }""")
                if pt:
                    page.mouse.click(pt["x"], pt["y"])
                    del_clicked = True
            if del_clicked:
                page.wait_for_timeout(600)

        # Now check if a direct file input exists inside first_td
        fi = first_td.locator("input[type='file']")
        if fi.count() > 0:
            fi.first.set_input_files(str(img_path))
            page.wait_for_timeout(1600)
            return True

        # Otherwise click the empty upload slot and intercept native file chooser
        slot = first_td.locator("[class*='upload'], [class*='image'], button, svg").first
        if slot.count() == 0:
            return False
        with page.expect_file_chooser(timeout=3500) as fc_info:
            slot.click(force=True)
        fc_info.value.set_files(str(img_path))
        page.wait_for_timeout(1800)
        return True
    except Exception:
        return False


def _sync_variants_and_zero_stock(page, skus: list[dict], weight_g: int, dims: dict) -> list[dict]:
    """Ensure exact multi-variant option names, SKU images, honest prices, and STRICT stock=0."""
    page.evaluate("window.scrollTo(0, 1750)")
    page.wait_for_timeout(1000)

    # 1. If multi-variant inputs aren't ready OR variation name is still unset (`暂无可用的 SKU`), configure variation name & toggle image switch!
    opt_inps = page.locator("input[placeholder='输入选项'], input[placeholder='添加其他值']")
    has_empty_var_table = "暂无可用的 SKU" in (page.inner_text("body") or "")
    if (opt_inps.count() == 0 or has_empty_var_table) and len(skus) > 1:
        page.evaluate("""() => {
            for (const el of document.querySelectorAll('div, span, h2, h3')) {
                if ((el.innerText || '').trim() === '销售信息') {
                    el.scrollIntoView({block: 'start'}); break;
                }
            }
        }""")
        page.wait_for_timeout(700)
        sw = page.locator("button[role='switch']").first
        if sw.count() > 0 and sw.is_visible() and sw.get_attribute("aria-checked") != "true":
            sw.click(force=True)
            page.wait_for_timeout(1200)
        # If no variation block exists yet, click `+ 添加变体`
        if page.locator("input[placeholder='输入选项'], input[placeholder='添加其他值']").count() == 0:
            add_var_btn = page.locator("button:has-text('添加变体'), button:has-text('启用变体')").first
            if add_var_btn.count() > 0 and add_var_btn.is_visible():
                add_var_btn.click(force=True)
                page.wait_for_timeout(1200)

        # Ensure variation name is chosen (`input[placeholder='请选择或输入销售属性']` -> `+ 新增` -> popup input + `添加`)
        vn_inp = page.locator("input[placeholder='请选择或输入销售属性']").first
        if vn_inp.count() > 0 and vn_inp.is_visible() and not (vn_inp.input_value() or "").strip():
            vn_inp.scroll_into_view_if_needed(timeout=3000)
            vn_inp.click(force=True)
            page.wait_for_timeout(600)
            add_new = page.locator("text=新增").first
            if add_new.count() > 0 and add_new.is_visible():
                add_new.click(force=True)
                page.wait_for_timeout(600)
                add_btn = page.locator("button:has-text('添加')").last
                if add_btn.count() > 0 and add_btn.is_visible():
                    ab = add_btn.bounding_box()
                    # Click the custom-property input directly to the left of the `添加` button
                    page.mouse.click(ab["x"] - 120, ab["y"] + ab["height"] / 2)
                    page.wait_for_timeout(200)
                    page.keyboard.type("Phân loại", delay=25)
                    page.wait_for_timeout(400)
                    add_btn.click(force=True)
                    page.wait_for_timeout(1000)
                    print("    -> Variation property created via +新增/添加: Phân loại", flush=True)

        # Turn on `添加图片` switch/checkbox if present and unchecked
        try:
            lbl_img = page.locator("label:has-text('添加图片')").first
            if lbl_img.count() > 0 and lbl_img.is_visible():
                cb = lbl_img.locator("input[type='checkbox']").first
                if cb.count() == 0 or not cb.is_checked():
                    lbl_img.click(force=True)
                    page.wait_for_timeout(600)
        except Exception:
            pass

    # 2. Fill every option sequentially (TikTok dynamically adds `添加其他值` after each option is typed!)
    opt_sel = "input[placeholder='输入选项'], input[placeholder='添加其他值']"
    if page.locator(opt_sel).count() > 0:
        for i, sku in enumerate(skus):
            inps = page.locator(opt_sel)
            if i >= inps.count():
                add_opt = page.locator("button:has-text('添加选项')").first
                if add_opt.count() > 0:
                    add_opt.scroll_into_view_if_needed(timeout=3000)
                    add_opt.click(force=True)
                    page.wait_for_timeout(500)
                    inps = page.locator(opt_sel)
            if i < inps.count():
                _set_input(page, inps.nth(i), sku["variant_vi"], press_enter=False)
                page.keyboard.press("Tab")
                page.wait_for_timeout(450)
        page.wait_for_timeout(1200)
        print(f"    -> Variant option inputs synced: {len(skus)}/{len(skus)}", flush=True)

    # 3. Populate every SKU row in `变体列表` table: SKU image + stock=0 + honest price + seller_sku
    trs = page.locator("table tbody tr")
    aligned = []
    row_cnt = trs.count()
    print(f"    -> Detected {row_cnt} SKU table rows (target {len(skus)} SKUs)", flush=True)

    for i in range(min(row_cnt, len(skus))):
        tr = trs.nth(i)
        cfg = skus[i]
        img_ok = _upload_sku_thumb_if_possible(page, tr, Path(cfg["image"]))
        tds = tr.locator("td")
        td_cnt = tds.count()
        price_inp = None
        stock_inp = None
        sku_inp = None
        for ci in range(td_cnt):
            td = tds.nth(ci)
            ttxt = (td.inner_text() or "").strip()
            inps = td.locator("input:not([type='file'])")
            if inps.count() == 0:
                continue
            ph = (inps.first.get_attribute("placeholder") or "").lower()
            cur_v = (inps.first.input_value() or "").strip()
            if "₫" in ttxt or "价" in ph or "price" in ph:
                price_inp = inps.first
            elif ci == 1 or "库存" in ph or "quantity" in ph or "stock" in ph:
                if stock_inp is None:
                    stock_inp = inps.first
            elif ci >= td_cnt - 2 or "sku" in ph or "kc-" in cur_v.lower():
                sku_inp = inps.first
        if stock_inp is not None:
            _set_input(page, stock_inp, "0")
        if price_inp is not None:
            _set_input(page, price_inp, str(int(cfg["retail_price_vnd"])))
        if sku_inp is not None and cfg.get("sku_code"):
            try:
                _set_input(page, sku_inp, cfg["sku_code"])
            except Exception:
                pass
        aligned.append({
            "idx": i,
            "variant": cfg["variant_vi"],
            "price_vnd": cfg["retail_price_vnd"],
            "stock": 0,
            "sku_code": cfg["sku_code"],
            "sku_img_uploaded": img_ok,
        })
        print(f"      * SKU #{i+1}: {cfg['variant_vi']} | {cfg['retail_price_vnd']:,}₫ | stock=0 | code={cfg['sku_code']} | img={img_ok}", flush=True)

    # Fallback if brand-new single-SKU form (row_cnt == 0)
    if row_cnt == 0 and skus:
        p0 = page.locator("input[placeholder*='价格'], input[placeholder*='Price'], input[data-tid*='price']").first
        s0 = page.locator("input[placeholder*='库存'], input[placeholder*='Quantity'], input[data-tid*='quantity'], input[data-tid*='stock']").first
        if p0.count() > 0:
            _set_input(page, p0, str(int(skus[0]["retail_price_vnd"])))
        if s0.count() > 0:
            _set_input(page, s0, "0")
        aligned.append({"idx": 0, "variant": skus[0]["variant_vi"], "price_vnd": skus[0]["retail_price_vnd"], "stock": 0, "sku_code": skus[0]["sku_code"], "mode": "single_base_draft"})

    # 4. Fill package weight & LxWxH dimensions
    page.evaluate("window.scrollBy(0, 500)")
    page.wait_for_timeout(400)
    try:
        # Weight input right next to 克 (g)
        w_inps = page.locator("input[placeholder*='重量'], input[placeholder*='Weight'], input[data-tid*='weight']")
        if w_inps.count() > 0:
            _set_input(page, w_inps.first, str(int(weight_g)))
        else:
            # Locate weight/dimension inputs via text anchor `包裹重量` / `包裹尺寸`
            log_pts = page.evaluate("""() => {
                let wy = -1;
                for (const el of document.querySelectorAll('div, span, label')) {
                    const tx = (el.innerText || '').trim().replace('*', '').trim();
                    if (el.children.length <= 2 && tx === '包裹重量') {
                        wy = el.getBoundingClientRect().y; break;
                    }
                }
                if (wy < 0) return [];
                return Array.from(document.querySelectorAll('input'))
                    .map(el => ({r: el.getBoundingClientRect(), v: el.value||''}))
                    .filter(o => o.r.width > 40 && o.r.y >= wy && o.r.y <= wy + 90)
                    .sort((a, b) => a.r.x - b.r.x)
                    .map(o => ({x: o.r.x + o.r.width/2, y: o.r.y + o.r.height/2}));
            }""")
            vals = [str(int(weight_g)), str(int(dims.get("l", 15))), str(int(dims.get("w", 10))), str(int(dims.get("h", 3)))]
            for pt, val in zip(log_pts, vals):
                page.mouse.click(pt["x"], pt["y"])
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                page.keyboard.insert_text(val)
                page.wait_for_timeout(120)
        # Fill L / W / H inputs by exact Chinese placeholders
        for ph, key in (("长度", "l"), ("宽度", "w"), ("高度", "h")):
            di = page.locator(f"input[placeholder='{ph}']").first
            if di.count() > 0 and dims.get(key):
                _set_input(page, di, str(int(dims[key])))
    except Exception:
        pass
    return aligned


def _click_save_draft_only(page) -> tuple[bool, str]:
    """STRICTLY click ONLY a Draft Save button (`另存为草稿`); hard-refuse ANY Publish/Submit/Update button!"""
    btns = page.locator("button")
    for i in range(btns.count()):
        b = btns.nth(i)
        try:
            if not b.is_visible():
                continue
            txt = (b.inner_text() or "").strip()
        except Exception:
            continue
        low = txt.lower()
        if not txt:
            continue
        if any(fw in low for fw in FORBIDDEN_PUBLISH_WORDS):
            continue
        if any(aw in low for aw in ALLOWED_DRAFT_WORDS):
            b.scroll_into_view_if_needed(timeout=3000)
            page.wait_for_timeout(200)
            b.click(force=True)
            print(f"    -> CLICKED DRAFT BUTTON ONLY: '{txt}'", flush=True)
            return True, txt
    return False, ""


def _extract_pid_from_resps(resps: list[dict], url: str) -> str:
    m = re.search(r"/product/(?:edit|draft)/(\d{15,22})", url or "")
    if m:
        return m.group(1)
    for r in reversed(resps):
        blob = json.dumps(r.get("body") or {}, ensure_ascii=False)
        for pat in (r'"product_id"\s*:\s*"?(17\d{15,20})"?', r'"draft_id"\s*:\s*"?(17\d{15,20})"?', r'"id"\s*:\s*"?(17\d{15,20})"?'):
            mm = re.search(pat, blob)
            if mm:
                return mm.group(1)
    return ""


def sync_priority3_drafts(slugs: list[str], cdp_port: int = 9222, polish_skus_only: bool = False) -> dict:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    results = {}

    with acquire_cdp_lock("wf2b_priority3_drafts", wait_timeout_s=240, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            install_bytedance_blocker(page)
            page.set_viewport_size({"width": 1600, "height": 960})
            try:
                for slug in slugs:
                    kit_dir = READY_ROOT / slug
                    listing = json.loads((kit_dir / "listing.json").read_text(encoding="utf-8"))
                    pid = listing.get("product_id")
                    url = (
                        f"https://seller-vn.tiktok.com/product/edit/{pid}?shop_region=VN"
                        if pid
                        else "https://seller-vn.tiktok.com/product/create?shop_region=VN"
                    )
                    print(f"\n=== [WF2B DRAFT-ONLY] {listing['product_code']} {slug} -> {url} ===", flush=True)
                    saved_resps: list[dict] = []

                    def _on_resp(resp):
                        u = resp.url
                        if resp.status == 200 and resp.request.method == "POST" and any(k in u for k in ("product/save", "draft", "product/create", "local/product")):
                            try:
                                saved_resps.append({"url": u[:140], "body": resp.json()})
                            except Exception:
                                pass

                    page.on("response", _on_resp)
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_selector("input[type='file']", state="attached", timeout=35000)
                    page.wait_for_timeout(2500)

                    main_imgs = [Path(x) for x in listing["main_images"]]
                    detail_imgs = [Path(x) for x in listing["detail_images"]]
                    if polish_skus_only:
                        settled = page.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']").count()
                        if "请先选择类目" in (page.inner_text("body") or ""):
                            _select_safe_category_if_new(
                                page,
                                listing.get("category_search_zh", "脱毛"),
                                ["脱毛", "除毛", "个人护理", "身体护理", "美容工具"],
                            )
                        aligned = _sync_variants_and_zero_stock(page, listing["skus"], listing["weight_g"], listing["dimensions_cm"])
                    else:
                        settled = _clear_and_upload_main_images(page, main_imgs)
                        _fill_title(page, listing["title_vi"])
                        if not pid or "请先选择类目" in (page.inner_text("body") or ""):
                            _select_safe_category_if_new(
                                page,
                                listing.get("category_search_zh", "脱毛"),
                                ["脱毛", "除毛", "个人护理", "身体护理", "美容工具"],
                            )
                        _fill_description_and_detail_images(page, listing["description_vi"], detail_imgs)
                        aligned = _sync_variants_and_zero_stock(page, listing["skus"], listing["weight_g"], listing["dimensions_cm"])

                    page.wait_for_timeout(3500)
                    page.evaluate("window.scrollTo(0, 1700)")
                    page.wait_for_timeout(800)
                    page.screenshot(path=str(EVIDENCE_DIR / f"pre_draft_sales_{slug}.png"))

                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(800)
                    page.screenshot(path=str(EVIDENCE_DIR / f"pre_draft_{slug}.png"))

                    clicked, btn_lbl = _click_save_draft_only(page)
                    page.wait_for_timeout(5500)
                    # Handle optional draft-save confirmation dialog (ONLY safe confirm words, never publish!)
                    try:
                        c_txt = page.evaluate("""() => {
                            const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
                            if (!modals.length) return '';
                            const m = modals[modals.length - 1];
                            const mtxt = (m.innerText || '').toLowerCase();
                            if (mtxt.includes('发布') || mtxt.includes('publish') || mtxt.includes('审核')) return '';
                            for (const b of m.querySelectorAll('button')) {
                                const t = (b.innerText || '').trim();
                                if ((t === '确认' || t === '确定' || t === '保存' || t === '另存为草稿') && !b.disabled) {
                                    b.click();
                                    return t;
                                }
                            }
                            return '';
                        }""")
                        if c_txt:
                            print(f"    -> Confirmed draft dialog: '{c_txt}'", flush=True)
                            page.wait_for_timeout(4000)
                    except Exception:
                        pass

                    new_pid = pid or _extract_pid_from_resps(saved_resps, page.url)
                    page.screenshot(path=str(EVIDENCE_DIR / f"post_draft_{slug}.png"))
                    page.remove_listener("response", _on_resp)

                    results[slug] = {
                        "product_code": listing["product_code"],
                        "product_id": new_pid,
                        "title_vi": listing["title_vi"],
                        "main_settled": settled,
                        "skus_aligned": aligned,
                        "clicked_draft_btn": clicked,
                        "draft_btn_label": btn_lbl,
                        "final_url": page.url[:140],
                    }

                # ── MANDATORY RELOAD VERIFICATION: tab=draft vs tab=active ──
                print("\n=== [VERIFY] Checking tab=draft & tab=active (0 live publish guarantee) ===", flush=True)
                page.goto("https://seller-vn.tiktok.com/product/manage?shop_region=VN&tab=draft", wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(6500)
                draft_text = page.locator("body").inner_text()
                page.screenshot(path=str(EVIDENCE_DIR / "verify_tab_draft.png"))

                # If #N8 pid wasn't caught in POST response, match by unique title snippet in `tab=draft` table!
                for slug, r in results.items():
                    if not r.get("product_id"):
                        snip = r["title_vi"][:26]
                        row = page.locator("tr").filter(has_text=snip).first
                        if row.count() > 0:
                            rt = row.inner_text() or ""
                            mm = re.search(r"(17\d{15,20})", rt)
                            if mm:
                                r["product_id"] = mm.group(1)
                                kit_dir = READY_ROOT / slug
                                listing = json.loads((kit_dir / "listing.json").read_text(encoding="utf-8"))
                                listing["product_id"] = r["product_id"]
                                (kit_dir / "listing.json").write_text(json.dumps(listing, ensure_ascii=False, indent=2), encoding="utf-8")

                page.goto("https://seller-vn.tiktok.com/product/manage?shop_region=VN&tab=active", wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(6000)
                active_text = page.locator("body").inner_text()
                page.screenshot(path=str(EVIDENCE_DIR / "verify_tab_active.png"))

                for slug, r in results.items():
                    pid_s = str(r.get("product_id") or "")
                    snip = r["title_vi"][:26]
                    r["verified_in_draft"] = bool((pid_s and pid_s in draft_text) or (snip in draft_text))
                    r["verified_NOT_in_active"] = bool(((not pid_s) or (pid_s not in active_text)) and (snip not in active_text))
                    print(f"  [{r['product_code']}] pid={pid_s} | in_draft={r['verified_in_draft']} | NOT_in_active={r['verified_NOT_in_active']}", flush=True)
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    out_path = EVIDENCE_DIR / "priority3_draft_sync_latest.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ Saved verification ledger: {out_path}", flush=True)
    return results


def main():
    ap = argparse.ArgumentParser(description="WF2B Priority-1 Warehouse Draft Builder (STRICTLY DRAFT-ONLY!)")
    ap.add_argument("--slugs", default="pu_lotion_kimcat_v4,volume_comb_kimcat_v4,nano_hair_remover_kimcat_v4")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--polish-skus-only", action="store_true", help="Keep already-uploaded main/detail images and polish category/SKU thumbnails/prices/stock=0")
    args = ap.parse_args()
    slugs = [s.strip() for s in args.slugs.split(",") if s.strip()]
    sync_priority3_drafts(slugs, cdp_port=args.cdp_port, polish_skus_only=args.polish_skus_only)


if __name__ == "__main__":
    main()
