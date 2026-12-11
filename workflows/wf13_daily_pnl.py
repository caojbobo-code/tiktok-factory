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
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
import profit_engine as PE  # noqa: E402

SHOP = "Kim Cát Tâm Điện"
SHOP_ID = "7494953502464379278"
OUT_JSON = ROOT / "config" / "pnl_latest.json"
OUT_MD = ROOT / "config" / "pnl_latest.md"
DEBUG_DIR = ROOT / "config" / "logs" / "wf13"
URLS = {
    "compass": "https://seller-vn.tiktok.com/compass/data-overview?shop_region=VN",
    "home": "https://seller-vn.tiktok.com/homepage?shop_region=VN",
    "ads": "https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1",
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
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s*-\s*(\d{4}-\d{2}-\d{2})", t)
    return {"range": m.group(0) if m else None, "cost": after(L, "成本"), "sku_orders": after(L, "SKU 订单数"),
            "revenue": after(L, "总收入"), "roi": after(L, "ROI"), "balance": after(L, "可用余额:")}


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


def scrape() -> dict:
    from playwright.sync_api import sync_playwright
    """Each page fetched in its own short-lived subprocess (the 9223 Chrome host occasionally
    terminates long-lived CDP clients); retried up to 3x, then parsed from the saved text."""
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    parsers = {"compass": parse_compass, "home": parse_home, "ads": parse_ads, "aff": parse_aff}
    res: dict = {}
    for key in URLS:
        f = DEBUG_DIR / f"{key}.txt"
        t0 = time.time()
        for attempt in range(3):
            subprocess.run([sys.executable, str(Path(__file__)), "--one", key], check=False, timeout=900)
            if f.exists() and f.stat().st_mtime >= t0:
                break
            print(f"[wf13] {key} attempt {attempt + 1} produced no data, retrying", flush=True)
        if f.exists() and f.stat().st_mtime >= t0:
            res[key] = parsers[key](f.read_text(encoding="utf-8"))
        else:
            res[key] = {"error": "fetch failed after 3 attempts"}
    res["ads_daily"] = {}
    return res


def fetch_one(key: str) -> None:
    """Strictly read-only fetch in an isolated tab on CDP 9223 (never mutates DOM or collides with WF3)."""
    from playwright.sync_api import sync_playwright
    url = URLS[key]
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9223", timeout=10000)
        ctx = browser.contexts[0]
        page = ctx.new_page()

        print(f"[wf13] -> {key}", flush=True)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(10)
            txt = page.inner_text("body")
            (DEBUG_DIR / f"{key}.txt").write_text(page.url + "\n" + txt, encoding="utf-8")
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
    yday = (date.today() - timedelta(days=1)).isoformat()
    report_date = yday
    if c.get("range"):
        m_dt = re.match(r"(\d{4})/(\d{2})/(\d{2})\s*-\s*(\d{4})/(\d{2})/(\d{2})", str(c["range"]))
        if m_dt and m_dt.group(1, 2, 3) == m_dt.group(4, 5, 6):
            report_date = f"{m_dt.group(1)}-{m_dt.group(2)}-{m_dt.group(3)}"
    gmv = c.get("gmv")
    orders = c.get("orders")
    notes = []
    # daily ad cost: prefer XHR series for compass date, else pro-rate the dashboard range
    daily = raw.get("ads_daily", {})
    ad_cost = ad_rev = None
    if yday in daily:
        ad_cost, ad_rev = daily[yday]["cost"], daily[yday]["revenue"]
        notes.append("ad cost from dashboard daily series")
    elif ads.get("cost") and ads.get("range"):
        a, b = ads["range"].replace(" ", "").split("-20")[0], "20" + ads["range"].replace(" ", "").split("-20")[1]
        ndays = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
        ad_cost = round(ads["cost"] / ndays)
        ad_rev = round(ads["revenue"] / ndays) if ads.get("revenue") else None
        notes.append(f"ad cost = dashboard {ads['range']} total {ads['cost']:,.0f} / {ndays} days (pro-rated average, not exact day)")
    ad_roi = round(ad_rev / ad_cost, 2) if ad_cost and ad_rev else ads.get("roi")
    # affiliate commission: compass affiliate-attributed video GMV × avg comm rate from 7d ratio
    aff_rate = (aff.get("aff_comm_7d") / aff["aff_gmv_7d"]) if aff.get("aff_comm_7d") and aff.get("aff_gmv_7d") else 0.10
    aff_gmv_day = c.get("affiliate_video_gmv") or 0
    affiliate_comm = round(aff_gmv_day * aff_rate)
    platform_fee = round((gmv or 0) * 0.20 + (orders or 0) * 3000) if gmv else None
    notes.append("platform_fee = GMV×20% (blend of 19%/21.5%) + 3,000₫/order")
    cogs = None
    if ok and gmv:
        ratio = sum(r["landed_cost_vnd"] for r in ok) / sum(r["price_vnd"] for r in ok)
        cogs = round(gmv * ratio)
        notes.append(f"COGS from landed-cost/price ratio {ratio:.2%} of {len(ok)} costed SKUs")
    else:
        notes.append("COGS UNKNOWN: Kim Cát unit_cost_rmb missing in config/sku_costs.json -> net_profit_est excludes COGS")
    net = None
    if gmv is not None:
        net = round(gmv - (platform_fee or 0) - (ad_cost or 0) - affiliate_comm - (cogs or 0))
    return {"date": report_date, "generated": datetime.now().isoformat(timespec="seconds"), "shop": SHOP,
            "compass_range": c.get("range"), "gmv": gmv, "orders": orders,
            "aov": round(gmv / orders) if gmv and orders else None, "ad_cost": ad_cost, "ad_revenue": ad_rev,
            "ad_roi": ad_roi, "affiliate_comm": affiliate_comm, "affiliate_rate_used": round(aff_rate, 4),
            "platform_fee": platform_fee, "cogs_est": cogs, "net_profit_est": net,
            "net_profit_is_pre_cogs": cogs is None, "notes": notes,
            "context": {"home_7d": raw.get("home"), "ads_dashboard": ads, "affiliate_7d": aff,
                        "ads_daily": daily}}


def write_md(p: dict) -> str:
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
    OUT_MD.write_text(md, encoding="utf-8")
    return md


def main():
    raw = scrape()
    pnl = build_pnl(raw)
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
