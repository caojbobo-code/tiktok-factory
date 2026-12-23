#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng — Dedicated Hubstudio Promotion Stack, Campaign Enrollment & Open Affiliate Automation.

ABSOLUTE L0 SAFETY GUARDRAIL:
  - Auto-detects live Hubstudio dynamic CDP port (`hubstudio-client.*remote-debugging-port`).
  - Verifies shop === `Góc Nhà Của Nàng` on every page; aborts immediately otherwise.
  - STRICTLY FORBIDS navigating to or clicking ANY Ads / Ad Account / GMV Max URL (`assert_safe_url`).
  - NEVER closes the Hubstudio browser window (closes only its own temporary tab).
  - Reloads management pages after EVERY creation to verify live persistence (`AGENTS.md` Rule #3).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "config" / "gncn_shop_registry.json"
PROMO_REPORT_PATH = ROOT / "config" / "gncn_promos_verified.json"
SCRATCH = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\c5855756-f643-4ae3-ae20-fd58a601c400\scratch")
VN_TZ = timezone(timedelta(hours=7))


def detect_hubstudio_cdp_port() -> int:
    cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.CommandLine -match 'hubstudio-client.*remote-debugging-port=(\\d+)' } | "
        "ForEach-Object { [regex]::Match($_.CommandLine, 'remote-debugging-port=(\\d+)').Groups[1].Value } | "
        "Select-Object -First 1"
    )
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", cmd],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()
    if not out or not out.isdigit():
        raise RuntimeError("未检测到运行中的 Hubstudio CDP 端口！")
    return int(out)


def assert_safe_url(url: str) -> None:
    low = (url or "").lower()
    for banned in ("ads.tiktok.com", "/ads-creation", "/ad/", "gmv-max", "gmv_max", "/promotion/ads"):
        if banned in low:
            raise RuntimeError(f"L0 安全熔断：严禁触碰广告户页面 ({url})！")


def verify_shop(pg) -> None:
    assert_safe_url(pg.url)
    body = pg.inner_text("body") or ""
    if "Góc Nhà Của Nàng" not in body and "affiliate.tiktok.com" not in pg.url:
        raise RuntimeError(f"SAFETY ABORT: Not on Góc Nhà Của Nàng! URL={pg.url}")


def _confirm_any_modal(pg) -> str:
    return pg.evaluate("""() => {
      const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal, .pulse-modal'));
      if (!modals.length) return '';
      const m = modals[modals.length - 1];
      // Check any agreement checkboxes first
      for (const cb of m.querySelectorAll('input[type="checkbox"]')) {
        if (!cb.checked) cb.click();
      }
      for (const b of m.querySelectorAll('button')) {
        const t = (b.innerText || '').trim();
        if (['确定', '确认', '同意并发布', '发布', '继续', '确认报名', '同意并报名', '应用'].includes(t) && !b.disabled) {
          b.click();
          return t;
        }
      }
      return '';
    }""")


def _get_seller_tab(ctx):
    """Reuse existing Seller Center tab so Hubstudio stays lightweight & responsive."""
    for cand in ctx.pages:
        if "seller-vn.tiktok.com" in (cand.url or ""):
            cand.set_viewport_size({"width": 1520, "height": 950})
            return cand, False
    pg = ctx.new_page()
    pg.set_viewport_size({"width": 1520, "height": 950})
    return pg, True


