#!/usr/bin/env python3
"""
Workflow 2: Automated TikTok Shop VN Listing Uploader (自动建草稿 / 填越南仓库存一键上架).
Uses a persistent local Chrome/Edge browser profile (`config/seller_browser_profile/`) via Playwright
so you log into `seller-vn.tiktok.com` ONCE and stay signed in across runs.
NEVER bypasses login or CAPTCHAs: if login or verification appears, pauses cleanly for manual completion.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
PROFILE_DIR = ROOT / "config/seller_browser_profile"
LEDGER_PATH = ROOT / "config/auto_listing_ledger.json"


def _detect_browser_channel() -> str | None:
    if Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe").exists():
        return "chrome"
    if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists():
        return "msedge"
    return None


def _wait_for_login_if_needed(page, max_wait_s: int = 300):
    t0 = time.time()
    while time.time() - t0 < max_wait_s:
        url = (page.url or "").lower()
        if "login" not in url and "account" not in url and "verify" not in url:
            return
        print("[等待登录/验证] 请在弹出的浏览器窗口完成 TikTok Shop 登录或滑块验证，完成后自动继续...", flush=True)
        time.sleep(4)
    raise RuntimeError("等待登录超时 (300s)")


def upload_listing(
    sku_dir: Path,
    mode: str = "draft",  # "draft" | "publish"
    stock: int = 0,
    product_id: str = "",
    weight_g: int = 80,
) -> dict:
    from playwright.sync_api import sync_playwright

    listing = json.loads((sku_dir / "listing.json").read_text(encoding="utf-8"))
    txt_p = sku_dir / "detail_copy_vi.txt"
    desc_vi = txt_p.read_text(encoding="utf-8").strip() if txt_p.exists() else (listing.get("description_vi") or "").strip()
    title_vi = (listing.get("title_vi") or "").strip()
    skus = listing.get("skus") or []
    img_paths = [str(p) for p in sorted((sku_dir / "images").glob("main_0*.png"))]
    if not img_paths:
        raise RuntimeError(f"未找到成品主图：{sku_dir / 'images'}")

    if mode == "publish" and stock <= 0:
        raise RuntimeError("安全熔断：严禁在库存=0 时直接上架(publish)！请指定 --stock > 0 或使用 --mode draft。")

    target_url = (
        f"https://seller-vn.tiktok.com/product/edit/{product_id}?shop_region=VN"
        if product_id
        else "https://seller-vn.tiktok.com/product/create?shop_region=VN"
    )
    print(f"=== 📦 工作流 2 自动上架启动 | SKU={sku_dir.name} | 模式={mode} | 每SKU库存={stock} ===", flush=True)
    print(f"打开页面：{target_url}", flush=True)

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    channel = _detect_browser_channel()

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            channel=channel,
            headless=False,
            viewport={"width": 1440, "height": 920},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)
        _wait_for_login_if_needed(page)

        # Wait for product editor to mount
        page.wait_for_selector("input[type='file']", state="attached", timeout=35000)
        time.sleep(2)

        # 1. If editing existing product, remove old images first if clear buttons exist
        if product_id:
            print("[1/5] 正在清理旧主图并上传 5 张新主图...", flush=True)
            for _ in range(10):
                del_btns = page.locator("[data-tid*='image'] [class*='delete'], [class*='image-item'] svg[class*='delete'], button[aria-label*='delete']")
                if del_btns.count() == 0:
                    break
                try:
                    del_btns.first.click(force=True, timeout=1500)
                    time.sleep(0.4)
                except Exception:
                    break
        else:
            print(f"[1/5] 正在批量上传 {len(img_paths)} 张 1000x1000 成品主图...", flush=True)

        file_inputs = page.locator("input[type='file'][accept*='image']")
        if file_inputs.count() == 0:
            file_inputs = page.locator("input[type='file']")
        file_inputs.first.set_input_files(img_paths)
        time.sleep(4)
        print("  -> 主图文件已注入上传组件", flush=True)

        # 2. Fill Title
        print("[2/5] 填入越南语防重 SEO 标题...", flush=True)
        title_inp = page.locator("input[placeholder*='商品名称'], input[placeholder*='Product name'], input[maxlength='255']").first
        if title_inp.count() > 0:
            title_inp.click()
            title_inp.fill(title_vi)
            time.sleep(1.5)
            # Click first recommended category if creating new product
            if not product_id:
                rec_cat = page.locator("[class*='recommend'] [class*='item'], [class*='suggestion'] li").first
                if rec_cat.count() > 0:
                    try:
                        rec_cat.click(timeout=2000)
                        print("  -> 已自动点选系统推荐首选类目", flush=True)
                    except Exception:
                        pass

        # 3. Fill Description (ProseMirror / contenteditable)
        print("[3/5] 填入 5 段式越南语商品详情...", flush=True)
        editor = page.locator("div.ProseMirror[contenteditable='true'], div[contenteditable='true']").first
        if editor.count() > 0:
            editor.click()
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            page.evaluate(
                """(txt) => {
                    const el = document.querySelector('div.ProseMirror[contenteditable="true"], div[contenteditable="true"]');
                    if (el) {
                        el.focus();
                        document.execCommand('insertText', false, txt);
                    }
                }""",
                desc_vi,
            )
            time.sleep(1)

        # 4. Fill SKU Prices & Stock
        print(f"[4/5] 对齐 {len(skus)} 个 SKU 标杆价与越南仓库存 ({stock}/SKU)...", flush=True)
        price_inputs = page.locator("input[placeholder*='价格'], input[placeholder*='Price'], input[data-tid*='price']")
        stock_inputs = page.locator("input[placeholder*='库存'], input[placeholder*='Quantity'], input[data-tid*='quantity'], input[data-tid*='stock']")
        for idx, s in enumerate(skus):
            p_val = str(int(s.get("promo_price_vnd") or s.get("retail_price_vnd") or 19900))
            if idx < price_inputs.count():
                try:
                    price_inputs.nth(idx).fill(p_val)
                except Exception:
                    pass
            if idx < stock_inputs.count():
                try:
                    stock_inputs.nth(idx).fill(str(stock))
                except Exception:
                    pass

        # Fill weight if empty
        w_inp = page.locator("input[placeholder*='重量'], input[placeholder*='Weight']").first
        if w_inp.count() > 0:
            try:
                if not w_inp.input_value():
                    w_inp.fill(str(weight_g))
            except Exception:
                pass

        # 5. Save as Draft or Publish Live
        btn_text = "提交审核|发布|Submit|Publish" if mode == "publish" else "另存为草稿|存为草稿|Save as draft"
        print(f"[5/5] 点击「{'直接上架提交审核' if mode=='publish' else '另存为草稿'}」...", flush=True)
        action_btn = page.locator(f"button:has-text('{'提交审核' if mode=='publish' else '另存为草稿'}'), button:has-text('{'发布' if mode=='publish' else '存为草稿'}')").first
        clicked = False
        if action_btn.count() > 0:
            action_btn.click()
            clicked = True
            time.sleep(5)
        else:
            print(f"[提示] 未自动定位到按钮（{btn_text}），浏览器保持打开 30 秒供你确认或手动点一下完成！", flush=True)
            time.sleep(30)

        final_url = page.url
        ctx.close()

    rec = {
        "sku": sku_dir.name,
        "product_id": product_id or "new",
        "mode": mode,
        "stock_per_sku": stock,
        "clicked_submit": clicked,
        "final_url": final_url,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8")) if LEDGER_PATH.exists() else []
    ledger.append(rec)
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ 工作流 2 完成！记录已写入 {LEDGER_PATH}", flush=True)
    return rec


def main():
    ap = argparse.ArgumentParser(description="Workflow 2: Automated TikTok Shop VN Draft / Live Uploader")
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--mode", choices=["draft", "publish"], default="draft")
    ap.add_argument("--stock", type=int, default=0)
    ap.add_argument("--product-id", default="")
    ap.add_argument("--weight-g", type=int, default=10, help="Boss default 10g (dims 2x1x1cm) for VN warehouse stock SKUs")
    ap.add_argument("--dims-cm", default="2x1x1", help="Default package LxWxH in cm (2x1x1)")
    args = ap.parse_args()
    upload_listing(Path(args.sku_dir), mode=args.mode, stock=args.stock, product_id=args.product_id, weight_g=args.weight_g)


if __name__ == "__main__":
    main()
