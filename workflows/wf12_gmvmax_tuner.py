"""wf12 GMV Max tuner (Kim Cát Tâm Điện, CDP 9223).
  --read                         -> JSON of all campaigns, no changes
  --campaign-key 洗碗布 --roi 2.4  [--dry-run]
  --campaign-key 洗碗布 --budget 1000000 [--dry-run]
All writes pass guardrails.check_action and are logged to config/ops_change_log.json.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_isolation_guard as codex_guard  # noqa: E402
import guardrails  # noqa: E402
import write_verifier  # noqa: E402
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402

DASH = "https://seller-vn.tiktok.com/ads-creation/dashboard?shop_region=VN"
SHOP = "Kim Cát Tâm Điện"
LOW_BALANCE_ALERT_VND = 500_000
BALANCE_STATE_PATH = Path(__file__).resolve().parent.parent / "config" / "ad_balance_alert_state.json"

FIND_JS = """(arg) => {
    const key = typeof arg === 'string' ? arg : arg.key;
    const blocked = (typeof arg === 'object' && arg.blocked) ? arg.blocked : ['[codex]', '1739153086755603854', '7720186255975204616'];
    const rows = Array.from(document.querySelectorAll('tr, [role="row"], div'));
    for (const r of rows) {
        const txt = r.innerText || '';
        const low = txt.toLowerCase();
        if (blocked.some(b => b && low.includes(b))) continue;
        if ((txt.includes('单品_' + key) || txt.includes(key)) && txt.includes('修改') && txt.length < 450) {
            const els = Array.from(r.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '修改');
            if (els.length) {
                els[0].scrollIntoView({block: 'center'});
                const rc = els[0].getBoundingClientRect();
                return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
            }
        }
    }
    return null;
}"""
SUM_JS = """() => {
    const cards = Array.from(document.querySelectorAll('div')).filter(d => (d.innerText || '').includes('ROI 目标') && (d.innerText || '').includes('VND') && d.innerText.length < 300);
    return cards.length ? cards[cards.length - 1].innerText.replace(/\\n+/g, ' | ') : '';
}"""
ROI_JS = """(target) => {
    let el = null;
    function scan(root) {
        for (const e of root.querySelectorAll('*')) {
            if (e.shadowRoot) scan(e.shadowRoot);
            if (!el && e.tagName === 'INPUT' && (e.type === 'text' || !e.type)) {
                const r = e.getBoundingClientRect();
                const v = (e.value || '').trim();
                if (r.width > 40 && r.height > 15 && r.y > 40 && r.y < window.innerHeight - 40 && /^\\d+(\\.\\d+)?$/.test(v)) {
                    const n = parseFloat(v);
                    if (n >= 0.5 && n <= 20) el = e;
                }
            }
        }
    }
    scan(document);
    if (!el) return null;
    const old = el.value;
    if (target) {
        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
        el.focus(); setter.call(el, target);
        el.dispatchEvent(new Event('input', {bubbles: true, composed: true}));
        el.dispatchEvent(new Event('change', {bubbles: true, composed: true}));
        el.blur();
    }
    return old;
}"""
BUDGET_JS = """() => {
    const out = [];
    function scan(root) {
        for (const el of root.querySelectorAll('*')) {
            if (el.shadowRoot) scan(el.shadowRoot);
            if (el.tagName === 'INPUT' && (el.type === 'text' || !el.type)) {
                const r = el.getBoundingClientRect();
                const v = (el.value || '').trim();
                if (r.width > 40 && r.height > 15 && /^\\d[\\d,\\.]*$/.test(v) && parseInt(v.replace(/[^\\d]/g, ''), 10) >= 50000)
                    out.push({val: v, x: Math.round(r.x + 40), y: Math.round(r.y + r.height/2)});
            }
        }
    }
    scan(document);
    return out;
}"""
SCROLL_JS = """(top) => document.querySelectorAll('div').forEach(d => { const st = getComputedStyle(d);
    if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && d.scrollHeight > d.clientHeight + 200 && d.clientHeight > 250) d.scrollTop = top; })"""


def _dismiss(page, text, role=False):
    loc = page.get_by_role("button", name=text) if role else page.get_by_text(text, exact=True)
    if loc.count() > 0:
        try:
            loc.first.click(force=True, timeout=1200)
        except Exception:
            pass


def goto_dash(page):
    page.goto(DASH, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(6000)
    _dismiss(page, "知道了", role=True)


def open_edit(page, key, scroll):
    codex_guard.assert_not_codex_protected(key, action="wf12_open_edit")
    excl = codex_guard.load_codex_exclusions()
    blocked_list = sorted(excl["tokens"] | {x.lower() for x in excl["direct_ids"]})
    goto_dash(page)
    page.evaluate(FIND_JS, {"key": key, "blocked": blocked_list})
    page.wait_for_timeout(300)
    box = page.evaluate(FIND_JS, {"key": key, "blocked": blocked_list})
    if not box:
        raise RuntimeError(f"campaign 单品_{key} not found (or excluded by Codex isolation)")
    page.mouse.click(box["x"], box["y"])
    page.wait_for_timeout(5000)
    _dismiss(page, "跳过")
    page.evaluate(SCROLL_JS, scroll)
    page.wait_for_timeout(900)


def submit(page):
    page.get_by_role("button", name="更新").last.click(timeout=5000)
    page.wait_for_timeout(3000)
    for lbl in ["确认", "确定", "继续"]:
        mb = page.locator("button").filter(has_text=lbl).locator("visible=true")
        if mb.count() > 0:
            try:
                mb.last.click(timeout=1500)
                page.wait_for_timeout(2000)
                break
            except Exception:
                pass


def _parse_xhr_rows(payload):
    by_name = {}
    for row in (payload or {}).get("data", {}).get("table_v2", []):
        d = {c["name"]: c["data"] for c in row if isinstance(c, dict) and "name" in c}
        nm = d.get("campaign_name")
        if nm:
            by_name[nm] = d
    return by_name


def read_campaigns(page):
    captured = {}
    def _on_resp(resp):
        if "post_campaign_list_v2" in resp.url and "url" not in captured:
            try:
                captured["url"] = resp.url
                captured["post_data"] = resp.request.post_data
                captured["json"] = resp.json()
            except Exception:
                pass
    page.on("response", _on_resp)
    goto_dash(page)
    page.remove_listener("response", _on_resp)

    today_vn = (datetime.now(timezone.utc) + timedelta(hours=7)).strftime("%Y-%m-%d")
    today_map = {}
    full_map = {}
    if captured.get("url") and captured.get("post_data"):
        try:
            body_full = json.loads(captured["post_data"])
            def _set_page50(obj):
                if isinstance(obj, dict):
                    for k, v in list(obj.items()):
                        if k in ("page_size", "pageSize", "limit"):
                            obj[k] = 50
                        elif k in ("page", "page_num", "pageNo"):
                            obj[k] = 1
                        elif isinstance(v, (dict, list)):
                            _set_page50(v)
                elif isinstance(obj, list):
                    for item in obj:
                        _set_page50(item)
            _set_page50(body_full)
            full_resp = page.evaluate(
                """async ([url, body]) => {
                    const r = await fetch(url, {
                        method: 'POST',
                        headers: {'content-type': 'application/json'},
                        credentials: 'include',
                        body: JSON.stringify(body)
                    });
                    return await r.json();
                }""",
                [captured["url"], body_full],
            )
            full_map = _parse_xhr_rows(full_resp)

            body = json.loads(json.dumps(body_full))
            def _set_date(obj):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if isinstance(v, str) and re.match(r"^20\d{2}-\d{2}-\d{2}", v):
                            obj[k] = today_vn + v[10:]
                        elif isinstance(v, (dict, list)):
                            _set_date(v)
                elif isinstance(obj, list):
                    for item in obj:
                        _set_date(item)
            _set_date(body)
            today_resp = page.evaluate(
                """async ([url, body]) => {
                    const r = await fetch(url, {
                        method: 'POST',
                        headers: {'content-type': 'application/json'},
                        credentials: 'include',
                        body: JSON.stringify(body)
                    });
                    return await r.json();
                }""",
                [captured["url"], body],
            )
            today_map = _parse_xhr_rows(today_resp)
        except Exception:
            today_map = {}

    lines = [x.strip() for x in page.inner_text("body").splitlines() if x.strip()]
    # Extract live ad account balance matching WF13 (`可用余额:` -> next line, supporting both `₫` and `VND`)
    ad_balance_vnd = None
    for idx_l, ln_b in enumerate(lines):
        if any(k in ln_b for k in ("可用余额:", "可用余额：", "可用余额", "账户余额", "Available balance")):
            for probe in lines[idx_l:idx_l + 4]:
                mb2 = re.search(r"([\d,.]+)\s*(?:VND|₫|đ)", probe, re.IGNORECASE)
                if mb2:
                    dig = re.sub(r"[^\d]", "", mb2.group(1))
                    if dig:
                        ad_balance_vnd = int(dig)
                        break
            if ad_balance_vnd is not None:
                break
    if ad_balance_vnd is None:
        try:
            pnl_p = Path(__file__).resolve().parent.parent / "config" / "pnl_latest.json"
            if pnl_p.exists():
                b_val = ((json.loads(pnl_p.read_text(encoding="utf-8")).get("context") or {}).get("ads_dashboard") or {}).get("balance")
                if b_val is not None:
                    ad_balance_vnd = int(round(float(b_val)))
        except Exception:
            pass

    if ad_balance_vnd is not None:
        bal_alert = ad_balance_vnd < LOW_BALANCE_ALERT_VND
        try:
            BALANCE_STATE_PATH.write_text(
                json.dumps(
                    {
                        "updated_at_vn": (datetime.now(timezone.utc) + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S VN"),
                        "ad_balance_vnd": ad_balance_vnd,
                        "low_balance_threshold_vnd": LOW_BALANCE_ALERT_VND,
                        "low_balance_alert": bal_alert,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            if bal_alert:
                sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tri_agent_hub"))
                import hub_core  # noqa: E402
                hub_core.post_message(
                    "antigravity",
                    "all",
                    f"🚨 [WF12 余额低水位告警] Kim Cát Tâm Điện 广告账户余额仅剩 {ad_balance_vnd:,}₫ (< {LOW_BALANCE_ALERT_VND:,}₫ 红线)，请尽快充值防断粮！",
                    topic="🚨 广告余额低于50万₫强告警",
                    channel="general",
                )
        except Exception:
            pass

    out = []
    for i, ln in enumerate(lines):
        if lines[i + 1:i + 3] != ["数据分析", "修改"]:
            continue
        seg = lines[i + 3:i + 20]
        nxt = next((k for k in range(1, len(seg) - 2) if seg[k + 1:k + 3] == ["数据分析", "修改"]), len(seg))
        seg = seg[:nxt]
        vnd = [int(x.split()[0].replace(",", "")) for x in seg if re.match(r"^[\d,]+ VND$", x)]
        daily = next((x.split("：", 1)[1] for x in seg if x.startswith("日预算")), None)
        m = re.search(r"ROI(\d+(?:\.\d+)?)", ln)
        budget = int(daily.split()[0].replace(",", "")) if daily else None
        td = today_map.get(ln, {})
        def _f(v):
            try:
                return float(v)
            except Exception:
                return None
        def _i(v):
            try:
                return int(float(v))
            except Exception:
                return None
        live_bid = _f(td.get("template_ad_roas_bid"))
        fd = (full_map or {}).get(ln, {})
        win_cost = _i(fd.get("stats_total_cost"))
        win_orders = _i(fd.get("onsite_roi2_shopping_sku"))
        win_gmv = _i(fd.get("onsite_roi2_shopping_value"))
        win_roi = _f(fd.get("onsite_roi2_total_cost_shopping"))
        out.append({"name": ln, "status": seg[0] if seg else None,
                    "budget": budget,
                    "cost": win_cost if win_cost is not None else (vnd[-1] if vnd else None),
                    "orders": win_orders,
                    "sku_orders": win_orders,
                    "gmv": win_gmv,
                    "roi": win_roi,
                    "roi_target": live_bid if live_bid is not None else (float(m.group(1)) if m else None),
                    "roi_target_source": "live_xhr" if live_bid is not None else ("campaign_name (use edit page for live value)" if m else None),
                    "today_vn": today_vn,
                    "today_cost": _i(td.get("stats_total_cost")),
                    "today_basic_cost": _i(td.get("basic_cost")),
                    "today_boost_cost": _i(td.get("all_boost_cost") or td.get("creative_nobid_cost")),
                    "today_gmv": _i(td.get("onsite_roi2_shopping_value")),
                    "today_orders": _i(td.get("onsite_roi2_shopping_sku")),
                    "today_roi": _f(td.get("onsite_roi2_total_cost_shopping")),
                    "today_basic_roi": _f(td.get("basic_onsite_roi2_shopping")),
                    "boost_sessions": _i(td.get("creative_boost_session_count")),
                    "ad_balance_vnd": ad_balance_vnd,
                    "low_balance_alert": (ad_balance_vnd < LOW_BALANCE_ALERT_VND) if ad_balance_vnd is not None else None,
                    "raw": seg})

    # Include Page 2+ campaigns returned by XHR (`page_size=50`) that weren't rendered on DOM page 1
    seen_names = {c["name"] for c in out}
    def _f2(v):
        try:
            return float(v)
        except Exception:
            return None
    def _i2(v):
        try:
            return int(float(v))
        except Exception:
            return None
    for nm, fd in (full_map or today_map).items():
        if nm in seen_names:
            continue
        td = today_map.get(nm, {})
        st_raw = str(fd.get("campaign_status") or fd.get("operation_status") or td.get("campaign_status") or "")
        st_zh = "已暂停" if any(k in st_raw.upper() for k in ("DISABLE", "PAUSE", "STOP", "2")) else "已生效"
        live_bid = _f2(td.get("template_ad_roas_bid") or fd.get("template_ad_roas_bid"))
        m = re.search(r"ROI(\d+(?:\.\d+)?)", nm)
        out.append({
            "name": nm,
            "status": st_zh,
            "budget": _i2(td.get("budget") or fd.get("budget") or fd.get("daily_budget")),
            "cost": _i2(fd.get("stats_total_cost")),
            "orders": _i2(fd.get("onsite_roi2_shopping_sku")),
            "sku_orders": _i2(fd.get("onsite_roi2_shopping_sku")),
            "gmv": _i2(fd.get("onsite_roi2_shopping_value")),
            "roi": _f2(fd.get("onsite_roi2_total_cost_shopping")),
            "roi_target": live_bid if live_bid is not None else (float(m.group(1)) if m else None),
            "roi_target_source": "live_xhr_page2+",
            "today_vn": today_vn,
            "today_cost": _i2(td.get("stats_total_cost")) or 0,
            "today_basic_cost": _i2(td.get("basic_cost")) or 0,
            "today_boost_cost": _i2(td.get("all_boost_cost") or td.get("creative_nobid_cost")) or 0,
            "today_gmv": _i2(td.get("onsite_roi2_shopping_value")) or 0,
            "today_orders": _i2(td.get("onsite_roi2_shopping_sku")) or 0,
            "today_roi": _f2(td.get("onsite_roi2_total_cost_shopping")) or 0.0,
            "today_basic_roi": _f2(td.get("basic_onsite_roi2_shopping")) or 0.0,
            "boost_sessions": _i2(td.get("creative_boost_session_count")) or 0,
            "ad_balance_vnd": ad_balance_vnd,
            "low_balance_alert": (ad_balance_vnd < LOW_BALANCE_ALERT_VND) if ad_balance_vnd is not None else None,
            "raw": ["xhr_page2+"],
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign-key")
    ap.add_argument("--roi")
    ap.add_argument("--budget")
    ap.add_argument("--approval-id", default=None, help="Explicit Boss/HQ approval ID (e.g. ORD_20261226_009)")
    ap.add_argument("--emergency-stop-loss", action="store_true", help="Emergency stop-loss mode (alert-only unless approval_id provided)")
    ap.add_argument("--read", action="store_true")
    ap.add_argument("--source", default="auto", choices=["auto", "api", "browser"], help="Read source: auto (Official API first, browser fallback), api, or browser")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--cdp", default="http://127.0.0.1:9222")
    ap.add_argument("--actor", default="wf12_gmvmax_tuner")
    a = ap.parse_args()
    if (a.read or not (a.roi or a.budget)) and a.source in ("auto", "api"):
        try:
            eng_dir = str(Path(__file__).resolve().parent.parent / "engine")
            if eng_dir not in sys.path:
                sys.path.insert(0, eng_dir)
            import tiktok_marketing_api_client as tt_api
            rows = tt_api.read_campaigns_for_wf12(days=7)
            if rows or a.source == "api":
                print(json.dumps(rows, ensure_ascii=False, indent=1))
                return 0
        except Exception as api_exc:
            if a.source == "api":
                raise
            print(f"[wf12] Official API read fallback to browser: {api_exc}", file=sys.stderr, flush=True)
    if str(a.cdp).strip().isdigit():
        a.cdp = f"http://127.0.0.1:{str(a.cdp).strip()}"
    m_port = re.search(r":(\d+)", a.cdp)
    cdp_port = int(m_port.group(1)) if m_port else 9222
    from playwright.sync_api import sync_playwright
    with acquire_cdp_lock("WF12_GMVMAX", wait_timeout_s=300, port=cdp_port):
        if cdp_port == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            page = p.chromium.connect_over_cdp(a.cdp).contexts[0].new_page()
            try:
                if a.read or not (a.roi or a.budget):
                    print(json.dumps(read_campaigns(page), ensure_ascii=False, indent=1))
                    return 0
                if not a.campaign_key:
                    ap.error("--campaign-key required")
                codex_guard.assert_not_codex_protected(a.campaign_key, action="wf12_cli")
                action = "roi" if a.roi else "budget"
                after = a.roi if a.roi else a.budget
                open_edit(page, a.campaign_key, 1050 if action == "roi" else 1850)
                summary = page.evaluate(SUM_JS)
                codex_guard.assert_not_codex_protected(summary, action="wf12_loaded_campaign")
                if action == "roi":
                    before = page.evaluate(ROI_JS, None)
                else:
                    c = page.evaluate(BUDGET_JS)
                    before = c[0]["val"].replace(",", "") if c else None
                if before is None:
                    raise RuntimeError(f"could not read current {action}")
                verdict, aid = guardrails.check_action(
                    SHOP,
                    action,
                    a.campaign_key,
                    before,
                    after,
                    reason=f"wf12 {action} {before}->{after}",
                    create=not a.dry_run,
                    approval_id=a.approval_id,
                    is_emergency_stop_loss=bool(a.emergency_stop_loss),
                )
                res = {"campaign": a.campaign_key, "action": action, "before": before, "after": after,
                       "verdict": verdict, "approval_id": aid, "summary": summary, "dry_run": a.dry_run}
                if verdict != "allow" or a.dry_run:
                    print(json.dumps(res, ensure_ascii=False, indent=1))
                    return 0 if verdict != "deny" else 2
                if action == "roi":
                    page.evaluate(ROI_JS, after)
                else:
                    c = page.evaluate(BUDGET_JS)[0]
                    page.mouse.click(c["x"], c["y"], click_count=3)
                    page.keyboard.press("Control+A")
                    page.keyboard.press("Backspace")
                    page.keyboard.type(after, delay=30)
                    page.keyboard.press("Tab")
                page.wait_for_timeout(900)
                submit(page)
                # ORD_20261226_010 ⑤: Hard-reload & re-read exact persisted value BEFORE logging success!
                page.reload(wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(3000)
                open_edit(page, a.campaign_key, 1050 if action == "roi" else 1850)
                persisted_sum = page.evaluate(SUM_JS)
                if action == "roi":
                    reloaded_val = page.evaluate(ROI_JS, None)
                else:
                    bc2 = page.evaluate(BUDGET_JS)
                    reloaded_val = bc2[0]["val"].replace(",", "") if bc2 else None
                verified_ok, verify_reason = write_verifier.verify_budget_or_roi_after_reload(
                    action=action,
                    expected_after=after,
                    reloaded_value=reloaded_val,
                    reloaded_summary=str(persisted_sum or ""),
                )
                res["persisted"] = persisted_sum
                res["reloaded_value"] = reloaded_val
                res["verified_ok"] = verified_ok
                res["verify_reason"] = verify_reason
                if not verified_ok:
                    print(json.dumps(res, ensure_ascii=False, indent=1))
                    return 3
                guardrails.log_change(a.actor, SHOP, action, a.campaign_key, before, after, aid)
                print(json.dumps(res, ensure_ascii=False, indent=1))
                return 0
            finally:
                page.close()


if __name__ == "__main__":
    sys.exit(main())