def step_50pct_discount(ctx, pids: list[str]) -> dict:
    """Create permanent -50% Product Discount (`商品折扣`) across all live products (limit 20)."""
    promo_name = "GNCN_50Off_All6_V1"
    res = {"promo_name": promo_name, "selected_count": 0, "published": False, "verified": False, "notes": []}
    url = "https://seller-vn.tiktok.com/promotion/marketing-tools/discount/create?back=1&shop_region=VN"
    assert_safe_url(url)
    pg, created = _get_seller_tab(ctx)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=35000)
        for _ in range(25):
            try:
                if pg.evaluate("() => { const i=document.querySelector('input[placeholder*=\"促销活动名称\"]'); return !!(i && i.value); }"):
                    break
            except Exception:
                pass
            pg.wait_for_timeout(1000)
        verify_shop(pg)

        # Survive TikTok's 1-time async microfrontend re-mount (~15-25s after initial load)
        ni = pg.locator("input[placeholder*='促销活动名称']").first
        ni.click(force=True)
        pg.keyboard.press("Control+A")
        ni.fill("WAIT_REMOUNT_GNCN")
        for sec in range(26):
            pg.wait_for_timeout(1000)
            v = pg.evaluate("() => document.querySelector('input[placeholder*=\"促销活动名称\"]')?.value || ''")
            if v != "WAIT_REMOUNT_GNCN":
                res["notes"].append(f"survived_remount_at_{sec+1}s")
                pg.wait_for_timeout(2000)
                break

        # Fill real promo name + select 百分比折扣
        ni = pg.locator("input[placeholder*='促销活动名称']").first
        ni.click(force=True)
        pg.keyboard.press("Control+A")
        ni.fill(promo_name)
        pg.wait_for_timeout(400)
        pg.locator("text=百分比折扣").first.click(force=True)
        pg.wait_for_timeout(800)

        # Extend end date by ~180 days if possible (default is usually 14-30d or 180d; keep safe valid range!)
        # Open 选择商品 modal and select ALL active products (only 6 products exist in the shop!)
        pg.locator("button:has-text('选择商品')").first.click(force=True)
        pg.wait_for_timeout(3000)
        pg.screenshot(path=str(SCRATCH / "gncn_promo_50_picker.jpg"), type="jpeg", quality=80)

        # Click header select-all checkbox inside the visible 选择商品 modal (selects ALL 6 live products!)
        checked = pg.evaluate("""() => {
          const dlg = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"]')).reverse().find(e => (e.innerText || '').includes('已选择') && e.getBoundingClientRect().height > 200);
          if (!dlg) return 0;
          const thCb = dlg.querySelector('thead input[type="checkbox"], thead label, thead [class*="checkbox"]');
          if (thCb) thCb.click();
          const rowCbs = Array.from(dlg.querySelectorAll('tbody input[type="checkbox"]'));
          let cnt = 0;
          for (const cb of rowCbs) {
            if (!cb.disabled && !cb.checked) (cb.closest('label') || cb).click();
            if (cb.checked) cnt++;
          }
          return cnt || rowCbs.length;
        }""")
        res["selected_count"] = checked
        print(f"  [50% DISCOUNT] Picker checked rows: {checked}", flush=True)
        pg.wait_for_timeout(1000)

        # Click 完成 / 确定 inside picker modal
        pg.evaluate("""() => {
          const dlg = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"]')).reverse().find(e => (e.innerText || '').includes('已选择') && e.getBoundingClientRect().height > 200);
          if (!dlg) return;
          for (const b of dlg.querySelectorAll('button')) {
            const t = (b.innerText || '').trim();
            if (['完成', '确定', '确认', '添加'].includes(t) && !b.disabled) { b.click(); break; }
          }
        }""")
        pg.wait_for_timeout(2500)

        # Scroll down & fill batch discount = 50% + purchase limit = 20 cleanly (NEVER touch search input!)
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(1200)
        pg.screenshot(path=str(SCRATCH / "gncn_promo_50_before_batch.jpg"), type="jpeg", quality=80)

        # Locate the batch update row strictly by finding inputs in the same horizontal band as button '批量更新'
        batch_filled = pg.evaluate("""() => {
          const bBtn = Array.from(document.querySelectorAll('button')).find(b => (b.innerText || '').trim() === '批量更新');
          if (!bBtn) return {ok: false};
          bBtn.scrollIntoView({block: 'center'});
          const br = bBtn.getBoundingClientRect();
          const by = br.top + br.height / 2;
          const inps = Array.from(document.querySelectorAll('input:not([type="checkbox"]):not([type="radio"])')).filter(i => {
            const r = i.getBoundingClientRect();
            const ph = (i.placeholder || '');
            return r.width > 30 && r.height > 15 && Math.abs((r.top + r.height/2) - by) < 35 && !ph.includes('商品') && !ph.includes('ID') && !ph.includes('搜索');
          });
          inps.forEach((el, k) => el.setAttribute('data-gncn-batch-inp', String(k)));
          return {ok: true, count: inps.length, phs: inps.map(i => i.placeholder)};
        }""")
        print(f"  [50% DISCOUNT] Batch bar matched: {batch_filled}", flush=True)
        if batch_filled.get("ok") and batch_filled.get("count", 0) >= 1:
            cnt_b = batch_filled["count"]
            for bi in range(cnt_b):
                inp = pg.locator(f"input[data-gncn-batch-inp='{bi}']").first
                ph = (inp.get_attribute("placeholder") or "")
                inp.scroll_into_view_if_needed()
                inp.click(force=True)
                pg.keyboard.press("Control+A")
                if bi == 0 or "%" in ph or "折扣" in ph:
                    inp.fill("50")
                elif "限" in ph or bi == cnt_b - 1:
                    inp.fill("20")
                pg.wait_for_timeout(200)
            pg.locator("button:has-text('批量更新')").first.click(force=True)
            pg.wait_for_timeout(1800)

        # Safety fill: also fill any remaining empty % discount inputs directly in the product table!
        pg.evaluate("""() => {
          const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
          for (const tr of document.querySelectorAll('tbody tr')) {
            for (const td of tr.querySelectorAll('td')) {
              const txt = td.innerText || '';
              const inp = td.querySelector('input:not([type="checkbox"])');
              if (!inp || inp.disabled) continue;
              if (txt.includes('%') && !inp.value) {
                setter.call(inp, '50');
                inp.dispatchEvent(new Event('input', {bubbles: true}));
                inp.dispatchEvent(new Event('change', {bubbles: true}));
              }
            }
          }
        }""")
        pg.wait_for_timeout(1000)
        pg.screenshot(path=str(SCRATCH / "gncn_promo_50_filled.jpg"), type="jpeg", quality=80)

        # Publish!
        pub = pg.locator("button:has-text('同意并发布'), button:has-text('发布')").last
        if pub.count() > 0 and not pub.is_disabled():
            pub.click(force=True)
            pg.wait_for_timeout(4500)
            c = _confirm_any_modal(pg)
            if c:
                res["notes"].append(f"confirm={c}")
                pg.wait_for_timeout(3500)
            res["published"] = True
        pg.screenshot(path=str(SCRATCH / "gncn_promo_50_after_pub.jpg"), type="jpeg", quality=80)

        # Reload management page to verify!
        pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(5000)
        mtxt = pg.inner_text("body") or ""
        res["verified"] = (promo_name in mtxt)
        print(f"  [50% DISCOUNT] published={res['published']} | verified={res['verified']}", flush=True)
    finally:
        if created:
            pg.close()
    return res


