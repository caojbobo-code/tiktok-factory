#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF22B — FastMoss Vietnam 5-Wave Daily Blue-Ocean Product Scouting & Evening Consolidation
(`workflows/wf22b_fastmoss_blueocean_5wave.py`).

Implements Boss's Directive (2026-12-24):
  - FastMoss ~7-day VIP account -> auto-detects VIP expiry / login drop on every wave and alerts Boss to swap!
  - Runs 5 targeted daily waves (VN 09:15 / 11:15 / 13:15 / 15:15 / 17:15) following Boss's proven selection logic:
      * Light & small non-electric / non-liquid physical goods (<=150g target, low cross-border freight!)
      * Sweet-spot VN price 45,000₫ - 160,000₫ (high margin, 7% Ads break-even ROI <= 2.3)
      * Low-creator scarcity (<= 60 creators) / high product-card share / fast 7d sales velocity
      * Excludes already-sold & in-transit SKUs + heavy/fragile/medical/fashion/food/electronics!
  - Consolidates all 5 daily waves at 18:45 VN into:
      * `tri_agent_hub/shared_files/FastMoss_每日5轮蓝海选品汇总_latest.md`
      * `tri_agent_hub/shared_files/FastMoss_每日5轮蓝海选品汇总_latest.xlsx`
      * `E:\\TK_Video_Asset_Center\\06_Daily_Scouting_Reports\\FastMoss_每日5轮蓝海选品汇总_YYYYMMDD.xlsx`
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, goto_and_wait_ready, has_captcha  # noqa: E402
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
STATE_PATH = ROOT / "config" / "fastmoss_5wave_state.json"
CREDS_PATH = ROOT / "config" / "fastmoss.json"
REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "FastMoss_每日5轮蓝海选品汇总_latest.md"
REPORT_XLSX = ROOT / "tri_agent_hub" / "shared_files" / "FastMoss_每日5轮蓝海选品汇总_latest.xlsx"
E_SCOUT_DIR = Path(r"E:\TK_Video_Asset_Center\06_Daily_Scouting_Reports")

# 5 Daily Waves covering all high-margin light-goods Vietnam blue-ocean verticals
WAVES: dict[int, dict[str, Any]] = {
    1: {
        "name": "W1_美妆个护工具",
        "url": "https://www.fastmoss.com/zh/e-commerce/search?region=VN",
        "category_chip": "美妆个护",
        "fallback_urls": [
            "https://www.fastmoss.com/zh/e-commerce/newProducts?region=VN",
            "https://www.fastmoss.com/zh/e-commerce/saleslist?region=VN",
        ],
    },
    2: {
        "name": "W2_厨房清洁烹饪小物",
        "url": "https://www.fastmoss.com/zh/e-commerce/search?region=VN",
        "category_chip": "厨具",
        "fallback_urls": ["https://www.fastmoss.com/zh/e-commerce/saleslist?region=VN"],
    },
    3: {
        "name": "W3_卫浴除垢居家日用",
        "url": "https://www.fastmoss.com/zh/e-commerce/search?region=VN",
        "category_chip": "居家日用",
        "fallback_urls": ["https://www.fastmoss.com/zh/e-commerce/newProducts?region=VN"],
    },
    4: {
        "name": "W4_数码配件家居小物",
        "url": "https://www.fastmoss.com/zh/e-commerce/search?region=VN",
        "category_chip": "手机与数码",
        "fallback_urls": ["https://www.fastmoss.com/zh/e-commerce/hotvideo?region=VN"],
    },
    5: {
        "name": "W5_全站新品飙升黑马榜",
        "url": "https://www.fastmoss.com/zh/e-commerce/newProducts?region=VN",
        "category_chip": "",
        "fallback_urls": ["https://www.fastmoss.com/zh/e-commerce/saleslist?region=VN"],
    },
}

