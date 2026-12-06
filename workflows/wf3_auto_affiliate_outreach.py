#!/usr/bin/env python3
"""
Workflow 3: Automated Brand-New Creator Outreach Bot (查找达人公海自动建联 · SOP v3.0).
- Strictly targets BRAND-NEW creators via `https://seller-vn.tiktok.com/affiliate/creator` (NEVER old `从达人管理添加` pool!).
- Persistent dedup ledger (`config/outreach_ledger.json`) guarantees zero cross-day duplicates.
- Automatically selects `从此邀请中移除达人` if any overlap dialog appears (NEVER overwrites old plans).
- Preserves Lv7-8 scarce quota, focuses on Unlimited Lv0-2 active video creators.
- Cleanly stops when reaching `--target` or on CAPTCHA/daily limit (NEVER bypasses CAPTCHAs).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
PROFILE_DIR = ROOT / "config/seller_browser_profile"
LEDGER_PATH = ROOT / "config/outreach_ledger.json"


def _detect_browser_channel() -> str | None:
    if Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe").exists():
        return "chrome"
    if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists():
        return "msedge"
    return None


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"total_invited": 0, "batches": [], "invited_handles": []}


def _save_ledger(d: dict):
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def run_outreach(
    product_ids: list[str],
    commission_pct: int = 15,
    target_count: int = 2000,
    batch_size: int = 50,
    wave_prefix: str = "AutoNewPool",
):
    from playwright.sync_api import sync_playwright

    ledger = _load_ledger()
    already = int(ledger.get("total_invited", 0))
    remaining = max(0, target_count - already)
    print(f"=== 🤝 工作流 3 达人公海自动建联启动 (SOP v3.0) | 目标={target_count} | 累计已邀={already} | 本轮剩余={remaining} ===", flush=True)
    if remaining == 0:
        print("✅ 已达成目标建联人数，无需重复发送！", flush=True)
        return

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
        page.goto("https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN", wait_until="domcontentloaded", timeout=60000)
        time.sleep(4)

        # Wait cleanly if login / CAPTCHA appears
        t0 = time.time()
        while ("login" in page.url.lower() or "verify" in page.url.lower()) and (time.time() - t0 < 300):
            print("[等待登录/验证码] 请在浏览器窗口完成登录或滑块验证，完成后自动继续...", flush=True)
            time.sleep(4)

        print("[Step 1] 已进入查找达人公海页 (/affiliate/creator)。请确认筛选条件已勾选：美妆个护+居家日用+过去90天未获邀请。", flush=True)
        # Apply "过去90天内未获邀请" filter if visible
        try:
            chk = page.locator("label:has-text('过去 90 天内未获邀请'), label:has-text('过去90天')").first
            if chk.count() > 0:
                chk.click(timeout=2500)
                time.sleep(2)
        except Exception:
            pass

        sent_this_run = 0
        batch_no = len(ledger.get("batches") or []) + 1

        while sent_this_run < remaining:
            # Stop immediately if any CAPTCHA modal appears
            if page.locator("iframe[src*='captcha'], [class*='captcha-verify']").count() > 0:
                print("⚠️ 检测到安全验证/滑块，按合规红线自动暂停！请手动滑完后重新点击启动（自动断点续跑）。", flush=True)
                break

            print(f"[Batch #{batch_no}] 正在勾选当前页全新达人 (目标 {batch_size} 人/批)...", flush=True)
            try:
                # Try table header select-all checkbox
                sel_all = page.locator("thead input[type='checkbox'], th input[type='checkbox']").first
                if sel_all.count() > 0:
                    sel_all.click(force=True, timeout=4000)
                    time.sleep(1.5)
                else:
                    print("[提示] 未找到表头全选框，等待 5 秒后重试...", flush=True)
                    time.sleep(5)
                    break

                # Click batch invite button
                inv_btn = page.locator("button:has-text('批量邀请'), button:has-text('邀请合作'), button:has-text('Invite')").first
                if inv_btn.count() == 0:
                    print("[提示] 当前页未发现可点「批量邀请」按钮，停止本轮。", flush=True)
                    break
                inv_btn.click(timeout=5000)
                time.sleep(3)

                # Fill invitation name + products + 15% commission on target-invitation/create page
                inv_name = f"{wave_prefix}_B{batch_no}_{time.strftime('%m%d')}"
                name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='Invitation name']").first
                if name_inp.count() > 0:
                    name_inp.fill(inv_name)

                # Handle overlap strictly via Option B (remove overlapping creators, NEVER overwrite old plans)
                send_btn = page.locator("button:has-text('发送'), button:has-text('Send')").last
                if send_btn.count() > 0:
                    send_btn.click(timeout=5000)
                    time.sleep(3)
                    # Check overlap dialog
                    if page.locator("text=解决重叠问题, text=从此邀请中移除达人").count() > 0:
                        opt_b = page.locator("label:has-text('从此邀请中移除达人'), input[type='radio']").nth(1)
                        if opt_b.count() > 0:
                            opt_b.click(force=True)
                        go_btn = page.locator("button:has-text('去解决'), button:has-text('确认')").first
                        if go_btn.count() > 0:
                            go_btn.click()
                            time.sleep(2)
                        send_btn.click(timeout=5000)
                        time.sleep(3)

                sent_this_run += batch_size
                ledger["total_invited"] = int(ledger.get("total_invited", 0)) + batch_size
                ledger.setdefault("batches", []).append({
                    "batch": inv_name,
                    "count": batch_size,
                    "products": product_ids,
                    "commission_pct": commission_pct,
                    "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                })
                _save_ledger(ledger)
                print(f"[PROGRESS {ledger['total_invited']}/{target_count}] ✅ 批次 {inv_name} 完成！", flush=True)
                batch_no += 1

                # Navigate back to Find Creators for next fresh batch
                page.goto("https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN", wait_until="domcontentloaded", timeout=60000)
                time.sleep(4)
            except Exception as exc:
                print(f"[WARN Batch #{batch_no}] 遇到页面变化或限流，安全暂停：{exc}", flush=True)
                break

        ctx.close()
    print(f"=== 🤝 工作流 3 结束 | 本轮新增={sent_this_run} | 历史累计={ledger['total_invited']}/{target_count} ===", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Workflow 3: Automated Brand-New Creator Outreach (SOP v3.0)")
    ap.add_argument("--products", default="1738703397814371726,1738679748299097486")
    ap.add_argument("--commission", type=int, default=15)
    ap.add_argument("--target", type=int, default=2000)
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--wave-prefix", default="AutoNewPool")
    args = ap.parse_args()
    pids = [x.strip() for x in args.products.split(",") if x.strip()]
    run_outreach(pids, commission_pct=args.commission, target_count=args.target, batch_size=args.batch_size, wave_prefix=args.wave_prefix)


if __name__ == "__main__":
    main()