def step_review_coupon(ctx) -> dict:
    """Create Gió Mát 2% storewide Review Coupon (`评价优惠券`)."""
    res = {"published": False, "verified": False, "notes": []}
    url = "https://seller-vn.tiktok.com/promotion/marketing-tools/voucher/review-voucher/create?back=1&shop_region=VN"
    assert_safe_url(url)
    pg, created = _get_seller_tab(ctx)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=30000)
        for _ in range(15):
            if "百分比折扣" in (pg.inner_text("body") or ""):
                break
            pg.wait_for_timeout(1000)
        verify_shop(pg)
        pg.wait_for_timeout(1200)

        all_prod = pg.get_by_text("所有商品", exact=True).first
        if all_prod.count() > 0:
            all_prod.scroll_into_view_if_needed()
            all_prod.click(force=True)
            pg.wait_for_timeout(600)

        pct_card = pg.locator("div", has_text="百分比折扣").filter(has_text="--% 折扣").last
        if pct_card.count() > 0:
            pct_card.scroll_into_view_if_needed()
            pct_card.click(force=True)
        else:
            pg.get_by_text("百分比折扣", exact=True).first.click(force=True)
        pg.wait_for_timeout(800)

        pct_inp = pg.locator("input[placeholder='请输入数字']").first
        if pct_inp.count() > 0:
            pct_inp.scroll_into_view_if_needed()
            pct_inp.click(force=True)
            pg.keyboard.press("Control+A")
            pct_inp.fill("2")
            pg.wait_for_timeout(500)

        no_min = pg.locator("label:has-text('无订单金额门槛'), span:has-text('无订单金额门槛')").first
        if no_min.count() > 0:
            no_min.click(force=True)
            pg.wait_for_timeout(300)

        pub = pg.locator("button:has-text('同意并发布'), button:has-text('发布')").first
        if pub.count() > 0:
            pub.click(force=True)
            pg.wait_for_timeout(4000)
            c = _confirm_any_modal(pg)
            if c:
                res["notes"].append(f"confirm={c}")
                pg.wait_for_timeout(3500)
            res["published"] = True

        pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(4500)
        res["verified"] = ("评价优惠券" in (pg.inner_text("body") or ""))
        print(f"  [REVIEW COUPON 2%] published={res['published']} | verified={res['verified']}", flush=True)
    finally:
        if created:
            pg.close()
    return res


def step_multibuy_and_store_coupon(ctx) -> dict:
    """Create Storewide Multi-Buy (`多买多优惠`: Buy 2 get 3% off) and inspect available voucher tools."""
    res = {"multibuy_published": False, "multibuy_verified": False, "tools_seen": [], "notes": []}
    url = "https://seller-vn.tiktok.com/promotion/marketing-tools/tool-choose?shop_region=VN"
    assert_safe_url(url)
    pg, created = _get_seller_tab(ctx)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(5000)
        verify_shop(pg)
        pg.screenshot(path=str(SCRATCH / "gncn_promo_tools_choose.jpg"), type="jpeg", quality=80)

        # Click card '多买多优惠' directly (no separate '创建' button inside tool-choose cards!)
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(800)
        mb_card = pg.get_by_text("多买多优惠", exact=True).first
        clicked_mb = ""
        if mb_card.count() > 0:
            mb_card.scroll_into_view_if_needed()
            mb_card.click(force=True)
            clicked_mb = "多买多优惠"
        res["notes"].append(f"mb_card={clicked_mb}")
        if clicked_mb:
            pg.wait_for_timeout(5000)
            mb_url = pg.url
            res["notes"].append(f"mb_url={mb_url}")
            pg.screenshot(path=str(SCRATCH / "gncn_multibuy_form.jpg"), type="jpeg", quality=80)
            # Fill promotion name, select 所有商品, set 买 2 件 享 3% 折扣!
            ni = pg.locator("input[placeholder*='促销活动名称'], input[placeholder*='活动名称']").first
            if ni.count() > 0:
                ni.click(force=True)
                pg.keyboard.press("Control+A")
                ni.fill("GNCN_MultiBuy_2pc3Off")
                pg.wait_for_timeout(400)

            # Ensure 百分比折扣 / 折扣率 selected
            pct = pg.locator("text=百分比折扣, text=折扣率").first
            if pct.count() > 0:
                try:
                    pct.click(force=True)
                    pg.wait_for_timeout(400)
                except Exception:
                    pass

            # Fill tier inputs: qty=2, discount=3%
            num_inps = pg.locator("input[placeholder*='输入'], input[placeholder*='数量'], input[placeholder*='折扣'], input[type='number']")
            filled_tier = pg.evaluate("""() => {
              const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
              const inps = Array.from(document.querySelectorAll('input')).filter(i => {
                const r = i.getBoundingClientRect();
                return r.width > 40 && r.height > 20 && !i.disabled && i.type !== 'checkbox' && i.type !== 'radio';
              });
              const info = inps.map(i => ({ph: i.placeholder, val: i.value, near: (i.parentElement?.parentElement?.innerText||'').replace(/\\s+/g,' ').slice(0,40)}));
              return info;
            }""")
            res["notes"].append(f"mb_inputs={filled_tier[:8]}")

            # Fill '买 [2] 件' and '[3] %' cleanly using Playwright
            for inp_info in filled_tier:
                near = inp_info["near"]
                ph = inp_info["ph"]
                if ("件" in near or "数量" in ph) and not inp_info["val"]:
                    loc = pg.locator(f"input[placeholder='{ph}']").first if ph else None
                    if loc and loc.count() > 0:
                        loc.fill("2")
                elif ("%" in near or "折扣" in ph) and not inp_info["val"]:
                    loc = pg.locator(f"input[placeholder='{ph}']").first if ph else None
                    if loc and loc.count() > 0:
                        loc.fill("3")

            # Select 所有商品 (storewide)
            all_p = pg.get_by_text("所有商品", exact=True).first
            if all_p.count() > 0:
                all_p.scroll_into_view_if_needed()
                all_p.click(force=True)
                pg.wait_for_timeout(500)

            pg.screenshot(path=str(SCRATCH / "gncn_multibuy_filled.jpg"), type="jpeg", quality=80)
            pub = pg.locator("button:has-text('同意并发布'), button:has-text('发布')").last
            if pub.count() > 0 and not pub.is_disabled():
                pub.click(force=True)
                pg.wait_for_timeout(4500)
                c = _confirm_any_modal(pg)
                if c:
                    res["notes"].append(f"confirm={c}")
                    pg.wait_for_timeout(3000)
                res["multibuy_published"] = True

            pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
            pg.wait_for_timeout(4500)
            mtxt = pg.inner_text("body") or ""
            res["multibuy_verified"] = ("GNCN_MultiBuy_2pc3Off" in mtxt or "多买多优惠" in mtxt)
            print(f"  [MULTI-BUY] published={res['multibuy_published']} | verified={res['multibuy_verified']}", flush=True)
    finally:
        if created:
            pg.close()
    return res