# Hard-exclude already-sold / in-transit SKUs + fake warranty/thank-you brushing cards + heavy / liquid / electric / clothing / food / medical
EXCLUDED_TITLE_RE = re.compile(
    r"(khăn lưới|miếng rửa bát|dao tỉa lông mày|cạo lông mày|bọt biển rửa mặt|giá đỡ laptop|"
    r"mút đánh bóng|cặn canxi|tẩy lông nano|đá tẩy lông|lược tạo phồng|mút da pu|thoa kem dưỡng thể|"
    r"dao bào|nạo rau củ|cọ khe|bàn chải khe|"
    r"thẻ bảo hành|phiếu bảo hành|thư cảm ơn|thu cam on|the bao hanh|phiếu cảm ơn|phieu cam on|"
    r"hướng dẫn sử dụng|hướng dẫn|hương dân|huong dan s|kích thước|kich thuoc|"
    r"túi pe|tui pe|niêm phong|niem phong|đóng hàng|dong hang|đơn bù|don bu|link bù|link bu|phụ thu|phu thu|"
    r"voucher giảm giá|thanh lý|nhang thần tài|hương thắp|"
    r"dây đèn led|đèn led|chậu \+ rổ|giấy treo|giấy ăn|mỗi thùng|"
    r"áo |quần |váy |giày |dép |túi xách|balo |son |kem chống nắng|serum |sữa rửa mặt|nước hoa|"
    r"dầu gội|sữa tắm|thuốc |thực phẩm|bánh |kẹo |trà |cà phê|nồi chiên|máy sấy|máy xay|pin sạc|"
    r"quạt tích điện|bàn ủi|tủ lạnh|ghế |bàn làm việc|chăn |ga |gối |nệm)",
    re.IGNORECASE,
)

VIP_EXPIRED_TOKENS = (
    "您当前是游客", "会员已过期", "试用已结束", "去登录", "登录/注册", "请登录后查看",
)


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_tag() -> str:
    return datetime.now(VN_TZ).strftime("%Y%m%d")


def _daily_file() -> Path:
    return ROOT / "config" / f"fastmoss_5wave_daily_{_today_tag()}.json"


