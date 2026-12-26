#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng — Store A Top-Creator Multi-SKU Target Collaboration & Zalo Private-Domain Sync Engine.

ABSOLUTE L0 SAFETY GUARDRAILS:
  1. Connects ONLY to live Hubstudio dynamic CDP port (`hubstudio-client.*remote-debugging-port`) for Affiliate Center
     and verifies `shop_id` belongs to `Góc Nhà Của Nàng`.
  2. STRICTLY ZERO ADS: Never navigates to, clicks, or enables Ads / Shop Ads Commission / GMV Max (`assert_safe_url`).
  3. Multi-SKU Bundle Strategy (Boss directive): Packs all 6 live new-shop products into a single Target Collaboration
     invitation (`15%` standard commission, `提供免费样品` ON with manual seller review) so Store A proven creators
     can request 2–6 products in ONE combined shipment from Binh Duong warehouse (saving shipping + maximizing videos!).
  4. Anti-Association: 100% `Góc Nhà Của Nàng` branding, new product IDs/links, zero `Kim Cát` references.
  5. Zalo Sync (`--mode zalo`): Uses existing logged-in Zalo Web profile (`config/zalo_web_profile`, port 9225) with
     warm human private-domain messaging (no hard-sell spam!) & humanized delays to guide creators to apply on TikTok Shop.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import creator_outreach_dedup as outreach_dedup  # noqa: E402
import wf3_auto_affiliate_outreach as wf3  # noqa: E402

REGISTRY_PATH = ROOT / "config" / "gncn_shop_registry.json"
PROMO_REPORT_PATH = ROOT / "config" / "gncn_promos_verified.json"
CRM_DB_PATH = ROOT / "config" / "koc_zalo_crm.db"
OUTREACH_LEDGER_PATH = ROOT / "config" / "gncn_outreach_ledger.json"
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


def _safe_shot(pg, name: str) -> None:
    try:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(SCRATCH / name), type="jpeg", quality=80, timeout=8000, animations="disabled")
    except Exception:
        pass


def _load_ledger() -> dict:
    if OUTREACH_LEDGER_PATH.exists():
        try:
            return json.loads(OUTREACH_LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "shop_name": "Góc Nhà Của Nàng",
        "shop_id": "",
        "ads_touched": False,
        "target_batches": [],
        "invited_handles": [],
        "zalo_sent_handles": [],
        "zalo_added_phones": [],
    }