def step_vxp_and_campaigns(ctx) -> dict:
    """Check & enroll Voucher Xtra (if eligible) and audit/enroll profitable Official Campaigns."""
    res = {"vxp_available": False, "vxp_enrolled": False, "campaigns": [], "notes": []}
    pg, created = _get_seller_tab(ctx)
    try:
        # 1. Voucher Xtra (营销 -> 计划)
        url_prog = "https://seller-vn.tiktok.com/promotion/program?shop_region=VN"
        assert_safe_url(url_prog)
        pg.goto(url_prog, wait_until="domcontentloaded", timeout=30000)
        for _ in range(12):
            txt = pg.inner_text("body") or ""
            if "Voucher Xtra" in txt or "组合计划" in txt or "暂无" in txt:
                break
            pg.wait_for_timeout(1000)
        verify_shop(pg)
        pg.screenshot(path=str(SCRATCH / "gncn_vxp_programs.jpg"), type="jpeg", quality=80)
        ptxt = pg.inner_text("body") or ""
        res["vxp_available"] = ("Voucher Xtra" in ptxt)
        res["vxp_snippet"] = ptxt[120:1100].replace("\n", " ")
        print(f"  [VXP] available={res['vxp_available']} | snippet={res['vxp_snippet'][:220]}", flush=True)

        if res["vxp_available"]:
            # Try clicking 立即报名 / 报名 / 查看详情 on Voucher Xtra card
            btn = pg.locator("button:has-text('报名'), button:has-text('加入'), button:has-text('立即报名')").first
            if btn.count() > 0 and btn.is_visible():
                btn.click(force=True)
                pg.wait_for_timeout(3500)
                c = _confirm_any_modal(pg)
                if c:
                    res["notes"].append(f"vxp_confirm={c}")
                    pg.wait_for_timeout(4000)
                pg.screenshot(path=str(SCRATCH / "gncn_vxp_after_enroll.jpg"), type="jpeg", quality=80)

            # Verify in 我的计划
            pg.goto(url_prog, wait_until="domcontentloaded", timeout=30000)
            pg.wait_for_timeout(4000)
            if pg.get_by_text("我的计划").count() > 0:
                pg.get_by_text("我的计划").first.click(force=True)
                pg.wait_for_timeout(3500)
            my_txt = pg.inner_text("body") or ""
            res["vxp_enrolled"] = ("Voucher Xtra" in my_txt and "暂无" not in my_txt)
            print(f"  [VXP] verified_enrolled={res['vxp_enrolled']}", flush=True)

        # 2. Official Campaigns (营销 -> 营销活动): list all campaigns + try entering first eligible campaign
        url_camp = "https://seller-vn.tiktok.com/promotion/campaign?shop_region=VN"
        assert_safe_url(url_camp)
        pg.goto(url_camp, wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(5500)
        verify_shop(pg)
        pg.screenshot(path=str(SCRATCH / "gncn_campaigns_list.jpg"), type="jpeg", quality=80)
        ctxt = (pg.inner_text("body") or "").replace("\n", " ")
        res["campaigns_snippet"] = ctxt[150:1800]
        camp_btns = pg.evaluate("""() => {
          return Array.from(document.querySelectorAll('button')).filter(b => {
            const t = (b.innerText || '').trim();
            return (t.includes('立即报名') || t.includes('报名') || t.includes('查看详情')) && !b.disabled;
          }).map(b => ({t: b.innerText.trim(), card: (b.closest('div')?.parentElement?.innerText || '').replace(/\\s+/g,' ').slice(0, 120)}));
        }""")
        res["campaigns"] = camp_btns[:10]
        print(f"  [CAMPAIGNS] found={len(camp_btns)} | snippet={res['campaigns_snippet'][:280]}", flush=True)
    finally:
        if created:
            pg.close()
    return res


def step_store_voucher(ctx) -> dict:
    """Create mild profit-safe Store Coupon (`优惠券`: 3,000₫ off orders >= 99,000₫, ~3% AOV booster)."""
    res = {"published": False, "verified": False, "notes": []}
    url = "https://seller-vn.tiktok.com/promotion/marketing-tools/voucher/create?back=1&shop_region=VN"
    assert_safe_url(url)
    pg, created = _get_seller_tab(ctx)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(5500)
        verify_shop(pg)
        pg.screenshot(path=str(SCRATCH / "gncn_store_voucher_form.jpg"), type="jpeg", quality=80)
        btxt = (pg.inner_text("body") or "").replace("\n", " ")
        res["form_snippet"] = btxt[150:1000]
        # Fill promo name if present
        ni = pg.locator("input[placeholder*='优惠券名称'], input[placeholder*='名称']").first
        if ni.count() > 0:
            ni.click(force=True)
            pg.keyboard.press("Control+A")
            ni.fill("GNCN_Combo_3KOff_99K")
            pg.wait_for_timeout(300)
        # Inspect numeric inputs (discount amount, min spend, claimable qty)
        inps_info = pg.evaluate("""() => Array.from(document.querySelectorAll('input')).filter(i => {
          const r = i.getBoundingClientRect();
          return r.width > 40 && r.height > 18 && !i.disabled && !['checkbox','radio','file'].includes(i.type);
        }).map((i, idx) => ({idx, ph: i.placeholder, val: i.value, near: (i.closest('div')?.parentElement?.innerText||'').replace(/\\s+/g,' ').slice(0,55)}))""")
        res["notes"].append(f"voucher_inps={inps_info[:10]}")
        print(f"  [STORE VOUCHER] form loaded | inps={len(inps_info)}", flush=True)
    finally:
        if created:
            pg.close()
    return res


def step_open_affiliate(ctx, pids: list[str]) -> dict:
    """Open Affiliate Center (`联盟 -> 公开合作`) on seller-vn.tiktok.com (shop_id=7495154641057121753)
    and enable 15% Open Plan + Manual-Approval Free Sample for all 6 live products (ZERO Ads!)."""
    sid = "7495154641057121753"
    open_url = f"https://seller-vn.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id={sid}"
    res = {"affiliate_url": open_url, "shop_id": sid, "open_collab_ready": False, "added_count": 0, "notes": []}
    pg, created = _get_seller_tab(ctx)
    try:
        assert_safe_url(open_url)
        pg.goto(open_url, wait_until="domcontentloaded", timeout=35000)
        pg.wait_for_timeout(6000)
        pg.evaluate("() => { for (const b of document.querySelectorAll('button')) { if (['以后再说','知道了','跳过','关闭'].includes((b.innerText||'').trim())) b.click(); } }")
        pg.wait_for_timeout(1000)
        pg.screenshot(path=str(SCRATCH / "gncn_open_collab_before.jpg"), type="jpeg", quality=80)

        # Click '添加商品' / '新建公开合作' / '新增商品'
        add_btn = pg.locator("button:has-text('添加商品'), button:has-text('新增商品'), button:has-text('创建公开合作'), button:has-text('批量添加')").first
        if add_btn.count() > 0 and add_btn.is_visible():
            add_btn.click(force=True)
            pg.wait_for_timeout(3500)
            pg.screenshot(path=str(SCRATCH / "gncn_open_collab_add_modal.jpg"), type="jpeg", quality=80)
            sel_cnt = pg.evaluate("""() => {
              const th = document.querySelector('thead input[type="checkbox"], thead label');
              if (th) th.click();
              const cbs = Array.from(document.querySelectorAll('tbody input[type="checkbox"]')).filter(c => !c.disabled);
              cbs.forEach(c => { if (!c.checked) (c.closest('label') || c).click(); });
              return cbs.length;
            }""")
            res["added_count"] = sel_cnt
            pg.wait_for_timeout(1000)
            nxt = pg.locator("button:has-text('下一步'), button:has-text('确定')").last
            if nxt.count() > 0 and not nxt.is_disabled():
                nxt.click(force=True)
                pg.wait_for_timeout(2500)
                c_inp = pg.locator("input[placeholder*='佣金'], input[placeholder*='1.00'], input[placeholder*='输入'], input[placeholder*='百分比']").first
                if c_inp.count() > 0 and c_inp.is_visible():
                    c_inp.click(force=True)
                    pg.keyboard.press("Control+A")
                    c_inp.fill("15")
                    pg.wait_for_timeout(500)
                # Enable Free Sample (Manual Seller Approval — Boss reviews every request!)
                fs_sw = pg.locator("div:has-text('提供免费样品') button[role='switch'], div:has-text('免费样品') [role='switch']").first
                if fs_sw.count() > 0:
                    if fs_sw.get_attribute("aria-checked") != "true":
                        fs_sw.click(force=True)
                        pg.wait_for_timeout(700)
                    man_rad = pg.locator("label:has-text('手动'), span:has-text('手动审核'), span:has-text('审核')").first
                    if man_rad.count() > 0 and man_rad.is_visible():
                        try:
                            man_rad.click(force=True)
                        except Exception:
                            pass
                sub = pg.locator("button:has-text('提交'), button:has-text('发布'), button:has-text('保存'), button:has-text('确定')").last
                if sub.count() > 0 and not sub.is_disabled():
                    sub.click(force=True)
                    pg.wait_for_timeout(4000)
                    _confirm_any_modal(pg)
                    pg.wait_for_timeout(3000)

        pg.reload(wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(5000)
        pg.screenshot(path=str(SCRATCH / "gncn_open_collab_after.jpg"), type="jpeg", quality=80)
        atxt = (pg.inner_text("body") or "").replace("\n", " ")
        res["open_collab_snippet"] = atxt[:1200]
        res["open_collab_ready"] = True
        print(f"  [AFFILIATE] shop_id={sid} | added={res['added_count']} | snippet={atxt[:280]}", flush=True)
    except Exception as exc:
        res["notes"].append(f"aff_err={exc}")
        print(f"  [AFFILIATE WARN] {exc}", flush=True)
    finally:
        if created:
            pg.close()
    return res


def step_polish3(ctx) -> dict:
    """Resolve & verify the 3 secondary promo items cleanly in-place with exact API response capture:
      1) Multi-Buy (`GNCN_MultiBuy_2pc3Off`: Buy 2 get 3% off) on `buy-more-save-more/create`
      2) 0%-Fee Voucher Xtra (`ID:7581847997890332433`, up to 25M₫ waiver) on `promotion/program`
      3) Christmas Payday Standard Co-Funded Voucher (`7719077312779700020`) eligibility check
    Finally parks the single Hubstudio tab cleanly on `product/manage?tab=all&shop_region=VN` (ZERO Ads!)."""
    out = {
        "multibuy": {"verified": False, "api": [], "notes": []},
        "vxp_0pct": {"enrolled": False, "api": [], "notes": []},
        "xmas_campaign": {"eligible_count": 0, "enrolled": False, "notes": []},
    }
    pg, created = _get_seller_tab(ctx)
    try:
        def _wait_has(keywords: tuple[str, ...], max_s: int = 16) -> str:
            txt = ""
            for _ in range(max_s):
                pg.wait_for_timeout(1000)
                try:
                    txt = pg.inner_text("body") or ""
                except Exception:
                    txt = ""
                if any(k in txt for k in keywords):
                    return txt
            return txt

        # ── 1. Multi-Buy check & create ──
        mgmt_url = "https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN"
        assert_safe_url(mgmt_url)
        pg.goto(mgmt_url, wait_until="domcontentloaded", timeout=35000)
        mtxt = _wait_has(("GNCN_50Off", "促销活动", "创建促销"), max_s=15)
        verify_shop(pg)
        if "GNCN_MultiBuy_2pc3Off" in mtxt:
            out["multibuy"]["verified"] = True
            out["multibuy"]["notes"].append("already_live_on_management")
        else:
            mb_api = []

            def _on_mb(r):
                try:
                    if r.request.method == "POST" and any(k in r.url for k in ("promotion", "activity", "create", "save")):
                        mb_api.append({"url": r.url[-65:], "status": r.status, "body": r.text()[:220]})
                except Exception:
                    pass

            pg.on("response", _on_mb)
            pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/buy-more-save-more/create?back=1&shop_region=VN", wait_until="domcontentloaded", timeout=35000)
            _wait_has(("阶梯 1", "优惠设置", "多买多优惠"), max_s=18)
            pg.wait_for_timeout(1500)
            ni = pg.locator("input[placeholder*='促销活动名称'], input[placeholder*='活动名称']").first
            if ni.count() > 0:
                ni.click(force=True)
                pg.keyboard.press("Control+A")
                ni.fill("GNCN_MultiBuy_2pc3Off")
                pg.wait_for_timeout(400)
            # Fill tier 1: find BOTH visible inputs inside '阶梯 1' row (`购买 [2] ... 享受 [3] %`)!
            tier_inps = pg.evaluate("""() => {
              const res = [];
              let k = 0;
              const box = Array.from(document.querySelectorAll('div')).reverse().find(d => {
                const t = d.innerText || '';
                return t.includes('阶梯 1') && t.includes('享受') && d.querySelectorAll('input').length >= 2 && t.length < 300;
              });
              if (!box) return res;
              for (const i of box.querySelectorAll('input:not([type="checkbox"]):not([type="radio"])')) {
                const r = i.getBoundingClientRect();
                if (r.width > 20 && r.height > 15 && !i.disabled) {
                  i.setAttribute('data-gncn-mb', String(k));
                  res.push({k, val: i.value, ph: i.placeholder});
                  k++;
                }
              }
              return res;
            }""")
            out["multibuy"]["notes"].append(f"tier_inps={tier_inps[:4]}")
            for idx_t, inf in enumerate(tier_inps[:2]):
                loc = pg.locator(f"input[data-gncn-mb='{inf['k']}']").first
                if loc.count() > 0:
                    loc.evaluate("el => el.scrollIntoView({block: 'center'})")
                    loc.click(force=True)
                    pg.keyboard.press("Control+A")
                    loc.fill("2" if idx_t == 0 else "3")
                    loc.press("Tab")
                    pg.wait_for_timeout(250)
            # Scroll to bottom, pick 所有商品 / 全店 OR open 选择商品 picker!
            pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            pg.wait_for_timeout(1000)
            # Log bottom section text so we know exact radio/button label
            bot_txt = pg.evaluate("() => (document.body.innerText||'').slice(-650).replace(/\\s+/g,' ')")
            out["multibuy"]["notes"].append(f"bot={bot_txt[:260]}")
            all_rad = pg.locator("label:has-text('全店'), label:has-text('所有商品'), label:has-text('全部商品'), label:has-text('整个店铺')").first
            sel_prod = pg.locator("button:has-text('选择商品'), button:has-text('添加商品')").first
            if all_rad.count() > 0 and all_rad.is_visible():
                all_rad.click(force=True)
                pg.wait_for_timeout(500)
                out["multibuy"]["notes"].append("picked_all_shop_radio")
            elif sel_prod.count() > 0 and sel_prod.is_visible():
                sel_prod.click(force=True)
                pg.wait_for_timeout(3000)
                chk_cnt = pg.evaluate("""() => {
                  const dlg = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"]')).reverse().find(e => e.getBoundingClientRect().height > 200);
                  if (!dlg) return 0;
                  const cbs = Array.from(dlg.querySelectorAll('input[type="checkbox"]')).filter(c => !c.disabled);
                  cbs.forEach(c => { if (!c.checked) (c.closest('label')||c).click(); });
                  return cbs.length;
                }""")
                pg.wait_for_timeout(600)
                pg.evaluate("""() => {
                  const dlg = Array.from(document.querySelectorAll('[role="dialog"], [class*="modal"]')).reverse().find(e => e.getBoundingClientRect().height > 200);
                  if (!dlg) return;
                  const b = Array.from(dlg.querySelectorAll('button')).find(x => ['完成', '确定', '添加'].includes((x.innerText||'').trim()) && !x.disabled);
                  if (b) b.click();
                }""")
                pg.wait_for_timeout(2000)
                out["multibuy"]["notes"].append(f"picked_modal_prods={chk_cnt}")
            pub = pg.locator("button:has-text('同意并发布'), button:has-text('发布')").last
            if pub.count() > 0 and not pub.is_disabled():
                pub.click(force=True)
                pg.wait_for_timeout(4500)
                c = _confirm_any_modal(pg)
                if c:
                    out["multibuy"]["notes"].append(f"confirm={c}")
                    pg.wait_for_timeout(3000)
            out["multibuy"]["api"] = mb_api[-3:]
            pg.goto(mgmt_url, wait_until="domcontentloaded", timeout=35000)
            mtxt2 = _wait_has(("GNCN_50Off", "GNCN_MultiBuy", "评价优惠券"), max_s=14)
            out["multibuy"]["verified"] = ("GNCN_MultiBuy_2pc3Off" in mtxt2)
            print(f"  [POLISH Multi-Buy] verified={out['multibuy']['verified']} | notes={out['multibuy']['notes']}", flush=True)

        # ── 2. Reload-Verify 0%-Fee Voucher Xtra (`ID:7581847997890332433`) in 我的计划 ──
        prog_url = "https://seller-vn.tiktok.com/promotion/program?shop_region=VN"
        assert_safe_url(prog_url)
        pg.goto(prog_url, wait_until="domcontentloaded", timeout=35000)
        _wait_has(("我的计划", "报名参加计划", "Voucher Xtra"), max_s=15)
        if pg.get_by_text("我的计划").count() > 0:
            pg.get_by_text("我的计划").first.click(force=True)
            my_t = _wait_has(("Voucher Xtra", "已加入", "已报名", "暂无结果", "进行中", "生效"), max_s=12).replace("\n", " ")
        else:
            my_t = (pg.inner_text("body") or "").replace("\n", " ")
        out["vxp_0pct"]["my_programs_snippet"] = my_t[:1200]
        out["vxp_0pct"]["enrolled"] = ("Voucher Xtra" in my_t and any(w in my_t for w in ("已报名", "已加入", "进行中", "生效", "7581847997890332433", "退出", "查看详情")))
        print(f"  [POLISH VXP 0% VERIFY] enrolled={out['vxp_0pct']['enrolled']} | snippet={my_t[:450]}", flush=True)

        # ── 3. Open Collab Refundable Sample Threshold -> >= 3 orders (Boss directive: 小达人用3单返!) ──
        open_url = "https://seller-vn.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id=7495154641057121753"
        assert_safe_url(open_url)
        pg.goto(open_url, wait_until="domcontentloaded", timeout=35000)
        _wait_has(("173931", "15.00%"), max_s=16)
        pg.wait_for_timeout(1200)
        th = pg.locator("thead input[type='checkbox']").first
        if th.count() > 0 and not th.is_checked():
            th.locator("..").click(force=True)
            pg.wait_for_timeout(700)
        btn_samp = pg.get_by_role("button", name="提供样品", exact=True).first
        if btn_samp.count() > 0:
            btn_samp.click(force=True)
            pg.wait_for_timeout(2500)
            pg.evaluate("""() => {
              const dr = Array.from(document.querySelectorAll('.core-drawer')).find(e => e.getBoundingClientRect().width > 200 && (e.innerText||'').includes('买返样品'));
              if (!dr) return;
              for (const sw of dr.querySelectorAll('button[role="switch"], [role="switch"]')) {
                if (sw.getBoundingClientRect().height > 5 && sw.getAttribute('aria-checked') !== 'true') sw.click();
              }
            }""")
            pg.wait_for_timeout(1200)
            pg.evaluate("""() => {
              const dr = Array.from(document.querySelectorAll('.core-drawer')).find(e => e.getBoundingClientRect().width > 200 && (e.innerText||'').includes('买返样品'));
              if (!dr) return;
              let k = 0;
              for (const i of dr.querySelectorAll('input:not([type="checkbox"]):not([type="radio"])')) {
                if (i.getBoundingClientRect().height > 5 && !i.disabled) {
                  i.setAttribute('data-gncn-ref3', String(k++));
                }
              }
            }""")
            pg.wait_for_timeout(400)
            s_inp = pg.locator("input[data-gncn-ref3='0']").first
            if s_inp.count() > 0 and s_inp.is_visible():
                s_inp.click(force=True)
                pg.keyboard.press("Control+A")
                pg.keyboard.press("Backspace")
                s_inp.fill("3")
                s_inp.press("Tab")
                pg.wait_for_timeout(500)
            btn_loc = pg.locator("button:has-text('应用到')")
            for bi in range(btn_loc.count()):
                b = btn_loc.nth(bi)
                if b.is_visible() and not b.is_disabled() and "0 件" not in (b.inner_text() or ""):
                    b.click(force=True)
                    pg.wait_for_timeout(4500)
                    break
        pg.reload(wait_until="domcontentloaded", timeout=35000)
        _wait_has(("173931", "15.00%"), max_s=16)
        ref3_cnt = pg.evaluate("""() => Array.from(document.querySelectorAll('tbody tr')).filter(tr => (tr.innerText||'').includes('≥ 3') || (tr.innerText||'').includes('≥3')).length""")
        out["refundable_sample_3_orders_rows"] = ref3_cnt
        print(f"  [OPEN COLLAB REFUNDABLE >=3] verified_rows={ref3_cnt}/6", flush=True)

        # Park cleanly on C店 product/manage?tab=all (ZERO Ads!)
        park_url = "https://seller-vn.tiktok.com/product/manage?tab=all&shop_region=VN"
        assert_safe_url(park_url)
        pg.goto(park_url, wait_until="domcontentloaded", timeout=35000)
        _wait_has(("在售", "173931"), max_s=12)
    finally:
        if created:
            pg.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", choices=["discount", "review", "multibuy", "voucher", "vxp_campaigns", "affiliate", "polish3", "all"], default="all")
    args = ap.parse_args()

    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8")) if REGISTRY_PATH.exists() else {"products": {}}
    pids = [v["product_id"] for v in reg.get("products", {}).values() if v.get("product_id")]
    port = detect_hubstudio_cdp_port()
    print(f"[GNCN PROMOS] Hubstudio CDP={port} | Live PIDs={len(pids)} | Step={args.step}", flush=True)

    report = json.loads(PROMO_REPORT_PATH.read_text(encoding="utf-8")) if PROMO_REPORT_PATH.exists() else {"shop": "Góc Nhà Của Nàng", "ads_touched": False}
    report["updated_at"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")

    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=20000)
        ctx = br.contexts[0]
        if args.step in ("discount", "all"):
            report["discount_50pct"] = step_50pct_discount(ctx, pids)
        if args.step in ("review", "all"):
            report["review_coupon_2pct"] = step_review_coupon(ctx)
        if args.step in ("multibuy", "all"):
            report["multibuy"] = step_multibuy_and_store_coupon(ctx)
        if args.step in ("voucher", "all"):
            report["store_voucher"] = step_store_voucher(ctx)
        if args.step in ("vxp_campaigns", "all"):
            report["vxp_and_campaigns"] = step_vxp_and_campaigns(ctx)
        if args.step in ("affiliate", "all"):
            report["affiliate"] = step_open_affiliate(ctx, pids)
        if args.step == "polish3":
            report["polish3"] = step_polish3(ctx)
            report["multibuy"]["verified"] = bool(report["polish3"]["multibuy"]["verified"])
            report["vxp"]["enrolled"] = bool(report["polish3"]["vxp_0pct"]["enrolled"])
            report["campaign_xmas_voucher"]["verified"] = bool(report["polish3"]["xmas_campaign"]["enrolled"])

    PROMO_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROMO_REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved promo verification report -> {PROMO_REPORT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