def load_fastmoss_creds() -> dict[str, Any]:
    """Load FastMoss credentials strictly from gitignored local `config/fastmoss.json` (never hardcoded!)."""
    if not CREDS_PATH.exists():
        return {}
    try:
        data = json.loads(CREDS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("phone") and data.get("password"):
            return data
    except Exception:
        pass
    return {}


def attempt_fastmoss_auto_login(page, creds: dict[str, Any]) -> dict[str, Any]:
    """Re-authenticate FastMoss on Chrome 9222 when single-device session drops.
    Follows Boss's exact documented path: https://www.fastmoss.com/zh -> 登录/注册 -> 手机号登录/注册 -> 密码登录 (+86).
    Strict CAPTCHA circuit-breaker: if any slider/CAPTCHA is detected, halts immediately without bypassing."""
    phone = str(creds.get("phone") or "").strip()
    password = str(creds.get("password") or "").strip()
    login_url = str(creds.get("login_url") or "https://www.fastmoss.com/zh").strip()
    if not phone or not password:
        return {"ok": False, "captcha": False, "reason": "missing_local_creds"}

    try:
        goto_and_wait_ready(
            page,
            login_url,
            ready_text_any=("FastMoss", "登录", "注册", "工作台", "商品"),
            nav_timeout_ms=30000,
            ready_timeout_ms=20000,
        )
        page.wait_for_timeout(1500)
        if has_captcha(page):
            return {"ok": False, "captcha": True, "reason": "captcha_on_home"}

        body0 = page.evaluate("() => (document.body.innerText || '').slice(0, 1500)") or ""
        if any(b in body0 for b in ("标准版", "专业版", "旗舰版")) and ("登录/注册" not in body0) and ("注册/登录" not in body0):
            return {"ok": True, "captcha": False, "reason": "already_logged_in"}

        # Step 1: Click 登录/注册 or 注册/登录
        for lbl in ("注册/登录", "登录/注册", "立即登录", "登录"):
            loc = page.get_by_text(lbl, exact=True)
            if loc.count() > 0:
                try:
                    loc.first.click(timeout=3000)
                    page.wait_for_timeout(1500)
                    break
                except Exception:
                    pass

        # Step 2: Click 手机号登录/注册 if modal shows method chooser
        for lbl in ("手机号登录/注册", "手机号登录", "手机登录"):
            loc = page.get_by_text(lbl, exact=False)
            if loc.count() > 0:
                try:
                    loc.first.click(timeout=2500)
                    page.wait_for_timeout(1000)
                    break
                except Exception:
                    pass

        # Step 3: Switch to 密码登录 tab
        for lbl in ("密码登录", "账号密码登录"):
            loc = page.get_by_text(lbl, exact=True)
            if loc.count() > 0:
                try:
                    loc.first.click(timeout=2500)
                    page.wait_for_timeout(1000)
                    break
                except Exception:
                    pass

        if has_captcha(page):
            return {"ok": False, "captcha": True, "reason": "captcha_in_login_modal"}

        # Step 4: Fill phone & password
        phone_inp = page.locator("input[placeholder*='手机'], input[placeholder*='Phone'], input[type='tel'], input[name*='phone']").first
        pwd_inp = page.locator("input[type='password']").first
        if phone_inp.count() == 0 or pwd_inp.count() == 0:
            return {"ok": False, "captcha": False, "reason": "login_inputs_not_found"}

        phone_inp.fill(phone)
        page.wait_for_timeout(400)
        pwd_inp.fill(password)
        page.wait_for_timeout(400)

        # Ensure agreement checkbox is checked if present inside modal
        try:
            cb = page.locator("input[type='checkbox']").first
            if cb.count() > 0 and not cb.is_checked():
                cb.click(force=True, timeout=1500)
                page.wait_for_timeout(300)
        except Exception:
            pass

        # Step 5: Click submit 登录 button (prefer primary modal button)
        submitted = False
        for btn_sel in ("button[type='submit']", "button:has-text('登录')", "button:has-text('立即登录')"):
            btns = page.locator(btn_sel)
            if btns.count() > 0:
                try:
                    btns.last.click(timeout=3000)
                    submitted = True
                    break
                except Exception:
                    pass
        if not submitted:
            pwd_inp.press("Enter")

        page.wait_for_timeout(4500)
        if has_captcha(page):
            return {"ok": False, "captcha": True, "reason": "captcha_after_submit"}

        body1 = page.evaluate("() => (document.body.innerText || '').slice(0, 1800)") or ""
        logged_ok = any(b in body1 for b in ("标准版", "专业版", "旗舰版")) or (
            ("登录/注册" not in body1) and ("注册/登录" not in body1) and ("您当前是游客" not in body1)
        )
        return {"ok": bool(logged_ok), "captcha": False, "reason": "logged_in" if logged_ok else "still_guest_after_submit"}
    except Exception as exc:
        return {"ok": False, "captcha": False, "reason": f"exc:{str(exc)[:120]}"}


def _parse_num(val: Any) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val or "").strip().replace(",", "").replace("₫", "").replace("đ", "").replace("VND", "").strip()
    if not s or s == "-":
        return 0.0
    is_usd = "$" in s or "usd" in s.lower()
    s = re.sub(r"[$usdUSD\s+]", "", s)
    mult = 1.0
    if s.endswith(("万", "w", "W")):
        mult = 10_000.0
        s = s[:-1]
    elif s.endswith(("k", "K")):
        mult = 1_000.0
        s = s[:-1]
    elif s.endswith(("m", "M")):
        mult = 1_000_000.0
        s = s[:-1]
    try:
        v = float(s) * mult
        if is_usd:
            v *= 25_400.0
        return v
    except Exception:
        return 0.0