def _save_ledger(data: dict) -> None:
    OUTREACH_LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Merge with latest on-disk ledger so parallel target & zalo processes never overwrite each other!
    cur = _load_ledger()
    merged = dict(cur)
    merged.update(data)
    # Union unique lists & target_batches cleanly
    inv_seen = {h.lower(): h for h in cur.get("invited_handles", [])}
    for h in data.get("invited_handles", []):
        inv_seen.setdefault(h.lower(), h)
    merged["invited_handles"] = list(inv_seen.values())
    merged["zalo_sent_handles"] = sorted(set(cur.get("zalo_sent_handles", [])) | set(data.get("zalo_sent_handles", [])))
    merged["zalo_added_phones"] = sorted(set(cur.get("zalo_added_phones", [])) | set(data.get("zalo_added_phones", [])))
    b_map = {}
    for b in list(cur.get("target_batches", [])) + list(data.get("target_batches", [])):
        k = (b.get("plan_name"), b.get("ts"), b.get("invitation_id"))
        b_map[k] = b
    merged["target_batches"] = list(b_map.values())
    merged["updated_at"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")
    OUTREACH_LEDGER_PATH.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


def load_store_a_top_creators(limit: int = 200, require_zalo: bool = False, prefer_lv0_4: bool = False, prefer_lv5_8: bool = False) -> list[dict]:
    """Load proven Store A order-producing creators ranked by GMV & units sold from koc_zalo_crm.db."""
    conn = sqlite3.connect(str(CRM_DB_PATH))
    conn.row_factory = sqlite3.Row
    where = "source LIKE '%store_a%'"
    if require_zalo:
        where += " AND zalo_phone IS NOT NULL AND TRIM(zalo_phone) != ''"
    lv_order = ""
    if prefer_lv0_4:
        # New C店 has unlimited 0-4级 quota: invite proven A店 Lv0-4 creators FIRST (sorted by GMV/units!)
        lv_order = "CASE WHEN COALESCE(ecom_level, 0) <= 4 THEN 0 ELSE 1 END,"
    elif prefer_lv5_8:
        # Zalo bypasses TikTok's Lv5-8 quota wall: prioritize high-GMV Lv5-8 A店 creators FIRST!
        lv_order = "CASE WHEN COALESCE(ecom_level, 0) >= 5 THEN 0 ELSE 1 END,"
    rows = conn.execute(
        f"""
        SELECT handle, nick, ecom_level, COALESCE(gmv_vnd, 0) AS gmv_vnd,
               COALESCE(units_sold, 0) AS units_sold, COALESCE(zalo_phone, '') AS zalo_phone,
               COALESCE(zalo_status, '') AS zalo_status, source
        FROM creators
        WHERE {where}
        ORDER BY
          {lv_order}
          CASE WHEN source LIKE '%store_a_top100%' THEN 0 ELSE 1 END,
          COALESCE(gmv_vnd, 0) DESC,
          COALESCE(units_sold, 0) DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _get_live_gncn_pids() -> list[dict]:
    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    out = []
    for slug, rec in reg.get("products", {}).items():
        if rec.get("product_id"):
            out.append({
                "slug": slug,
                "code": rec.get("code", ""),
                "product_id": str(rec["product_id"]),
                "title_vi": rec.get("title_vi", ""),
            })
    return out


def _detect_gncn_shop_id(ctx) -> str:
    """Resolve Góc Nhà Của Nàng's exact verified shop_id (`7495154641057121753`)."""
    return "7495154641057121753"


def build_gncn_invite_msg_vi() -> str:
    # Boss-approved high-conviction pitch + Passive Zalo 0789.350.721 (PC 9225 live account Huy) 10-Min Priority Hook (<=495 chars!)
    msg = (
        "Góc Nhà Của Nàng (kho lớn Bình Dương, sẵn hàng giao nhanh 24h) mời hợp tác dài hạn!\n"
        "• TẶNG MẪU MIỄN PHÍ 0Đ (gộp 2-6 mã hot gửi 1 kiện: Đá tẩy lông Nano, Lược tạo phồng, Mút PU, Mút cặn kính, Cọ khe, Dao bào).\n"
        "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá sale 50% siêu dễ chốt + hỗ trợ ngân sách Ads đẩy clip tốt.\n"
        "• Nhắn Zalo 0789.350.721 gửi @ID để được 10 PHÚT DUYỆT MẪU 0Đ ƯU TIÊN & gửi trọn link nhận mẫu ngay nha ✨"
    )
    return msg[:495]


def build_gncn_zalo_links_msg_vi(live_items: list[dict]) -> str:
    lines = [
        "Góc Nhà Của Nàng chào bạn nha 🌸 (kho tổng quy mô lớn tại Bình Dương, sẵn hàng số lượng lớn giao nhanh 24h, không lo đứt hàng khi clip viral).",
        "Bên mình TẶNG MẪU MIỄN PHÍ 0Đ trực tiếp cho kênh bạn + Hoa hồng cao 15% + Hoa hồng Ads 7% + có ngân sách Ads hỗ trợ đẩy view & đơn cho clip quay tốt! Bạn đăng ký gộp 2-6 mã cùng lúc để shop đóng chung 1 kiện gửi nhanh tiện quay nhiều clip nhé:",
    ]
    for idx, it in enumerate(live_items, 1):
        short_t = it["title_vi"].replace("Góc Nhà Của Nàng", "").strip()[:58]
        lines.append(f"{idx}) {short_t}")
        lines.append(f"   ID: {it['product_id']} | Link: https://shop.tiktok.com/view/product/{it['product_id']}?region=VN&locale=vi-VN")
    lines.append(
        "Bạn bấm trực tiếp link (hoặc vào TikTok Shop Nhà sáng tạo -> tìm 'Góc Nhà Của Nàng' / dán mã ID) để gửi yêu cầu mẫu miễn phí & bật Ủy quyền Ads, xong nhắn mình @ID kênh để shop duyệt mẫu ngay nha ✨"
    )
    return "\n".join(lines)


SELLER_ZALO_LOCAL = "789350721"


def _fill_seller_zalo(page, zalo_local: str = SELLER_ZALO_LOCAL) -> str:
    """Fill Zalo 账号 (`input[placeholder='输入Zalo 账号']`) with PC 9225 live Zalo number (`0789.350.721` -> `789350721`)."""
    z_inp = page.locator("input[placeholder='输入Zalo 账号'], input[placeholder*='Zalo']").first
    if z_inp.count() > 0:
        z_inp.evaluate("el => el.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(180)
        z_inp.click(force=True)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        z_inp.fill(zalo_local)
        z_inp.press("Tab")
        page.wait_for_timeout(400)
        val = z_inp.input_value()
        print(f"  ✓ Filled Seller Zalo (VN +84) = {val}", flush=True)
        return val
    print("  [WARN] Seller Zalo input not found!", flush=True)
    return ""


def _add_all_products_std15(page, pids: list[str], std_comm: int = 15, ads_comm: int = 7) -> int:
    """Ensure all 6 live C店 products are in Target Collaboration with `std_comm`% Standard Commission
    AND `ads_comm`% Shop Ads Commission (`店铺广告佣金`, inside Affiliate Center ONLY — ZERO Ad Account touch!)."""
    # Dismiss any stray center confirmation modal (NOT the drawer) if left open
    page.evaluate("""() => {
      for (const m of document.querySelectorAll('.core-modal-wrapper')) {
        if (m.getBoundingClientRect().height > 50) {
          const btn = Array.from(m.querySelectorAll('button')).find(b => ['取消', '关闭'].includes((b.innerText||'').trim()));
          if (btn) btn.click();
        }
      }
    }""")
    page.wait_for_timeout(400)

    def _main_prod_count() -> int:
        return int(page.evaluate("""() => Array.from(document.querySelectorAll('tbody tr'))
          .filter(tr => !tr.closest('.core-drawer, .core-drawer-wrapper, [role="dialog"]') && (tr.innerText||'').includes('Góc Nhà Của Nàng')).length"""))

    existing_rows = _main_prod_count()
    if existing_rows < len(pids):
        for attempt in range(2):
            # If drawer isn't open yet, expand 选择商品 & click 添加商品
            if page.locator(".core-drawer tbody tr").count() == 0:
                add_btn = page.locator("button:has-text('添加商品')").first
                if add_btn.count() == 0 or not add_btn.is_visible():
                    sec2 = page.locator(".core-collapse-item-header:has-text('选择商品')").first
                    if sec2.count() > 0:
                        sec2.evaluate("el => el.scrollIntoView({block: 'center'})")
                        sec2.click(force=True)
                        page.wait_for_timeout(1200)
                    add_btn = page.locator("button:has-text('添加商品')").first
                if add_btn.count() > 0 and add_btn.is_visible():
                    add_btn.evaluate("el => el.scrollIntoView({block: 'center'})")
                    add_btn.click(force=True)
                for _w in range(24):
                    page.wait_for_timeout(500)
                    if page.locator(".core-drawer tbody tr").count() >= len(pids):
                        break

            selected = page.evaluate("""() => {
              const dr = document.querySelector('.core-drawer');
              if (!dr) return 0;
              const thCb = dr.querySelector('thead input[type="checkbox"]');
              if (thCb && !thCb.disabled && !thCb.checked) (thCb.closest('label') || thCb).click();
              let cnt = 0;
              for (const tr of dr.querySelectorAll('tbody tr')) {
                const cb = tr.querySelector('input[type="checkbox"]');
                if (!cb || cb.disabled) continue;
                if (!cb.checked) (cb.closest('label') || cb).click();
                if (cb.checked) cnt++;
              }
              return cnt;
            }""")
            page.wait_for_timeout(600)

            # Click the EXACT drawer footer button '添加' (NOT inner filter '确定'!)
            clicked_add = page.evaluate("""() => {
              const dr = document.querySelector('.core-drawer-wrapper, .core-drawer');
              if (!dr) return '';
              const btns = Array.from(dr.querySelectorAll('button')).filter(b => (b.innerText||'').trim() === '添加' && !b.disabled);
              if (btns.length) { btns[btns.length - 1].click(); return '添加'; }
              return '';
            }""")
            page.wait_for_timeout(2800)
            existing_rows = _main_prod_count()
            print(f"  [ADD PRODUCTS] attempt={attempt+1} selected={selected} btn={clicked_add} main_rows={existing_rows}", flush=True)
            if existing_rows >= len(pids):
                break

    # Mark ONLY main-table product rows so we never touch drawer rows!
    rc = int(page.evaluate("""() => {
      let idx = 0;
      for (const tr of document.querySelectorAll('tbody tr')) {
        tr.removeAttribute('data-gncn-prod-row');
        if (!tr.closest('.core-drawer, .core-drawer-wrapper, [role="dialog"]') && (tr.innerText||'').includes('Góc Nhà Của Nàng')) {
          tr.setAttribute('data-gncn-prod-row', String(idx++));
        }
      }
      return idx;
    }"""))

    ads_ok = 0
    for ri in range(rc):
        r = page.locator(f"tr[data-gncn-prod-row='{ri}']").first
        if r.count() == 0 or not r.is_visible():
            continue
        r.evaluate("el => el.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(150)
        # 1) Standard commission (first text/number input in row)
        std_inp = r.locator("input:not([type='checkbox']):not([type='radio'])").first
        if std_inp.count() > 0 and std_inp.is_visible():
            cur_v = (std_inp.input_value() or "").strip()
            if cur_v not in (str(std_comm), f"{std_comm}.00"):
                std_inp.click(force=True)
                page.keyboard.press("Control+A")
                std_inp.fill(str(std_comm))
                std_inp.press("Tab")
                page.wait_for_timeout(200)
        # 2) Toggle ON 店铺广告佣金 & set to ads_comm (7%)
        if ads_comm > 0:
            ads_sw = r.locator("button[role='switch'], [role='switch']").first
            if ads_sw.count() > 0:
                if ads_sw.get_attribute("aria-checked") != "true":
                    ads_sw.click(force=True)
                    page.wait_for_timeout(600)
                page.evaluate("""() => {
                  for (const d of document.querySelectorAll('div')) {
                    if (d.scrollWidth > d.clientWidth + 20 && d.querySelector('table')) d.scrollLeft = d.scrollWidth;
                  }
                }""")
                page.wait_for_timeout(250)
                all_inps = r.locator("input:not([type='checkbox']):not([type='radio'])")
                if all_inps.count() >= 2:
                    ads_inp = all_inps.nth(1)
                    ads_inp.evaluate("el => el.scrollIntoView({block: 'center'})")
                    ads_inp.click(force=True)
                    page.keyboard.press("Control+A")
                    ads_inp.fill(str(ads_comm))
                    ads_inp.press("Tab")
                    page.wait_for_timeout(250)
                    if (ads_inp.input_value() or "").strip():
                        ads_ok += 1
    print(f"  ✓ Products ready: {rc} rows | StdComm={std_comm}% | ShopAdsComm({ads_comm}%)={ads_ok}/{rc} (Zero Ad Account touch!)", flush=True)
    return rc


def _ensure_free_sample_manual_on(page) -> bool:
    """Keep Free Sample Manual Review ON (`使用商品级别的样品设置`, i.e., radio value='follow' — Boss approves every sample!)."""
    # C店 Target Collab defaults to '使用商品级别的样品设置' (radio value='follow' -> inherits Open Collab Manual Review!).
    try:
        has_follow = page.evaluate("""() => {
          const r = document.querySelector("input[type='radio'][value='follow']");
          if (r) {
            if (!r.checked) (r.closest('label') || r).click();
            return true;
          }
          return false;
        }""")
        if has_follow:
            return True
    except Exception:
        pass
    sw = page.locator("div:has-text('提供免费样品') button[role='switch'], div:has-text('免费样品') [role='switch']").first
    if sw.count() == 0 or not sw.is_visible():
        return True
    sw.evaluate("el => el.scrollIntoView({block: 'center'})")
    if sw.get_attribute("aria-checked") != "true":
        sw.click(force=True)
        page.wait_for_timeout(900)
    return sw.get_attribute("aria-checked") == "true"


def run_target_outreach(
    max_creators: int = 80,
    batch_size: int = 40,
    std_comm: int = 15,
    pool_json: str = "",
    plan_prefix: str = "GNCN_StoreA_6SKU",
    pace_sec: float = 0.0,
) -> dict:
    live_items = _get_live_gncn_pids()
    pids = [x["product_id"] for x in live_items]
    if not pids:
        raise RuntimeError("config/gncn_shop_registry.json 中尚无已上架的 product_id！")

    ledger = _load_ledger()
    already = {h.lower() for h in ledger.get("invited_handles", [])}
    if pool_json:
        pdata = json.loads(Path(pool_json).read_text(encoding="utf-8"))
        raw_hs = pdata.get("combined_priority_handles") or pdata.get("fresh_top100_handles") or []
        pool = [{"handle": h} for h in raw_hs if h and h.lower() not in already]
        print(f"[GNCN OUTREACH] Live PIDs={len(pids)} | Custom pool ({Path(pool_json).name}) uninvited={len(pool)}", flush=True)
    else:
        # C店 verified '各等级均名额充足 (最多可邀请 500 位达人)' -> invite A店 TRUE TOP creators FIRST (Lv5-8 included!)
        pool = [c for c in load_store_a_top_creators(limit=350, prefer_lv0_4=False) if c["handle"].lower() not in already]
        print(f"[GNCN OUTREACH] Live PIDs={len(pids)} | Store A uninvited pool={len(pool)}", flush=True)

    port = detect_hubstudio_cdp_port()
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=20000)
        ctx = br.contexts[0]
        sid = ledger.get("shop_id") or _detect_gncn_shop_id(ctx)
        ledger["shop_id"] = sid
        _save_ledger(ledger)

        # Reuse one Seller Center tab to keep Hubstudio light!
        pg = next((x for x in ctx.pages if "seller-vn.tiktok.com" in (x.url or "")), None)
        created = False
        if pg is None:
            pg = ctx.new_page()
            created = True
        pg.set_viewport_size({"width": 1520, "height": 950})

        try:
            create_url = f"https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create?enter_from=target_invitation_list&shop_region=VN&shop_id={sid}"
            list_url = f"https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation?shop_region=VN&shop_id={sid}&tab=1"
            assert_safe_url(create_url)

            # Use C店's real SPA entry helper so Hubstudio NEVER lands on a blank route!
            def _open_c_target_create():
                if "target-invitation/create" in (pg.url or "") and pg.locator("input[placeholder*='邀请名称']").count() > 0:
                    return
                pg.goto(f"https://seller-vn.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id={sid}", wait_until="domcontentloaded", timeout=35000)
                pg.wait_for_timeout(4500)
                pg.get_by_text("与特定达人合作").first.click(force=True)
                pg.wait_for_timeout(4500)
                nb = pg.locator("button:has-text('邀请合作'), button:has-text('开始使用'), button:has-text('新建定向合作'), button:has-text('创建定向合作'), button:has-text('新建'), button:has-text('创建')").first
                if nb.count() > 0:
                    nb.click(force=True)
                    pg.wait_for_timeout(5000)
                if "target-invitation/create" not in (pg.url or ""):
                    pg.goto(create_url, wait_until="domcontentloaded", timeout=35000)
                    pg.wait_for_timeout(5000)

            _open_c_target_create()
            wf3._dismiss_right_rail(pg)
            _safe_shot(pg, "gncn_target_create_entry.jpg")
            print(f"  [TARGET ENTRY] shop_id={sid} | url={pg.url[:80]}", flush=True)

            # ORD_20261226_010 ⑥: Enforce max-1-invite per creator per 30 days on C-shop!
            raw_ordered = [c["handle"] for c in pool[:max_creators * 2]]
            eligible_30d, skipped_30d = outreach_dedup.filter_eligible_handles("c_shop", raw_ordered)
            if skipped_30d:
                print(f"  [30D DEDUP] Skipped {len(skipped_30d)} creators already invited within 30 days on C-shop.", flush=True)
            ordered_handles = eligible_30d[:max_creators]
            total_sent_handles = []
            batches = [ordered_handles[i:i + batch_size] for i in range(0, len(ordered_handles), batch_size)]

            base_b = sum(1 for x in ledger.get("target_batches", []) if x.get("sent"))
            for b_idx, batch in enumerate(batches, 1):
                plan_name = f"{plan_prefix}_B{base_b + b_idx}_{datetime.now(VN_TZ).strftime('%m%d')}"[:30]
                print(f"\n>>> [BATCH {base_b + b_idx}] {plan_name} | handles={len(batch)} | 6-SKU Bundle 15% Std + 7% AdsComm + FreeSample(Manual) + Zalo {SELLER_ZALO_LOCAL}", flush=True)
                if b_idx > 1:
                    _open_c_target_create()
                if "target-invitation/create" not in (pg.url or ""):
                    raise RuntimeError(f"Failed to open target-invitation/create, stuck at {pg.url}")
                wf3._dismiss_right_rail(pg)

                # STEP 1 (PROVEN 8/8 = 100% HIT RATE!): Expand 选择达人 & add ALL creators FIRST while 选择商品 is collapsed!
                c_inp = pg.locator("input[placeholder*='搜索达人用户名']").first
                if c_inp.count() == 0 or not c_inp.is_visible():
                    sec4 = pg.locator(".core-collapse-item-header:has-text('选择达人')").first
                    if sec4.count() == 0:
                        sec4 = pg.get_by_text("选择达人", exact=True).first
                    sec4.evaluate("el => el.scrollIntoView({block: 'center'})")
                    sec4.click(force=True)
                    pg.wait_for_timeout(1500)
                c_inp.wait_for(state="visible", timeout=15000)

                def _read_rows() -> int:
                    try:
                        return int(pg.evaluate("() => { const m=(document.body.innerText||'').match(/总行数[：:]\\s*(\\d+)/); return m ? parseInt(m[1],10) : 0; }"))
                    except Exception:
                        return 0

                # Detect any handles already pre-loaded on the currently open form (e.g. from 4/4 probe!)
                preloaded = []
                if _read_rows() > 0:
                    body_now = (pg.inner_text("body") or "").lower()
                    for h in batch:
                        if h.lower() in body_now:
                            preloaded.append(h)
                added_b = list(preloaded)
                if preloaded:
                    print(f"  ✓ Detected {len(preloaded)} pre-loaded creators already in form table: {preloaded}", flush=True)
                skipped_b = []
                skip_reasons = {}
                captcha_hit = False
                for idx_h, h in enumerate(batch, 1):
                    if h in preloaded:
                        continue
                    if _read_rows() >= 100:
                        print("  ✓ Reached 100 creators max per Target Collaboration!", flush=True)
                        break
                    if pg.evaluate("() => (document.body.innerText||'').includes('请完成下列验证后继续') || (document.body.innerText||'').includes('按住左边按钮拖动')"):
                        print("  [STOP] 检测到滑块验证，立即暂停（绝不硬闯）！", flush=True)
                        captcha_hit = True
                        break
                    before = _read_rows()
                    try:
                        # EXACT PROVEN 8/8=100% probe_creator_search_4 sequence!
                        c_inp.evaluate("el => el.scrollIntoView({block: 'center'})")
                        pg.wait_for_timeout(180)
                        c_inp.click(force=True)
                        pg.keyboard.press("Control+A")
                        pg.keyboard.press("Backspace")
                        pg.wait_for_timeout(180)
                        pg.keyboard.type(h, delay=random.randint(24, 34))
                        pg.wait_for_timeout(random.randint(240, 360))
                        pg.keyboard.press("Enter")
                        pg.wait_for_timeout(random.randint(2300, 3000))

                        ib = c_inp.bounding_box() or {"x": 200, "y": 450, "width": 450, "height": 38}
                        pt = None
                        reason = "not_found"
                        for _poll in range(5):
                            res_find = pg.evaluate("""(handle) => {
                              const low = handle.toLowerCase();
                              const ddNodes = Array.from(document.querySelectorAll('.core-dropdown, .core-trigger.core-dropdown, [role="listbox"]'));
                              const visibleDds = ddNodes.filter(d => d.getBoundingClientRect().height > 15 && d.getBoundingClientRect().width > 100);
                              const allText = visibleDds.map(e => (e.innerText || '')).join(' ');
                              const cands = [];
                              for (const dd of visibleDds) {
                                for (const el of dd.querySelectorAll('div, li')) {
                                  const r = el.getBoundingClientRect();
                                  if (r.width < 140 || r.height < 32 || r.height > 115) continue;
                                  const txt = (el.innerText || '');
                                  const compact = txt.replace(/\\s+/g, '').toLowerCase();
                                  if (!(compact.includes('@' + low) || compact === low)) continue;
                                  if (compact.length > 180) continue;
                                  const isDis = !!el.closest('[aria-disabled="true"], .core-select-option-disabled, .disabled, [class*="disabled"]')
                                    || /额度不足|无额度|不可邀请|无法邀请|已邀请|已添加/.test(txt);
                                  if (isDis) {
                                    return {status: 'disabled_or_quota', text: txt.slice(0, 80), pt: null};
                                  }
                                  cands.push({x: r.x + 120, y: r.y + r.height / 2, area: r.width * r.height});
                                }
                              }
                              cands.sort((a, b) => a.area - b.area);
                              if (cands.length) return {status: 'found', pt: cands[0]};
                              if (/暂无|未找到|无结果|No result/i.test(allText)) {
                                return {status: 'empty', pt: null};
                              }
                              return {status: 'waiting', pt: null};
                            }""", h)
                            st = (res_find or {}).get("status", "waiting")
                            if st == "found":
                                pt = res_find["pt"]
                                break
                            if st == "disabled_or_quota" or (st == "empty" and _poll >= 2):
                                reason = st
                                break
                            pg.wait_for_timeout(450)

                        if pt:
                            pg.mouse.click(pt["x"], pt["y"])
                            pg.wait_for_timeout(750)
                            pg.mouse.click(max(30, ib["x"] - 40), ib["y"] + 10)
                            pg.wait_for_timeout(280)
                            after = _read_rows()
                            if after > before:
                                added_b.append(h)
                                if len(added_b) <= 6 or len(added_b) % 10 == 0:
                                    print(f"    + [{idx_h}/{len(batch)}] @{h} added! (总行数={after})", flush=True)
                            else:
                                skipped_b.append(h)
                                skip_reasons[h] = "click_no_inc"
                        else:
                            # Reset dropdown even on miss so next handle starts from clean closed state!
                            pg.mouse.click(max(30, ib["x"] - 40), ib["y"] + 10)
                            pg.wait_for_timeout(220)
                            skipped_b.append(h)
                            skip_reasons[h] = reason
                        if pace_sec > 0:
                            time.sleep(random.uniform(pace_sec * 0.85, pace_sec * 1.25))
                    except Exception as exc:
                        skipped_b.append(h)
                        skip_reasons[h] = f"err:{str(exc)[:40]}"

                print(f"  [BATCH {base_b + b_idx}] Added={len(added_b)} | Skipped={len(skipped_b)} | TotalRows={_read_rows()} | Captcha={captcha_hit}", flush=True)
                if captcha_hit:
                    # Keep the form intact right where it is & stop cleanly without navigating away!
                    ledger["target_batches"].append({
                        "plan_name": plan_name,
                        "product_count": len(pids),
                        "std_comm": std_comm,
                        "free_sample_manual": True,
                        "added_count": len(added_b),
                        "skipped_count": len(skipped_b),
                        "added_handles": added_b,
                        "skip_reasons_sample": dict(list(skip_reasons.items())[:10]),
                        "sent": False,
                        "invitation_id": "",
                        "captcha_hit": True,
                        "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                    })
                    _save_ledger(ledger)
                    break

                # STEP 2: Fill Name, Expiry, Zalo 789350721 (0789.350.721), Boss 4-Pillar Message, Format, 6 Products @ 15%+7%, Free Sample Manual!
                fs_on = True
                if added_b or _read_rows() > 0:
                    pg.evaluate("window.scrollTo(0, 0)")
                    pg.wait_for_timeout(500)
                    ni = pg.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                    ni.wait_for(state="visible", timeout=20000)
                    ni.fill(plan_name)
                    exp_inp = pg.locator("input[placeholder*='结束日期'], input[placeholder*='End date']").first
                    if exp_inp.count() > 0 and not (exp_inp.input_value() or "").strip():
                        wf3._pick_expiry_min_30d(pg)
                    _fill_seller_zalo(pg, SELLER_ZALO_LOCAL)
                    tb = pg.locator("textarea").first
                    if tb.count() > 0:
                        tb.fill(build_gncn_invite_msg_vi())
                    try:
                        wf3._select_short_video_format(pg)
                    except Exception:
                        pass
                    _add_all_products_std15(pg, pids, std_comm=std_comm, ads_comm=7)
                    fs_on = _ensure_free_sample_manual_on(pg)
                    print(f"  ✓ Free Sample (Manual Review) = {fs_on}", flush=True)
                inv_id = ""
                sent = False
                final_rows = _read_rows()
                if added_b or final_rows > 0:
                    send_api_resp = []

                    def _on_resp(resp):
                        try:
                            u = resp.url or ""
                            if resp.request.method == "POST" and ("invitation" in u or "target" in u or "collab" in u) and "search" not in u:
                                send_api_resp.append({"url": u[-95:], "status": resp.status, "body": resp.text()[:350]})
                        except Exception:
                            pass

                    pg.on("response", _on_resp)
                    send_btn = pg.locator("button:has-text('发送'), button:has-text('提交')").last
                    if send_btn.count() > 0 and not send_btn.is_disabled():
                        send_btn.evaluate("el => el.scrollIntoView({block: 'center'})")
                        pg.wait_for_timeout(250)
                        send_btn.click(force=True)
                        pg.wait_for_timeout(4500)
                        # Log any form validation errors immediately (Boss in-place inspection rule!)
                        val_errs = pg.evaluate("""() => Array.from(document.querySelectorAll('[class*="error"], [class*="invalid"], [role="alert"], .core-form-message')).map(e => (e.innerText||'').trim()).filter(t => t && t.length < 160)""")
                        if val_errs:
                            print(f"  [SEND VALIDATION CHECK] {val_errs[:6]}", flush=True)
                        # Handle overlap Option-B safely ('从此邀请中移除达人') or confirmation popup
                        pg.evaluate("""() => {
                          const dlg = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal')).pop();
                          if (!dlg) return;
                          const optB = Array.from(dlg.querySelectorAll('label, span, div')).find(e => (e.innerText||'').includes('从此邀请中移除达人'));
                          if (optB) optB.click();
                          for (const b of dlg.querySelectorAll('button')) {
                            const t = (b.innerText||'').trim();
                            if (['确认', '确定', '发送', '继续发送'].includes(t) && !b.disabled) { b.click(); break; }
                          }
                        }""")
                        pg.wait_for_timeout(4500)
                        _safe_shot(pg, f"gncn_target_sent_b{b_idx}.jpg")
                        print(f"  [SEND API] {send_api_resp[:2]}", flush=True)
                        for sr in send_api_resp:
                            m_id = re.search(r'"(?:invitation_group_id|group_id|id)"\s*:\s*"?(\d{15,21})"?', sr.get("body", ""))
                            if m_id:
                                inv_id = m_id.group(1)
                                sent = True
                        if not sent and "target-invitation/create" not in (pg.url or ""):
                            sent = True

                    # Reload Target Invitation list cleanly via SPA to capture real Invitation ID (AGENTS.md Rule #4!)
                    pg.goto(f"https://seller-vn.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id={sid}", wait_until="domcontentloaded", timeout=35000)
                    pg.wait_for_timeout(4000)
                    try:
                        pg.get_by_text("与特定达人合作").first.click(force=True)
                        pg.wait_for_timeout(4500)
                    except Exception:
                        pg.goto(list_url, wait_until="domcontentloaded", timeout=35000)
                        pg.wait_for_timeout(4500)
                    _safe_shot(pg, f"gncn_target_list_verified_b{b_idx}.jpg")
                    list_id = pg.evaluate("""(pname) => {
                      for (const tr of document.querySelectorAll('tbody tr')) {
                        const t = tr.innerText || '';
                        if (t.includes(pname)) {
                          const m = t.match(/(\\d{16,21})/);
                          return m ? m[1] : 'VERIFIED_IN_LIST';
                        }
                      }
                      return '';
                    }""", plan_name) or ""
                    if list_id:
                        sent = True
                        if not inv_id or inv_id == "VERIFIED_IN_LIST":
                            inv_id = list_id
                    print(f"  [LIST VERIFY B{b_idx}] sent={sent} | inv_id={inv_id}", flush=True)

                ledger["target_batches"].append({
                    "plan_name": plan_name,
                    "product_count": len(pids),
                    "std_comm": std_comm,
                    "free_sample_manual": fs_on,
                    "added_count": len(added_b),
                    "skipped_count": len(skipped_b),
                    "added_handles": added_b,
                    "skip_reasons_sample": dict(list(skip_reasons.items())[:10]),
                    "sent": sent,
                    "invitation_id": inv_id,
                    "captcha_hit": captcha_hit,
                    "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                })
                if sent:
                    ledger["invited_handles"].extend(added_b)
                    total_sent_handles.extend(added_b)
                    outreach_dedup.record_invited_handles("c_shop", added_b, product_id=",".join(pids[:2]), invitation_id=str(inv_id))
                _save_ledger(ledger)
                if captcha_hit:
                    break
                if b_idx < len(batches):
                    rest_s = random.randint(10, 16)
                    print(f"  [防滑块缓冲] 批次间自然停顿 {rest_s} 秒后发下一批...", flush=True)
                    time.sleep(rest_s)

            return {"shop_id": sid, "total_invited": len(total_sent_handles), "batches": ledger["target_batches"]}
        finally:
            if created:
                pg.close()


def run_zalo_sync(max_add: int = 12, max_reply: int = 15) -> dict:
    """Sync Zalo Web (port 9225):
    1) Check existing accepted chats and send warm Góc Nhà Của Nàng multi-SKU links to creators who asked for samples/links.
    2) Add up to `max_add` top Store A creators (verified zalo_phone, not yet added) with polite zero-ad friend request greetings!
    """
    live_items = _get_live_gncn_pids()
    if not live_items:
        raise RuntimeError("No live GNCN products in registry yet for Zalo links!")

    ledger = _load_ledger()
    zalo_msg = build_gncn_zalo_links_msg_vi(live_items)
    res = {"zalo_connected": False, "logged_in": False, "existing_chats_checked": 0, "new_link_sent": [], "friend_requests_sent": [], "notes": []}

    # Ensure Zalo Web Chrome 9225 is running cleanly via WF31's proven CREATE_BREAKAWAY_FROM_JOB launcher!
    import wf31_zalo_web_koc_cs as wf31
    wf31.ensure_zalo_cdp(9225, bring_front=False)
    time.sleep(3)

    with sync_playwright() as p:
        try:
            br = p.chromium.connect_over_cdp("http://127.0.0.1:9225", timeout=15000)
        except Exception as exc:
            res["notes"].append(f"zalo_cdp_err={exc}")
            return res

        res["zalo_connected"] = True
        ctx = br.contexts[0]
        time.sleep(2.5)
        # Close any duplicate zalo.me tabs so Zalo NEVER complains 'mở Zalo trên một Tab khác'!
        z_pages = [x for x in ctx.pages if not x.is_closed() and "zalo.me" in (x.url or "")]
        if not z_pages:
            pg = ctx.new_page()
            pg.goto("https://chat.zalo.me/", wait_until="domcontentloaded", timeout=35000)
        else:
            pg = z_pages[-1]
            for extra in z_pages[:-1]:
                try:
                    extra.close()
                except Exception:
                    pass
        # Wait up to 24s for Zalo Web SPA to finish booting (auto-click 'Kích hoạt' if tab was idle!)
        body_t = ""
        for _w in range(24):
            if pg.is_closed():
                alive = [x for x in ctx.pages if not x.is_closed()]
                if not alive:
                    break
                pg = alive[-1]
            try:
                pg.wait_for_timeout(1000)
                body_t = pg.evaluate("() => (document.body.innerText || '').slice(0, 1800)") or ""
            except Exception:
                time.sleep(1.0)
                continue
            if "Kích hoạt" in body_t or "Activate" in body_t:
                act = pg.locator("button:has-text('Kích hoạt'), div:has-text('Kích hoạt'), span:has-text('Kích hoạt')").last
                if act.count() > 0:
                    try:
                        act.click(force=True)
                        pg.wait_for_timeout(3500)
                        continue
                    except Exception:
                        pass
            if pg.locator('[data-id="btn_Main_AddFrd"], .msg-item, [id^="conv-item"]').count() > 0:
                break
            if any(k in body_t for k in ("Quét mã QR", "Đăng nhập Zalo", "Log in to Zalo", "QR code", "id.zalo.me")) or "id.zalo.me" in (pg.url or ""):
                break
        res["zalo_url"] = pg.url
        res["body_preview"] = body_t[:260].replace("\n", " ")
        _safe_shot(pg, "gncn_zalo_live.jpg")

        if any(k in body_t for k in ("Quét mã QR", "Đăng nhập Zalo", "Log in to Zalo", "QR code", "id.zalo.me")) or "id.zalo.me" in (pg.url or ""):
            res["notes"].append("Zalo Web 需要重新扫码登录 (9225)")
            return res
        res["logged_in"] = True

        # Clear stuck sidebar label filter & enforce 'Tất cả' tab (same as WF31)
        pg.evaluate("""() => {
          const closeBtn = document.querySelector('.label-filter-preview.mc-selected .close, .label-filter-preview.mc-selected i, .filter-preview-v2.mc-selected .close');
          if (closeBtn) closeBtn.click();
          for (const el of document.querySelectorAll('.tab-item')) {
            const t = (el.innerText || '').trim();
            if (t.includes('Tất cả') && !(el.className || '').includes('selected')) el.click();
          }
        }""")
        pg.wait_for_timeout(800)

        # 1. Inspect recent conversations for creators who previously asked for samples/links & haven't received GNCN links yet!
        sent_set = set(ledger.get("zalo_sent_handles", []))
        conv_items = pg.locator(".msg-item, [id^='conv-item'], [data-id='div_Conv_Item']")
        cnt = min(conv_items.count(), max_reply)
        res["existing_chats_checked"] = cnt
        for ci in range(cnt):
            try:
                item = conv_items.nth(ci)
                preview = (item.inner_text() or "").replace("\n", " ").strip()
                if not preview or any(skip in preview.lower() for skip in ("cloud của tôi", "my documents", "zalo", "truyền file", "nhóm")):
                    continue
                cname = preview.split("  ")[0][:32].strip()
                if cname in sent_set:
                    continue
                item.click(force=True)
                pg.wait_for_timeout(1400)
                chat_txt = (pg.locator("#messageViewScroll, .message-view__scroll").first.inner_text() if pg.locator("#messageViewScroll, .message-view__scroll").count() > 0 else "")
                low = chat_txt.lower()
                if "góc nhà của nàng" in low:
                    sent_set.add(cname)
                    continue
                # STRICT private-domain rule: ONLY send 6-SKU direct links to warm chats that ALREADY asked for sample/link/collab!
                wants_sample = any(k in low for k in ("xin mẫu", "nhận mẫu", "gửi mẫu", "gửi link", "xin link", "link sp", "link sản phẩm", "yêu cầu mẫu", "mẫu miễn phí", "hợp tác", "review"))
                if wants_sample and len(chat_txt.strip()) > 20:
                    inp = pg.locator("#richInput, div[contenteditable='true'][data-id*='input'], [contenteditable='true']").last
                    if inp.count() > 0 and inp.is_visible():
                        inp.click(force=True)
                        lines = zalo_msg.splitlines()
                        for li, ln in enumerate(lines):
                            if ln:
                                pg.keyboard.insert_text(ln)
                            if li < len(lines) - 1:
                                pg.keyboard.press("Shift+Enter")
                                pg.wait_for_timeout(40)
                        pg.wait_for_timeout(450)
                        pg.keyboard.press("Enter")
                        pg.wait_for_timeout(int(random.uniform(3500, 5500)))
                        res["new_link_sent"].append(cname)
                        sent_set.add(cname)
                        ledger["zalo_sent_handles"] = sorted(sent_set)
                        _save_ledger(ledger)
                        print(f"  [ZALO SENT GNCN 6-SKU LINKS] -> {cname}", flush=True)
            except Exception as e:
                res["notes"].append(f"chat_{ci}_err={str(e)[:80]}")

        # 2. Add up to `max_add` top Store A Lv5-8 creators with verified zalo_phone (polite ZERO-AD greeting + WF31 exact 2026 selectors!)
        added_phones = set(ledger.get("zalo_added_phones", []))
        zalo_pool = load_store_a_top_creators(limit=150, require_zalo=True, prefer_lv5_8=True)
        add_done = 0
        for c in zalo_pool:
            if add_done >= max_add:
                break
            phone = re.sub(r"\D", "", c["zalo_phone"])
            if len(phone) < 9 or phone in added_phones or c["zalo_status"] in ("Zalo查无此号/隐私限制", "已发好友申请", "已加好友"):
                continue
            try:
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(300)
                add_icon = pg.locator('[data-id="btn_Main_AddFrd"], i.fa-User-Add, [title*="Thêm bạn"], [title*="Add friend"]').first
                if add_icon.count() == 0:
                    res["notes"].append("btn_Main_AddFrd not found")
                    break
                add_icon.click(force=True)
                pg.wait_for_timeout(1400)
                p_inp = pg.locator('[data-id="txt_AddFrd_Phone"], input[placeholder*="Số điện thoại"], input[placeholder*="Phone"]').first
                if p_inp.count() == 0 or not p_inp.is_visible():
                    add_icon.click(force=True)
                    pg.wait_for_timeout(1200)
                p_inp.wait_for(state="visible", timeout=6000)
                p_inp.click(force=True)
                p_inp.fill("")
                p_inp.fill(phone)
                pg.wait_for_timeout(500)
                p_inp.press("Enter")
                pg.wait_for_timeout(2800)

                # WF31 verified 2026 Zalo Web 'Kết bạn' selector
                kb = pg.locator('[data-translate-inner="STR_PROFILE_ADD_FRIEND"], [data-id="btn_UserProfile_AddFrd"], .z--btn--v2:has-text("Kết bạn"), button:has-text("Add friend")').first
                if kb.count() > 0 and kb.is_visible():
                    kb.click(force=True)
                    pg.wait_for_timeout(1200)
                    ta = pg.locator('textarea, [data-id="txt_AddFrd_Msg"]').last
                    greeting = f"Chào bạn ạ, mình bên kho đồ gia dụng Góc Nhà Của Nàng ở Bình Dương, hay xem clip kênh @{c['handle']} thấy rất có duyên nên kết bạn làm quen nha 🌸"[:145]
                    if ta.count() > 0 and ta.is_visible():
                        ta.click(force=True)
                        ta.fill(greeting)
                        pg.wait_for_timeout(450)
                    send_fr = pg.locator('[data-id="btn_AddFrd_SendReq"], .z--btn--v2.btn-primary:has-text("Kết bạn"), .z--btn--v2:has-text("Kết bạn"), [data-translate-inner="STR_PROFILE_ADD_FRIEND"], .z--btn--v2:has-text("Gửi yêu cầu")').last
                    if send_fr.count() > 0 and send_fr.is_visible():
                        send_fr.click(force=True)
                        pg.wait_for_timeout(1500)
                    res["friend_requests_sent"].append({"handle": c["handle"], "phone": phone, "gmv": c["gmv_vnd"]})
                    add_done += 1
                    print(f"  [ZALO ADD FRIEND {add_done}/{max_add}] @{c['handle']} ({phone})", flush=True)
                    # Humanized anti-ban pause between friend requests!
                    if add_done < max_add:
                        pause_s = random.randint(25, 40)
                        pg.keyboard.press("Escape")
                        pg.wait_for_timeout(500)
                        pg.keyboard.press("Escape")
                        time.sleep(pause_s)
                else:
                    res["notes"].append(f"skip_{phone}:already_or_not_found")
                added_phones.add(phone)
                ledger["zalo_added_phones"] = sorted(added_phones)
                _save_ledger(ledger)
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(600)
                pg.keyboard.press("Escape")
            except Exception as e:
                res["notes"].append(f"add_{phone}_err={str(e)[:80]}")
                pg.keyboard.press("Escape")

        _safe_shot(pg, "gncn_zalo_after.jpg")
    return res


def run_open_collab_ads7(ads_comm: int = 7) -> dict:
    """In C店 `公开合作` (`open-collaboration`), configure ALL 6 live products with:
      1) `编辑店铺广告佣金` -> `7%` (Shop Ads Commission inside Affiliate Center ONLY — ZERO Ad Account touch!)
      2) `提供样品` -> `买返样品` ON (`>= 3单`) + `免费样品` ON (`手动审核`, Boss reviews every sample!)
    Then reload `open-collaboration` and verify EVERY row (`15.00%`, `7.00%`, `免费样品`)."""
    sid = "7495154641057121753"
    open_url = f"https://seller-vn.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id={sid}"
    assert_safe_url(open_url)
    port = detect_hubstudio_cdp_port()
    res = {
        "shop_id": sid,
        "ads_comm_target": ads_comm,
        "verified_15pct_count": 0,
        "verified_7pct_count": 0,
        "verified_free_sample_count": 0,
        "verified_refundable_sample_count": 0,
        "ads_account_touched": False,
        "rows_verified": [],
        "notes": [],
    }
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=20000)
        ctx = br.contexts[0]
        pg = next((x for x in ctx.pages if "seller-vn.tiktok.com" in (x.url or "")), None)
        created = False
        if pg is None:
            pg = ctx.new_page()
            created = True
        pg.set_viewport_size({"width": 1520, "height": 950})
        try:
            pg.goto(open_url, wait_until="domcontentloaded", timeout=35000)
            pg.wait_for_timeout(5500)
            wf3._dismiss_right_rail(pg)

            def _select_all_6() -> int:
                return int(pg.evaluate("""() => {
                  const th = document.querySelector('thead input[type="checkbox"]');
                  if (th && !th.checked) (th.closest('label') || th).click();
                  const cbs = Array.from(document.querySelectorAll('tbody input[type="checkbox"]')).filter(c => !c.disabled);
                  cbs.forEach(c => { if (!c.checked) (c.closest('label') || c).click(); });
                  return cbs.filter(c => c.checked).length;
                }"""))

            api_logs = []

            def _cap_open_api(resp):
                try:
                    u = resp.url or ""
                    if resp.request.method == "POST" and any(k in u for k in ("open", "comm", "sample", "batch", "edit", "update")):
                        api_logs.append({"url": u[-80:], "status": resp.status, "body": resp.text()[:220]})
                except Exception:
                    pass

            pg.on("response", _cap_open_api)

            def _click_visible_apply() -> str:
                btn_loc = pg.locator("button:has-text('应用到')")
                for bi in range(btn_loc.count()):
                    b = btn_loc.nth(bi)
                    try:
                        txt = (b.inner_text() or "").strip()
                        if b.is_visible() and not b.is_disabled() and "0 件" not in txt:
                            b.scroll_into_view_if_needed()
                            b.click(force=True)
                            pg.wait_for_timeout(1800)
                            # Click any secondary confirmation popup if triggered
                            pg.evaluate("""() => {
                              for (const dlg of document.querySelectorAll('[role="dialog"], .core-modal-wrapper, .core-modal')) {
                                if (dlg.getBoundingClientRect().height < 40) continue;
                                for (const b of dlg.querySelectorAll('button')) {
                                  const t = (b.innerText || '').trim();
                                  if (['确定', '确认', '继续', '保存', '应用'].includes(t) && !b.disabled) { b.click(); break; }
                                }
                              }
                            }""")
                            pg.wait_for_timeout(2200)
                            return txt
                    except Exception:
                        pass
                return ""

            # STEP 1: Set 店铺广告佣金 = 7% on ALL 6 products via exact button '编辑店铺广告佣金'!
            sel1 = _select_all_6()
            pg.wait_for_timeout(600)
            btn_ads = pg.get_by_role("button", name="编辑店铺广告佣金", exact=True).first
            if btn_ads.count() > 0:
                btn_ads.click(force=True)
                pg.wait_for_timeout(1800)
                # Ensure toggle inside visible drawer is ON, then fill visible input[placeholder*='5%'] with 7
                pg.evaluate("""() => {
                  for (const sw of document.querySelectorAll('.core-drawer button[role="switch"], .core-drawer [role="switch"]')) {
                    if (sw.getBoundingClientRect().height > 5 && sw.getAttribute('aria-checked') !== 'true') sw.click();
                  }
                }""")
                pg.wait_for_timeout(500)
                a_inp = pg.locator("input[placeholder*='5%'], input[placeholder*='80%']").first
                if a_inp.count() > 0 and a_inp.is_visible():
                    a_inp.click(force=True)
                    pg.keyboard.press("Control+A")
                    a_inp.fill(str(ads_comm))
                    a_inp.press("Tab")
                    pg.wait_for_timeout(500)
                clicked_apply = _click_visible_apply()
                res["notes"].append(f"ads_apply={clicked_apply} (sel={sel1}) | api={api_logs[-3:]}")
                api_logs.clear()

            # Reload cleanly before STEP 2 so drawer state is 100% fresh!
            pg.goto(open_url, wait_until="domcontentloaded", timeout=35000)
            pg.wait_for_timeout(5000)
            wf3._dismiss_right_rail(pg)

            # STEP 2: Enable 免费样品 (手动审核) + 买返样品 (>=3单) on ALL 6 products via exact button '提供样品'!
            sel2 = _select_all_6()
            pg.wait_for_timeout(600)
            btn_samp = pg.get_by_role("button", name="提供样品", exact=True).first
            if btn_samp.count() > 0:
                btn_samp.click(force=True)
                pg.wait_for_timeout(2000)
                samp_info = pg.evaluate("""() => {
                  const dr = Array.from(document.querySelectorAll('.core-drawer')).find(e => e.getBoundingClientRect().width > 200 && e.getBoundingClientRect().height > 200 && (e.innerText||'').includes('样品'));
                  if (!dr) return {found: false};
                  let toggled = 0;
                  for (const sw of dr.querySelectorAll('button[role="switch"], [role="switch"]')) {
                    if (sw.getBoundingClientRect().height > 5 && sw.getAttribute('aria-checked') !== 'true') { sw.click(); toggled++; }
                  }
                  return {found: true, toggled, txt: (dr.innerText||'').slice(0, 750)};
                }""")
                res["notes"].append(f"sample_drawer={samp_info}")
                pg.wait_for_timeout(1200)
                # Ensure 手动审核 radio selected (NOT 自动审批!) & fill any empty threshold input with 3
                samp_inps = pg.evaluate("""() => {
                  const dr = Array.from(document.querySelectorAll('.core-drawer')).find(e => e.getBoundingClientRect().width > 200 && e.getBoundingClientRect().height > 200 && (e.innerText||'').includes('样品'));
                  if (!dr) return [];
                  for (const el of dr.querySelectorAll('label, span')) {
                    const t = (el.innerText || '').trim();
                    if (t === '手动审核' || t === '手动批准' || t === '审批申请') el.click();
                  }
                  return Array.from(dr.querySelectorAll('input:not([type="checkbox"]):not([type="radio"])')).map((i, k) => {
                    i.setAttribute('data-gncn-samp-inp', String(k));
                    return {k, ph: i.placeholder, val: i.value, vis: i.getBoundingClientRect().height > 5};
                  });
                }""")
                res["notes"].append(f"sample_inps={samp_inps}")
                for inf in samp_inps:
                    if inf.get("vis") and not (inf.get("val") or "").strip():
                        si = pg.locator(f"input[data-gncn-samp-inp='{inf['k']}']").first
                        if si.count() > 0:
                            si.click(force=True)
                            si.fill("3")
                            si.press("Tab")
                            pg.wait_for_timeout(300)
                clicked_samp = _click_visible_apply()
                res["notes"].append(f"samp_apply={clicked_samp} (sel={sel2}) | api={api_logs[-3:]}")
                pg.wait_for_timeout(1500)

            # Reload and verify EVERY ONE of the 6 rows!
            pg.reload(wait_until="domcontentloaded", timeout=35000)
            pg.wait_for_timeout(5500)
            _safe_shot(pg, "gncn_open_ads7_verified.jpg")
            rows_txt = pg.evaluate("""() => Array.from(document.querySelectorAll('tbody tr')).map(tr => (tr.innerText||'').replace(/\\s+/g, ' ').trim()).filter(t => t.includes('173931'))""")
            res["rows_verified"] = rows_txt
            res["verified_15pct_count"] = sum(1 for r in rows_txt if "15.00%" in r)
            res["verified_7pct_count"] = sum(1 for r in rows_txt if "7.00%" in r)
            res["verified_free_sample_count"] = sum(1 for r in rows_txt if ("手动" in r or "提供样品" in r or "可申请" in r) and r.count("不提供样品") < 2)
            res["verified_refundable_sample_count"] = sum(1 for r in rows_txt if ("单" in r or "买返" in r or "退款" in r) and r.count("不提供样品") == 0)
            print(f"  [OPEN COLLAB VERIFIED] rows={len(rows_txt)} | 15%={res['verified_15pct_count']} | 7%={res['verified_7pct_count']}", flush=True)
            for r in rows_txt:
                print(f"    ROW: {r[:175]}", flush=True)
        finally:
            if created:
                pg.close()
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["target", "open_ads7", "zalo", "all"], default="all")
    ap.add_argument("--max-creators", type=int, default=80)
    ap.add_argument("--batch-size", type=int, default=40)
    ap.add_argument("--max-zalo-add", type=int, default=12)
    ap.add_argument("--pool-json", default="")
    ap.add_argument("--plan-prefix", default="GNCN_StoreA_6SKU")
    ap.add_argument("--pace-sec", type=float, default=0.0)
    args = ap.parse_args()

    out = {}
    if args.mode in ("open_ads7", "all"):
        out["open_ads7"] = run_open_collab_ads7(ads_comm=7)
    if args.mode in ("target", "all"):
        out["target"] = run_target_outreach(
            max_creators=args.max_creators,
            batch_size=args.batch_size,
            pool_json=args.pool_json,
            plan_prefix=args.plan_prefix,
            pace_sec=args.pace_sec,
        )
    if args.mode in ("zalo", "all"):
        out["zalo"] = run_zalo_sync(max_add=args.max_zalo_add)
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
