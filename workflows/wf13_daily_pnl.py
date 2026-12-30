"""WF13 Daily P&L (read-only) for Kim Cát Tâm Điện via CDP 9223.

Opens a NEW tab on the existing 9223 Chrome, reads:
  - Data Compass overview (default = yesterday, T-1): GMV / orders / customers
  - Homepage 7-day KPIs
  - GMV Max dashboard (seller-vn.tiktok.com/ads-creation/dashboard): cost / revenue / ROI (+ daily series from XHR if available)
  - Affiliate homepage: 7-day affiliate GMV + estimated commission
Combines with config/sku_costs.json (profit_engine) to estimate fees, COGS, net profit.
Writes config/pnl_latest.json + config/pnl_latest.md, then shares to tri-agent hub.
NEVER clicks any mutating control. Tab is closed at the end.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
import profit_engine as PE  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SHOP = "Kim Cát Tâm Điện"
SHOP_ID = "7494953502464379278"
OUT_JSON = ROOT / "config" / "pnl_latest.json"
OUT_MD = ROOT / "config" / "pnl_latest.md"
DEBUG_DIR = ROOT / "config" / "logs" / "wf13"
URLS = {
    "compass": "https://seller-vn.tiktok.com/compass/data-overview?shop_region=VN",
    "home": "https://seller-vn.tiktok.com/homepage?shop_region=VN",
    "ads": "https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN",
    "aff": f"https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&shop_id={SHOP_ID}",
}


_UNIT_MULT = [
    ("百万", 1_000_000.0),
    ("triệu", 1_000_000.0),
    ("tr", 1_000_000.0),
    ("m", 1_000_000.0),
    ("tỷ", 1_000_000_000.0),
    ("ty", 1_000_000_000.0),
    ("b", 1_000_000_000.0),
    ("亿", 100_000_000.0),
    ("万", 10_000.0),
    ("千", 1_000.0),
    ("k", 1_000.0),
]


def _unit_multiplier(token: str) -> float | None:
    t = token.strip().replace("₫", "").replace("VND", "").replace("+", "").replace(" ", "").lower()
    for suf, mult in _UNIT_MULT:
        if t == suf:
            return mult
    return None


def num(s: str | None) -> float | None:
    """Parse VN/EN/ZH formatted numbers: '1.176.598' / '2,014,862' / '2.17' / '12,51' / '2.9M' / '2.9百万' / '706Tr₫'."""
    if s is None:
        return None
    raw = s.strip().replace("\u00a0", " ").replace("₫", "").replace("VND", "").replace("+", "").strip()
    if not raw:
        return None
    mult = 1.0
    low = raw.lower()
    for suf, m in _UNIT_MULT:
        if low.endswith(suf) and len(raw) > len(suf):
            cand = raw[:-len(suf)].strip()
            if re.fullmatch(r"[\d.,]+", cand):
                raw = cand
                mult = m
                break
    s_clean = raw.replace(" ", "")
    val: float | None = None
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s_clean):
        val = float(s_clean.replace(".", ""))
    elif re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s_clean):
        val = float(s_clean.replace(",", ""))
    elif re.fullmatch(r"\d+,\d{1,2}", s_clean):
        val = float(s_clean.replace(",", "."))
    else:
        try:
            val = float(s_clean)
        except ValueError:
            return None
    return val * mult


def after(lines: list[str], label: str, skip: int = 0) -> float | None:
    """Return first numeric line after the line equal to label, honoring split-line unit suffixes (e.g. '2.9' + '百万')."""
    for i, ln in enumerate(lines):
        if ln.strip() == label:
            start = i + 1 + skip
            end = min(len(lines), i + 6 + skip)
            for j in range(start, end):
                v = num(lines[j])
                if v is not None:
                    if j + 1 < len(lines):
                        m_next = _unit_multiplier(lines[j + 1])
                        if m_next is not None and v < 10_000:
                            v *= m_next
                    return v
    return None


def parse_compass(t: str) -> dict:
    L = [x.strip() for x in t.splitlines() if x.strip()]
    m = re.search(r"(\d{4}/\d{2}/\d{2}) - (\d{4}/\d{2}/\d{2})", t)
    return {"range": m.group(0) if m else None, "gmv": after(L, "GMV"), "orders": after(L, "订单数"),
            "sku_orders": after(L, "SKU 订单数"), "customers": after(L, "客户数"),
            "visitors": after(L, "商品访客数"), "affiliate_video_gmv": _gmv_after(t, "联盟 | （贡献度")}


def _gmv_after(t: str, key: str):
    flat = " | ".join(x.strip() for x in t.splitlines() if x.strip())
    m = re.search(r"视频 \| 查看数据分析 \| ([\d\.]+)₫", flat)
    return num(m.group(1)) if m else None


def parse_home(t: str) -> dict:
    L = [x.strip() for x in t.splitlines() if x.strip()]
    return {"gmv_7d": after(L, "GMV"), "customers_7d": after(L, "客户数"), "sku_orders_7d": after(L, "SKU 订单数"),
            "visitors_7d": after(L, "访客数")}


def parse_ads(t: str) -> dict:
    L = [x.strip() for x in t.splitlines() if x.strip()]
    m = re.search(r"(\d{4}[-/]\d{2}[-/]\d{2})\s*-\s*(\d{4}[-/]\d{2}[-/]\d{2})", t)
    rng = m.group(0).replace("/", "-") if m else None
    bal = None
    for idx_l, ln in enumerate(L):
        if any(k in ln for k in ("可用余额", "账户余额", "Available balance", "Số dư khả dụng")):
            for probe in L[idx_l : idx_l + 4]:
                mb = re.search(r"([\d,.]+)\s*(?:₫|đ|VND)", probe, re.IGNORECASE)
                if mb:
                    v = num(mb.group(1))
                    if v is not None:
                        bal = v
                        break
            if bal is not None:
                break
    if bal is None:
        bal = after(L, "可用余额:")
    return {"range": rng, "cost": after(L, "成本"), "sku_orders": after(L, "SKU 订单数"),
            "revenue": after(L, "总收入"), "roi": after(L, "ROI"), "balance": bal}


def parse_aff(t: str) -> dict:
    L = [x.strip() for x in t.splitlines() if x.strip()]
    return {"aff_gmv_7d": after(L, "达人归因 GMV"), "aff_comm_7d": after(L, "预计佣金"),
            "aff_units_7d": after(L, "达人归因成交件数"), "aff_refund_7d": after(L, "退款金额")}


def _walk_series(obj, found: list):
    """Find lists of dicts that look like daily stat rows (have a date + cost-like key)."""
    if isinstance(obj, list) and obj and all(isinstance(x, dict) for x in obj[:3]):
        keys = set(obj[0].keys())
        flat = json.dumps(obj[0])[:400]
        if re.search(r"20\d\d-\d\d-\d\d", flat) and re.search(r"cost|spend", flat, re.I):
            found.append(obj)
    if isinstance(obj, dict):
        for v in obj.values():
            _walk_series(v, found)
    elif isinstance(obj, list):
        for v in obj:
            _walk_series(v, found)


def _merge_chart_daily(daily: dict, payload: dict, kind: str) -> None:
    """Extract exact per-day series from TikTok Ads `post_overview_stat` / `post_shop_overview_stat` JSON."""
    chart = ((payload or {}).get("data") or {}).get("chart") or {}
    cats = chart.get("categories") or []
    series = chart.get("series") or []
    if not cats or not series:
        return
    smap = {str(s.get("name") or ""): (s.get("data") or []) for s in series if isinstance(s, dict)}
    for idx, dt in enumerate(cats):
        ds = str(dt or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ds):
            continue
        rec = daily.setdefault(ds, {})
        def _val(key: str):
            arr = smap.get(key)
            if not arr or idx >= len(arr):
                return None
            return num(str(arr[idx]))
        if kind == "ads":
            c = _val("stats_total_cost")
            rev = _val("onsite_roi2_shopping_value")
            ords = _val("onsite_roi2_shopping_sku")
            roi = _val("onsite_roi2_total_cost_shopping")
            if c is not None:
                rec["cost"] = c
            if rev is not None:
                rec["revenue"] = rev
            if ords is not None:
                rec["ad_orders"] = ords
            if roi is not None:
                rec["roi"] = roi
        elif kind == "shop":
            sgmv = _val("overall_onsite_shopping_value")
            sord = _val("overall_onsite_order_count")
            if sgmv is not None:
                rec["shop_gmv"] = sgmv
            if sord is not None:
                rec["shop_orders"] = sord


def scrape() -> dict:
    """Single-tab calm read-only scrape under cdp_lock (ZERO multi-subprocess tab-flashing storm!)."""
    from playwright.sync_api import sync_playwright
    from cdp_lock import cdp_is_up, goto_and_wait_ready, has_captcha, human_pause

    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    parsers = {"compass": parse_compass, "home": parse_home, "ads": parse_ads, "aff": parse_aff}
    res: dict = {}
    daily_captured: dict = {}
    port = 9222 if cdp_is_up(9222, timeout=1.5) else 9223
    ready_anchors = {
        "compass": ("GMV", "订单数", "访客"),
        "home": ("GMV", "访客", "订单"),
        # NEVER include "GMV Max" here — it matches the top header button "创建 GMV Max 广告" BEFORE the balance/KPI cards load!
        "ads": ("可用余额", "Available balance", "成本", "总收入"),
        "aff": ("达人", "佣金", "联盟", "GMV"),
    }

    with acquire_cdp_lock("WF13_DAILY_PNL", wait_timeout_s=120, port=port):
        with sync_playwright() as p:
            browser = None
            last_err = None
            for _att in range(1, 4):
                try:
                    browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=25000)
                    break
                except Exception as _ce:
                    last_err = _ce
                    time.sleep(2.5 * _att)
            if browser is None:
                raise RuntimeError(f"wf13 connect_over_cdp({port}) failed: {last_err}")
            ctx = browser.contexts[0]
            page = ctx.new_page()
            try:
                def _on_resp(resp):
                    u = resp.url or ""
                    if "post_overview_stat" in u:
                        try:
                            _merge_chart_daily(daily_captured, resp.json(), "ads")
                        except Exception:
                            pass
                    elif "post_shop_overview_stat" in u:
                        try:
                            _merge_chart_daily(daily_captured, resp.json(), "shop")
                        except Exception:
                            pass

                page.on("response", _on_resp)
                for idx, (key, url) in enumerate(URLS.items()):
                    if idx > 0:
                        human_pause(2.0, 3.5, page=page)
                    print(f"[wf13] -> {key} (CDP {port}, single calm tab)", flush=True)
                    rd = goto_and_wait_ready(
                        page,
                        url,
                        ready_text_any=ready_anchors.get(key, ()),
                        min_text_len=80,
                        nav_timeout_ms=65000,
                        ready_timeout_ms=32000,
                        settle_ms=1800,
                        retries=1,
                        workflow="wf13_daily_pnl",
                        step=f"read_{key}",
                    )
                    if rd.get("captcha") or has_captcha(page):
                        print(f"[wf13 HALT] CAPTCHA on {key} -> aborting cleanly!", flush=True)
                        res[key] = {"error": "captcha_halt"}
                        break
                    txt = ""
                    try:
                        txt = page.inner_text("body") or ""
                    except Exception:
                        txt = ""
                    extra_hdr = ""
                    if key == "ads":
                        try:
                            inps = page.evaluate("() => Array.from(document.querySelectorAll('input')).map(i => (i.value||'').trim()).filter(v => /^20\\d\\d[-/]\\d\\d[-/]\\d\\d$/.test(v))")
                            if len(inps) >= 2:
                                extra_hdr = f"{inps[0]} - {inps[1]}\n"
                        except Exception:
                            pass
                        if daily_captured:
                            (DEBUG_DIR / "ads_daily.json").write_text(json.dumps(daily_captured, ensure_ascii=False, indent=2), encoding="utf-8")
                    (DEBUG_DIR / f"{key}.txt").write_text(page.url + "\n" + extra_hdr + txt, encoding="utf-8")
                    res[key] = parsers[key](extra_hdr + txt) if rd.get("ready") else {"error": rd.get("reason", "not_ready")}
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    # Enrich exact daily GMV Max ad spend/revenue/orders from B-shop Official Marketing API v1.3 first (0 browser flake!)
    try:
        eng_dir = str(ROOT / "engine")
        if eng_dir not in sys.path:
            sys.path.insert(0, eng_dir)
        import tiktok_marketing_api_client as tt_api
        api_daily = tt_api.get_daily_ads_series(days=8)
        for ds, arec in (api_daily or {}).items():
            rec = daily_captured.setdefault(ds, {})
            rec["cost"] = arec.get("cost")
            rec["revenue"] = arec.get("revenue")
            rec["ad_orders"] = arec.get("ad_orders")
            rec["roi"] = arec.get("roi")
            rec["ads_source"] = "official_marketing_api_v1.3"
        if api_daily:
            ads_sec = res.setdefault("ads", {})
            dates_sorted = sorted(api_daily.keys())
            tot_c = sum(float(v.get("cost") or 0) for v in api_daily.values())
            tot_r = sum(float(v.get("revenue") or 0) for v in api_daily.values())
            tot_o = sum(float(v.get("ad_orders") or 0) for v in api_daily.values())
            ads_sec["range"] = f"{dates_sorted[0]} - {dates_sorted[-1]}"
            ads_sec["cost"] = float(round(tot_c))
            ads_sec["revenue"] = float(round(tot_r))
            ads_sec["sku_orders"] = float(round(tot_o))
            ads_sec["roi"] = round(tot_r / tot_c, 2) if tot_c > 0 else 0.0
            ads_sec["data_source"] = "official_marketing_api_v1.3"
            print(f"[wf13] Official Marketing API v1.3 daily series merged ({len(api_daily)} days, cost={tot_c:,.0f}₫, rev={tot_r:,.0f}₫)", flush=True)
    except Exception as api_exc:
        print(f"[wf13] Official API ads enrichment skipped (using XHR fallback): {api_exc}", flush=True)

    res["ads_daily"] = daily_captured
    return res


def fetch_one(key: str) -> None:
    """Single-key read-only fetch using goto_and_wait_ready under cdp_lock (kept for CLI compatibility)."""
    from playwright.sync_api import sync_playwright
    from cdp_lock import cdp_is_up, goto_and_wait_ready
    url = URLS[key]
    port = 9222 if cdp_is_up(9222, timeout=1.5) else 9223
    daily_captured: dict = {}
    with acquire_cdp_lock(f"WF13_ONE_{key}", wait_timeout_s=90, port=port):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=15000)
            ctx = browser.contexts[0]
            page = ctx.new_page()
            if key == "ads":
                def _on_resp(resp):
                    u = resp.url or ""
                    if "post_overview_stat" in u:
                        try:
                            _merge_chart_daily(daily_captured, resp.json(), "ads")
                        except Exception:
                            pass
                    elif "post_shop_overview_stat" in u:
                        try:
                            _merge_chart_daily(daily_captured, resp.json(), "shop")
                        except Exception:
                            pass
                page.on("response", _on_resp)
            print(f"[wf13] -> {key} (CDP {port})", flush=True)
            try:
                goto_and_wait_ready(page, url, min_text_len=80, nav_timeout_ms=40000, ready_timeout_ms=26000, settle_ms=1800, retries=0, workflow="wf13_daily_pnl", step=f"one_{key}")
                txt = page.inner_text("body") or ""
                extra_hdr = ""
                if key == "ads":
                    try:
                        inps = page.evaluate("() => Array.from(document.querySelectorAll('input')).map(i => (i.value||'').trim()).filter(v => /^20\\d\\d[-/]\\d\\d[-/]\\d\\d$/.test(v))")
                        if len(inps) >= 2:
                            extra_hdr = f"{inps[0]} - {inps[1]}\n"
                    except Exception:
                        pass
                    if daily_captured:
                        (DEBUG_DIR / "ads_daily.json").write_text(json.dumps(daily_captured, ensure_ascii=False, indent=2), encoding="utf-8")
                (DEBUG_DIR / f"{key}.txt").write_text(page.url + "\n" + extra_hdr + txt, encoding="utf-8")
            finally:
                try:
                    page.close()
                except Exception:
                    pass


def _extract_daily(series: list) -> dict:
    out = {}
    for rows in series:
        for r in rows:
            s = json.dumps(r)
            d = re.search(r"(20\d\d-\d\d-\d\d)", s)
            if not d:
                continue
            flat = {k.lower(): v for k, v in _flatten(r).items()}
            cost = next((num(str(v)) for k, v in flat.items() if k.endswith("cost") or k.endswith("spend")), None)
            rev = next((num(str(v)) for k, v in flat.items() if "revenue" in k or "gross" in k), None)
            if cost is not None:
                out.setdefault(d.group(1), {"cost": cost, "revenue": rev})
    return out


def _flatten(d, pre=""):
    o = {}
    for k, v in d.items():
        if isinstance(v, dict):
            o.update(_flatten(v, f"{pre}{k}."))
        else:
            o[f"{pre}{k}"] = v
    return o


def build_pnl(raw: dict) -> dict:
    rows = [r for r in PE.run(write=False, shop="Kim Cát")]
    ok = [r for r in rows if r["status"] == "ok"]
    c = raw.get("compass", {})
    ads = raw.get("ads", {})
    aff = raw.get("aff", {})
    vn_today_date = datetime.now(VN_TZ).date()
    today_iso = vn_today_date.isoformat()
    yday = (vn_today_date - timedelta(days=1)).isoformat()
    report_date = yday
    compass_date: str | None = None
    if c.get("range"):
        m_dt = re.match(r"(\d{4})/(\d{2})/(\d{2})\s*-\s*(\d{4})/(\d{2})/(\d{2})", str(c["range"]))
        if m_dt and m_dt.group(1, 2, 3) == m_dt.group(4, 5, 6):
            compass_date = f"{m_dt.group(1)}-{m_dt.group(2)}-{m_dt.group(3)}"
    notes = []
    # CRITICAL FIX: Never assign Compass TODAY (e.g. 08:30 VN partial 5 orders) into YESTERDAY's closed-day P&L!
    if compass_date == yday:
        gmv = c.get("gmv")
        orders = c.get("orders")
    else:
        gmv = None
        orders = None
        if compass_date:
            notes.append(f"compass range was {compass_date} (not closed-day {yday}); ignored for {yday} GMV/orders to prevent cross-day mismatch")
        else:
            notes.append(f"compass range missing/unverified; ignored for {yday} GMV/orders to prevent cross-day mismatch")
    # daily ad cost: ONLY use exact closed-day XHR daily series (`post_overview_stat`) for yday.
    # Multi-day dashboard pro-rated average is recorded separately as reference only and NEVER blended into exact yday net_profit_est!
    daily = raw.get("ads_daily", {})
    ad_cost = ad_rev = None
    ad_cost_prorated_ref = None
    day_rec = daily.get(yday)
    if day_rec and day_rec.get("cost") is not None:
        ad_cost = round(float(day_rec["cost"]))
        ad_rev = round(float(day_rec["revenue"])) if day_rec.get("revenue") is not None else None
        notes.append(f"ad cost EXACT from post_overview_stat daily series ({yday})")
        # Prefer full closed-day shop_overview_stat when Compass was missing/off-date or clearly partial.
        # RSI Guard (2026-12-31): Right after midnight VN, `post_shop_overview_stat` can briefly report 0₫/0 orders
        # while official Marketing API v1.3 already reports verified positive `ad_revenue` (e.g. 881,912₫ / 27 orders).
        # NEVER accept unsettled 0₫ shop_gmv when verified ad_revenue > 0 (prevents bogus -ad_cost 100% loss reports!).
        shop_gmv_raw = day_rec.get("shop_gmv")
        shop_ord_raw = day_rec.get("shop_orders")
        unsettled_zero_shop = (
            shop_gmv_raw is not None
            and float(shop_gmv_raw) <= 0.0
            and ((ad_rev is not None and float(ad_rev) > 0.0) or (day_rec.get("ad_orders") and float(day_rec["ad_orders"]) > 0.0))
        )
        if unsettled_zero_shop:
            notes.append(
                f"ignored unsettled post_shop_overview_stat 0₫ for {yday} because verified ad_revenue={ad_rev or 0:,.0f}₫ (>0); waiting for shop GMV settlement"
            )
        elif shop_gmv_raw is not None and (gmv is None or (shop_ord_raw and (orders or 0) < float(shop_ord_raw) * 0.6)):
            notes.append(f"shop GMV/orders reconciled from post_shop_overview_stat ({yday}: {shop_ord_raw} orders / {shop_gmv_raw:,.0f}₫ vs compass {orders}/{gmv})")
            gmv = float(shop_gmv_raw)
            orders = float(shop_ord_raw) if shop_ord_raw is not None else orders
    elif ads.get("cost") and ads.get("range"):
        parts = re.findall(r"\d{4}-\d{2}-\d{2}", ads["range"])
        if len(parts) >= 2:
            ndays = max(1, (date.fromisoformat(parts[1]) - date.fromisoformat(parts[0])).days + 1)
            ad_cost_prorated_ref = round(ads["cost"] / ndays)
            notes.append(f"exact daily ad_cost missing for {yday}; dashboard {ads['range']} multi-day avg {ad_cost_prorated_ref:,.0f}₫/day kept as reference only (not used as yday ad_cost)")
    ad_roi = round(ad_rev / ad_cost, 2) if ad_cost and ad_rev else (day_rec.get("roi") if isinstance(day_rec, dict) and day_rec.get("roi") is not None else None)
    today_live = dict(daily.get(today_iso) or {})
    today_live["date"] = today_iso
    if today_live.get("shop_gmv") is None and compass_date == today_iso and c.get("gmv") is not None:
        today_live["shop_gmv"] = float(c["gmv"])
        today_live["shop_orders"] = float(c["orders"]) if c.get("orders") is not None else None
    if today_live.get("shop_gmv") and today_live.get("shop_orders"):
        today_live["aov"] = round(float(today_live["shop_gmv"]) / max(1.0, float(today_live["shop_orders"])))
    # CRITICAL FIX: Use `gmv is None` (NEVER `not gmv`), so legitimate 0₫ closed-day revenue is never overwritten by cache!
    if gmv is None and OUT_JSON.exists():
        try:
            prev_pnl = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            if isinstance(prev_pnl, dict) and prev_pnl.get("date") == yday and prev_pnl.get("shop") == SHOP and prev_pnl.get("gmv") is not None:
                gmv = prev_pnl.get("gmv")
                orders = prev_pnl.get("orders")
                ad_cost = ad_cost if ad_cost is not None else prev_pnl.get("ad_cost")
                ad_rev = ad_rev if ad_rev is not None else prev_pnl.get("ad_revenue")
                ad_roi = ad_roi if ad_roi is not None else prev_pnl.get("ad_roi")
                notes.append(f"preserved same-day ({yday}) valid closed-day GMV/orders after transient empty scrape")
        except Exception:
            pass
    # affiliate commission: explicitly distinguish missing (`None`) from verified zero (`0`)!
    aff_rate = (aff.get("aff_comm_7d") / aff["aff_gmv_7d"]) if (aff.get("aff_comm_7d") is not None and aff.get("aff_gmv_7d")) else None
    aff_gmv_day = c.get("affiliate_video_gmv") if compass_date == yday else None
    if aff_gmv_day is not None and aff_rate is not None:
        affiliate_comm = round(float(aff_gmv_day) * float(aff_rate))
    elif gmv == 0 and orders == 0:
        affiliate_comm = 0
    else:
        affiliate_comm = None
        notes.append("affiliate_comm missing (compass yday affiliate_video_gmv or 7d aff_rate unavailable -> kept None, not coerced to 0)")
    platform_fee = round(float(gmv) * 0.20 + float(orders) * 3000) if (gmv is not None and orders is not None) else None
    notes.append("platform_fee = GMV×20% (blend of 19%/21.5%) + 3,000₫/order")
    cogs = None
    if ok and gmv is not None:
        ratio = sum(r["landed_cost_vnd"] for r in ok) / sum(r["price_vnd"] for r in ok)
        cogs = round(float(gmv) * ratio)
        notes.append(f"COGS from landed-cost/price ratio {ratio:.2%} of {len(ok)} costed SKUs")
    elif not ok:
        notes.append("COGS UNKNOWN: Kim Cát unit_cost_rmb missing in config/sku_costs.json -> net_profit_est kept None")
    missing_for_net = [
        k for k, v in (
            ("gmv", gmv),
            ("orders", orders),
            ("ad_cost", ad_cost),
            ("platform_fee", platform_fee),
            ("cogs_est", cogs),
            ("affiliate_comm", affiliate_comm),
        )
        if v is None
    ]
    net = None
    if not missing_for_net:
        net = round(float(gmv) - float(platform_fee) - float(ad_cost) - float(affiliate_comm) - float(cogs))
    else:
        notes.append(f"net_profit_est kept None due to missing components: {missing_for_net}")
    return {"date": report_date, "generated": datetime.now().isoformat(timespec="seconds"), "shop": SHOP,
            "compass_range": c.get("range"), "gmv": gmv, "orders": orders,
            "aov": round(gmv / orders) if (gmv is not None and orders) else None, "ad_cost": ad_cost,
            "ad_cost_prorated_ref": ad_cost_prorated_ref, "ad_revenue": ad_rev,
            "ad_roi": ad_roi, "affiliate_comm": affiliate_comm,
            "affiliate_rate_used": round(aff_rate, 4) if aff_rate is not None else None,
            "platform_fee": platform_fee, "cogs_est": cogs, "net_profit_est": net,
            "net_profit_is_pre_cogs": cogs is None, "missing_components": missing_for_net, "notes": notes,
            "context": {"home_7d": raw.get("home"), "ads_dashboard": ads, "affiliate_7d": aff,
                        "ads_daily": daily, "today_live": today_live}}


class PnlSanityError(ValueError):
    """Raised when scraped P&L violates mathematical sanity gates (refuses to emit pnl_latest.md)."""


def validate_pnl_sanity(p: dict) -> tuple[bool, list[str]]:
    """Hard sanity gate for ORD_20261226_010 ②:
    1) Single-day GMV MUST NEVER exceed 7-day shop GMV (`home_7d.gmv_7d`).
    2) Single-day orders MUST NEVER exceed 7-day SKU orders (`home_7d.sku_orders_7d`) when orders > 0.
    3) Single-day Compass GMV contradicting closed-day `post_shop_overview_stat` (`shop_gmv`) by >2.5x AND >500,000₫ is rejected.
    4) Impossible AOV (>500,000₫ for a low-ticket 19K-107K store) is rejected unless manually audited.
    """
    errors: list[str] = []
    gmv = p.get("gmv")
    orders = p.get("orders")
    aov = p.get("aov")
    ctx = p.get("context") or {}
    h7 = ctx.get("home_7d") or {}
    gmv_7d = h7.get("gmv_7d")
    orders_7d = h7.get("sku_orders_7d")
    if gmv is not None and gmv_7d is not None and float(gmv_7d) > 0:
        if float(gmv) > float(gmv_7d):
            errors.append(
                f"1d_gmv ({float(gmv):,.0f}₫) > 7d_gmv ({float(gmv_7d):,.0f}₫) — impossible single-day > 7-day total"
            )
    if orders is not None and orders_7d is not None and float(orders_7d) > 0:
        if float(orders) > float(orders_7d):
            errors.append(
                f"1d_orders ({float(orders):.0f}) > 7d_sku_orders ({float(orders_7d):.0f})"
            )
    daily = ctx.get("ads_daily") or {}
    day_rec = daily.get(str(p.get("date") or "")) or {}
    shop_gmv = day_rec.get("shop_gmv")
    if gmv is not None and shop_gmv is not None and float(shop_gmv) > 0:
        if float(gmv) > max(float(shop_gmv) * 2.5, float(shop_gmv) + 500_000):
            errors.append(
                f"1d_gmv ({float(gmv):,.0f}₫) diverges >2.5x from post_shop_overview_stat ({float(shop_gmv):,.0f}₫)"
            )
    if aov is not None and float(aov) > 500_000:
        errors.append(
            f"aov ({float(aov):,.0f}₫) exceeds 500,000₫ sanity ceiling for low-ticket store"
        )
    ad_rev_chk = p.get("ad_revenue")
    if gmv is not None and ad_rev_chk is not None and float(ad_rev_chk) > 50_000:
        if float(gmv) < float(ad_rev_chk) * 0.5:
            errors.append(
                f"1d_gmv ({float(gmv):,.0f}₫) < 50% of verified 1d ad_revenue ({float(ad_rev_chk):,.0f}₫) — unsettled shop GMV"
            )
    return (len(errors) == 0), errors


def write_md(p: dict, out_path: Path | None = None) -> str:
    ok_sanity, sanity_errs = validate_pnl_sanity(p)
    if not ok_sanity:
        raise PnlSanityError("P&L sanity gate FAILED (refused to emit pnl_latest.md): " + " | ".join(sanity_errs))
    f = lambda v: "n/a" if v is None else (f"{v:,.0f}₫" if isinstance(v, (int, float)) and abs(v) >= 100 else str(v))
    a = p["context"]["ads_dashboard"]; h = p["context"]["home_7d"] or {}; af = p["context"]["affiliate_7d"] or {}
    md = f"""# Daily P&L — {p['shop']} — {p['date']}