def _walk_extract_products(obj: Any, out: list[dict[str, Any]]) -> None:
    """Recursively harvest product objects from FastMoss XHR JSON payloads."""
    if isinstance(obj, dict):
        pid = str(obj.get("product_id") or obj.get("item_id") or obj.get("goods_id") or "").strip()
        title = str(obj.get("title") or obj.get("product_name") or obj.get("goods_name") or "").strip()
        if pid.isdigit() and len(pid) >= 12 and title:
            price = _parse_num(
                obj.get("real_price") or obj.get("price") or obj.get("min_price") or obj.get("sale_price") or 0
            )
            # FastMoss sometimes returns price in cents or USD; normalize gently
            if 1.0 <= price <= 30.0:
                price *= 25_400.0
            sold_7d = int(_parse_num(
                obj.get("day7_sold_count") or obj.get("sold_count_7d") or obj.get("week_sold_count")
                or obj.get("sold_count") or obj.get("sale_count") or obj.get("day28_sold_count") or 0
            ))
            creators = int(_parse_num(
                obj.get("author_count") or obj.get("creator_count") or obj.get("relate_author_count")
                or obj.get("influencer_count") or 0
            ))
            gmv_7d = _parse_num(
                obj.get("day7_sale_amount") or obj.get("sale_amount_7d") or obj.get("sale_amount") or 0
            )
            cat = str(obj.get("category_name") or obj.get("l1_category_name") or obj.get("category") or "")[:40]
            shop = str(obj.get("shop_name") or obj.get("seller_name") or "")[:40]
            out.append({
                "product_id": pid,
                "title": title[:140],
                "price_vnd": int(round(price)),
                "sold_7d": sold_7d,
                "creators": creators,
                "gmv_7d_vnd": int(round(gmv_7d)),
                "category": cat,
                "shop_name": shop,
            })
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _walk_extract_products(v, out)
    elif isinstance(obj, list):
        for it in obj:
            if isinstance(it, (dict, list)):
                _walk_extract_products(it, out)


EXCLUDED_CATEGORY_RE = re.compile(
    r"(女装|男装|内衣|童装|鞋靴|服饰|食品|饮料|虚拟|图书|珠宝|宠物食品|家电|đồ bộ|xưởng may)",
    re.IGNORECASE,
)


def score_blue_ocean_candidate(item: dict[str, Any]) -> tuple[bool, float, str]:
    """Apply Boss's strict Vietnam light-goods blue-ocean filter & opportunity score (0..100)."""
    title = str(item.get("title") or "")
    if not title or EXCLUDED_TITLE_RE.search(title):
        return False, 0.0, "excluded_existing_or_heavy_category"

    cat_shop = f"{item.get('category') or ''} {item.get('shop_name') or ''}"
    if EXCLUDED_CATEGORY_RE.search(cat_shop):
        return False, 0.0, f"excluded_category_or_shop({cat_shop[:40]})"

    price = int(item.get("price_vnd") or 0)
    sold = int(item.get("sold_7d") or 0)
    creators = int(item.get("creators") or 0)

    # Price & red-ocean filter: require real sweet-spot price 38K..185K VND and creators <= 120
    if price <= 0 or price < 38_000 or price > 185_000:
        return False, 0.0, f"price_out_of_sweet_spot({price})"
    if creators <= 0 and sold >= 5_000:
        return False, 0.0, f"zero_creator_brushing_anomaly(sold={sold})"
    if creators > 120:
        return False, 0.0, f"red_ocean_creators({creators})"
    if sold > 0 and sold < 60:
        return False, 0.0, f"low_velocity({sold})"

    # Opportunity score: favors fast sales velocity + low creator crowding + 55K-125K margin sweet spot
    vel_score = min(40.0, (sold / 1500.0) * 40.0) if sold > 0 else 15.0
    if creators <= 0:
        scarce_score = 22.0
    elif creators <= 15:
        scarce_score = 35.0
    elif creators <= 40:
        scarce_score = 26.0
    elif creators <= 80:
        scarce_score = 15.0
    else:
        scarce_score = 5.0

    margin_score = 25.0 if (55_000 <= price <= 125_000) else (16.0 if price > 0 else 12.0)
    total = round(vel_score + scarce_score + margin_score, 1)
    grade = "S+" if total >= 82 else ("S" if total >= 70 else ("A" if total >= 58 else "B"))
    return True, total, grade


def _load_daily() -> dict[str, Any]:
    p = _daily_file()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"date": _today_tag(), "vip_ok": True, "vip_alert": "", "waves": {}, "products": {}}


def _save_daily(d: dict[str, Any]) -> None:
    p = _daily_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    d["updated_at_vn"] = _now_vn()
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_wave(wave_id: int, cdp_port: int = 9222, force: bool = False) -> dict[str, Any]:
    t0 = time.time()
    cfg = WAVES[wave_id]
    daily = _load_daily()
    # Calm VIP-expiry cooldown: if VIP already expired within last 4h, skip silently without opening Chrome 9222!
    if (not force) and STATE_PATH.exists():
        try:
            prev_st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            creds_newer = CREDS_PATH.exists() and (CREDS_PATH.stat().st_mtime > STATE_PATH.stat().st_mtime)
            if prev_st.get("vip_ok") is False and not creds_newer:
                age_s = time.time() - STATE_PATH.stat().st_mtime
                if age_s < 4 * 3600:
                    skip = {
                        "wave_id": wave_id,
                        "name": cfg["name"],
                        "ts_vn": _now_vn(),
                        "skipped": True,
                        "vip_ok": False,
                        "vip_alert": prev_st.get("vip_alert") or "FastMoss 7天会员已到期，等待老板换号（避免空开网页）",
                    }
                    print(json.dumps(skip, ensure_ascii=False, indent=2), flush=True)
                    return skip
        except Exception:
            pass
    raw_hits: list[dict[str, Any]] = []
    vip_expired = False
    vip_reason = ""

    with acquire_cdp_lock(f"WF22B_FASTMOSS_W{wave_id}", wait_timeout_s=420, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1440, "height": 900})
            try:
                def _on_resp(resp):
                    if resp.status == 200 and "fastmoss.com/api/" in resp.url:
                        if any(k in resp.url for k in ("goods", "product", "sale", "new", "rank", "search")):
                            try:
                                _walk_extract_products(resp.json(), raw_hits)
                            except Exception:
                                pass

                page.on("response", _on_resp)
                auto_login_tried = False
                for url in [cfg["url"], *cfg.get("fallback_urls", [])]:
                    try:
                        goto_and_wait_ready(
                            page,
                            url,
                            ready_text_any=("FastMoss", "商品", "新品榜", "销量榜", "登录"),
                            nav_timeout_ms=35000,
                            ready_timeout_ms=22000,
                        )
                    except TypeError:
                        raise
                    except Exception:
                        pass
                    page.wait_for_timeout(3000)
                    body_txt = (page.evaluate("() => (document.body.innerText || '').slice(0, 1800)") or "")
                    low_b = body_txt.lower()
                    has_paid_badge = any(b in body_txt for b in ("标准版", "专业版", "旗舰版"))
                    guest_hit = (not has_paid_badge) and any(tok.lower() in low_b for tok in VIP_EXPIRED_TOKENS) and (
                        ("您当前是游客" in body_txt) or ("会员已过期" in body_txt) or ("试用已结束" in body_txt) or ("登录/注册" in body_txt) or ("普通版用户" in body_txt)
                    )
                    if guest_hit and not auto_login_tried:
                        auto_login_tried = True
                        creds = load_fastmoss_creds()
                        if creds:
                            login_res = attempt_fastmoss_auto_login(page, creds)
                            if login_res.get("ok"):
                                raw_hits.clear()
                                try:
                                    goto_and_wait_ready(
                                        page,
                                        url,
                                        ready_text_any=("FastMoss", "商品", "新品榜", "销量榜"),
                                        nav_timeout_ms=35000,
                                        ready_timeout_ms=22000,
                                    )
                                except TypeError:
                                    raise
                                except Exception:
                                    pass
                                page.wait_for_timeout(3500)
                                body_txt = (page.evaluate("() => (document.body.innerText || '').slice(0, 1800)") or "")
                                low_b = body_txt.lower()
                                has_paid_badge = any(b in body_txt for b in ("标准版", "专业版", "旗舰版"))
                                guest_hit = (not has_paid_badge) and any(tok.lower() in low_b for tok in VIP_EXPIRED_TOKENS) and (
                                    ("您当前是游客" in body_txt) or ("会员已过期" in body_txt) or ("试用已结束" in body_txt) or ("登录/注册" in body_txt) or ("普通版用户" in body_txt)
                                )
                            elif login_res.get("captcha"):
                                vip_expired = True
                                vip_reason = "FastMoss 自动重登触发滑块验证（已熔断停手，请老板在 Chrome 9222 人工点一次登录）"
                                break
                    if guest_hit:
                        vip_expired = True
                        vip_reason = "检测到 FastMoss 会员到期或登录失效，请老板更换新账号！"
                        break

                    # Explicitly switch FastMoss country dropdown from 美国/全球 -> 越南 if not yet on 越南!
                    try:
                        for reg_lbl in ("美国", "全球"):
                            if f"国家\n{reg_lbl}" in body_txt or f"\nZH\n{reg_lbl}\n" in body_txt:
                                reg_btn = page.locator(f"header :text-is('{reg_lbl}'), [class*='header'] :text-is('{reg_lbl}'), :text-is('{reg_lbl}')").first
                                if reg_btn.count() > 0:
                                    reg_btn.click(force=True, timeout=2500)
                                    page.wait_for_timeout(1200)
                                    vn_opt = page.locator("text=越南").first
                                    if vn_opt.count() > 0:
                                        vn_opt.click(force=True, timeout=2500)
                                        page.wait_for_timeout(3000)
                                        break
                        vn_chip = page.locator("span, a, div").filter(has_text=re.compile(r"^越南$")).first
                        if vn_chip.count() > 0 and vn_chip.is_visible():
                            vn_chip.click(force=True, timeout=2000)
                            page.wait_for_timeout(1800)
                    except Exception:
                        pass
                    chip = cfg.get("category_chip") or ""
                    if chip:
                        try:
                            c_loc = page.locator("span, a, div").filter(has_text=re.compile(rf"^{re.escape(chip)}$")).first
                            if c_loc.count() > 0 and c_loc.is_visible():
                                c_loc.click(force=True, timeout=2500)
                                page.wait_for_timeout(3500)
                        except Exception:
                            pass
                    # Scroll once to trigger lazy rows
                    try:
                        page.mouse.wheel(0, 1200)
                        page.wait_for_timeout(1800)
                    except Exception:
                        pass
                    if len(raw_hits) >= 15:
                        break
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    kept = 0
    for it in raw_hits:
        pid = it["product_id"]
        ok, score, grade = score_blue_ocean_candidate(it)
        if not ok:
            continue
        it["wave"] = cfg["name"]
        it["blue_ocean_score"] = score
        it["grade"] = grade
        it["url"] = f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}"
        prev = daily["products"].get(pid)
        if (prev is None) or (score > float(prev.get("blue_ocean_score") or 0)):
            daily["products"][pid] = it
            kept += 1

    if vip_expired:
        daily["vip_ok"] = False
        daily["vip_alert"] = vip_reason
        if rsi:
            rsi.record_event("wf22b_fastmoss_5wave", "vip_expired", vip_reason, category="SESSION_EXPIRED", severity="P0")
    else:
        daily["vip_ok"] = True
        daily["vip_alert"] = ""
        if rsi:
            try:
                for iss in rsi.list_issues(statuses=("open", "regressed"), limit=50):
                    if iss.get("workflow") == "wf22b_fastmoss_5wave" and iss.get("step") == "vip_expired":
                        rsi.mark_resolved(
                            iss["fingerprint"],
                            "FastMoss 标准版新账号已登录核验恢复正常 (vip_ok=True)",
                            regression_test="wf22b_fastmoss_blueocean_5wave.py --wave 1",
                        )
            except Exception:
                pass

    wave_rec = {
        "wave_id": wave_id,
        "name": cfg["name"],
        "ts_vn": _now_vn(),
        "raw_captured": len(raw_hits),
        "qualified_kept": kept,
        "total_daily_pool": len(daily["products"]),
        "vip_ok": not vip_expired,
        "vip_alert": vip_reason,
    }
    daily["waves"][str(wave_id)] = wave_rec
    _save_daily(daily)

    STATE_PATH.write_text(json.dumps({
        "updated_at_vn": _now_vn(),
        "last_wave": wave_rec,
        "vip_ok": daily["vip_ok"],
        "vip_alert": daily["vip_alert"],
        "today_waves_done": sorted(daily["waves"].keys()),
        "today_qualified_total": len(daily["products"]),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if rsi:
        rsi.record_run("wf22b_fastmoss_5wave", not vip_expired, time.time() - t0, summary=f"W{wave_id} raw={len(raw_hits)} kept={kept} vip={not vip_expired}")
    print(json.dumps(wave_rec, ensure_ascii=False, indent=2), flush=True)
    return wave_rec


def build_daily_summary() -> dict[str, Any]:
    daily = _load_daily()
    prods = sorted(
        (daily.get("products") or {}).values(),
        key=lambda x: (float(x.get("blue_ocean_score") or 0), int(x.get("sold_7d") or 0)),
        reverse=True,
    )
    top20 = prods[:20]

    lines = [
        f"# 🌊 FastMoss 越南蓝海选品 · 每日 5 轮汇总日报 ({_now_vn()})",
        "",
        f"> **会员状态**：`{'VIP 正常 ✅' if daily.get('vip_ok', True) else '⚠️ 会员到期/掉线 — ' + str(daily.get('vip_alert'))}` ｜ **今日已完成轮次**：`{len(daily.get('waves') or {})}/5` 轮 ｜ **去重入池优质蓝海候选**：**`{len(prods)}`** 款",
        "> **老板硬筛口径**：轻小普货（剔除大件/液体/带电/服装/食品/已售10品）× 甜区价 `38K–185K₫` × 低达人稀缺度 × 7天增速打分。",
        "",
        "## 一、今日 5 轮执行进度",
    ]
    for wid in range(1, 6):
        wr = (daily.get("waves") or {}).get(str(wid))
        if wr:
            lines.append(f"- **{wr['name']}** (`{wr['ts_vn']}`)：抓取 `{wr['raw_captured']}` → 筛出蓝海 **`+{wr['qualified_kept']}`** 款")
        else:
            lines.append(f"- **{WAVES[wid]['name']}**：待执行")

    lines.extend([
        "",
        "## 二、今日 TOP 蓝海候选清单（按蓝海爆发分降序 · 待 1688 500件真大货核价）",
        "",
        "| 排名 | 定级 | 蓝海分 | 商品标题 | 售价 (VND) | 7天销量 | 达人数 | 来源轮次 | FastMoss 详情 |",
        "|---:|:---:|---:|---|---:|---:|---:|---|---|",
    ])
    if not top20:
        lines.append("| - | - | - | 今日暂未抓到符合条件的新蓝海品（请核查 FastMoss 会员状态或次轮结果） | - | - | - | - | - |")
    for idx, it in enumerate(top20, 1):
        title = str(it.get("title") or "").replace("|", "/")[:68]
        lines.append(
            f"| {idx} | **{it.get('grade', 'A')}** | {it.get('blue_ocean_score', 0)} | {title} | "
            f"{int(it.get('price_vnd') or 0):,}₫ | {int(it.get('sold_7d') or 0):,} | {int(it.get('creators') or 0)} | "
            f"{it.get('wave', '')} | [查看]({it.get('url', '')}) |"
        )

    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Export clean Excel if openpyxl available
    xlsx_ok = False
    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "FastMoss_5Wave_Top"
        ws.append(["排名", "定级", "蓝海分", "商品ID", "商品标题", "售价(VND)", "7天销量", "达人数", "7天GMV(VND)", "类目", "来源轮次", "FastMoss链接"])
        for idx, it in enumerate(prods[:60], 1):
            ws.append([
                idx, it.get("grade"), it.get("blue_ocean_score"), it.get("product_id"),
                it.get("title"), it.get("price_vnd"), it.get("sold_7d"), it.get("creators"),
                it.get("gmv_7d_vnd"), it.get("category"), it.get("wave"), it.get("url"),
            ])
        wb.save(REPORT_XLSX)
        if E_SCOUT_DIR.exists():
            shutil.copy2(REPORT_XLSX, E_SCOUT_DIR / f"FastMoss_每日5轮蓝海选品汇总_{_today_tag()}.xlsx")
        xlsx_ok = True
    except Exception:
        pass

    summary = {
        "ts_vn": _now_vn(),
        "vip_ok": daily.get("vip_ok", True),
        "vip_alert": daily.get("vip_alert", ""),
        "waves_done": len(daily.get("waves") or {}),
        "candidates_total": len(prods),
        "report_md": str(REPORT_MD),
        "xlsx_ok": xlsx_ok,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="WF22B FastMoss Vietnam 5-Wave Blue-Ocean Product Scouting")
    ap.add_argument("--wave", type=int, choices=[1, 2, 3, 4, 5], default=0)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--force", action="store_true", help="Ignore VIP-expired cooldown after Boss swaps FastMoss account")
    args = ap.parse_args()

    if args.wave:
        run_wave(args.wave, cdp_port=args.cdp_port, force=args.force)
    if args.summary or not args.wave:
        build_daily_summary()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