| Metric | Value |
|---|---|
| GMV | {f(p['gmv'])} |
| Orders | {p['orders']} |
| AOV | {f(p['aov'])} |
| GMV Max ad cost | {f(p['ad_cost'])} |
| GMV Max ad revenue | {f(p['ad_revenue'])} |
| Ad ROI | {p['ad_roi']} |
| Affiliate commission (est) | {f(p['affiliate_comm'])} |
| Platform fee (est) | {f(p['platform_fee'])} |
| COGS (est) | {f(p['cogs_est'])} |
| **Net profit (est{', PRE-COGS' if p['net_profit_is_pre_cogs'] else ''})** | **{f(p['net_profit_est'])}** |

Context: home 7d GMV {f(h.get('gmv_7d'))}, SKU orders {h.get('sku_orders_7d')}; GMV Max {a.get('range')}: cost {f(a.get('cost'))}, revenue {f(a.get('revenue'))}, ROI {a.get('roi')}, balance {f(a.get('balance'))}; affiliate 7d GMV {f(af.get('aff_gmv_7d'))}, est. commission {f(af.get('aff_comm_7d'))}.

Notes:
""" + "\n".join(f"- {n}" for n in p["notes"]) + "\n"
    (out_path or OUT_MD).write_text(md, encoding="utf-8")
    return md


def main():
    raw = scrape()
    pnl = build_pnl(raw)
    # Guard: do NOT overwrite a valid same-day pnl_latest.json with a completely empty sidebar-only scrape!
    ctx_live = pnl.get("context") or {}
    all_blank = (
        not (ctx_live.get("ads_daily") or {})
        and (ctx_live.get("ads_dashboard") or {}).get("balance") is None
        and (ctx_live.get("home_7d") or {}).get("gmv_7d") is None
        and (ctx_live.get("affiliate_7d") or {}).get("aff_gmv_7d") is None
    )
    if all_blank and OUT_JSON.exists():
        print("[wf13 WARN] All 4 pages returned empty sidebar-only scrapes; preserving existing pnl_latest.json!", flush=True)
        return
    ok_sanity, sanity_errs = validate_pnl_sanity(pnl)
    if not ok_sanity:
        anom_p = ROOT / "config" / "pnl_sanity_error_latest.json"
        anom_p.write_text(
            json.dumps(
                {
                    "detected_at": datetime.now().isoformat(timespec="seconds"),
                    "errors": sanity_errs,
                    "rejected_pnl": pnl,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"[wf13 SANITY ERROR] Refused to write pnl_latest.md/json: {' | '.join(sanity_errs)}", flush=True)
        raise PnlSanityError(" | ".join(sanity_errs))
    OUT_JSON.write_text(json.dumps(pnl, ensure_ascii=False, indent=2), encoding="utf-8")
    # Low ad-balance watchdog (<500K VND -> persist alert state + 4h rate-limited Hub strong alert)
    try:
        bal = ((pnl.get("context") or {}).get("ads_dashboard") or {}).get("balance")
        if bal is not None:
            bal_vnd = int(round(float(bal)))
            alert_p = ROOT / "config" / "ad_balance_alert_state.json"
            prev = json.loads(alert_p.read_text(encoding="utf-8")) if alert_p.exists() else {}
            last_alert_ts = float(prev.get("last_alert_ts") or 0)
            is_low = bal_vnd < 500_000
            now_ts = time.time()
            if is_low and (now_ts - last_alert_ts) >= 14400:
                sys.path.insert(0, str(ROOT / "tri_agent_hub"))
                import hub_core  # noqa: E402
                hub_core.post_message(
                    "antigravity",
                    "all",
                    f"🚨 [WF13 广告余额低水位告警] Kim Cát Tâm Điện 可用余额仅剩 {bal_vnd:,}₫ (< 500,000₫ 预警线)，请尽快充值防大促断粮！",
                    topic="🚨 广告余额低于50万₫强告警",
                    channel="general",
                )
                last_alert_ts = now_ts
            alert_p.write_text(
                json.dumps(
                    {
                        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "ad_balance_vnd": bal_vnd,
                        "low_balance_threshold_vnd": 500_000,
                        "low_balance_alert": is_low,
                        "last_alert_ts": last_alert_ts,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    except Exception:
        pass
    print(write_md(pnl))
    if "--no-share" not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / "tri_agent_hub" / "hub_cli.py"), "share", "--name", f"Daily P&L {pnl['date']}",
                        "--author", "antigravity", "--path", str(OUT_MD), "--summary",
                        f"GMV {pnl['gmv']} / orders {pnl['orders']} / ad {pnl['ad_cost']} / net est {pnl['net_profit_est']}"], check=False)


if __name__ == "__main__":
    if "--one" in sys.argv:
        fetch_one(sys.argv[sys.argv.index("--one") + 1])
    else:
        main()
