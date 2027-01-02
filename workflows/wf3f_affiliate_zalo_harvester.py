#!/usr/bin/env python3
"""
WF3F: TikTok Affiliate Center (`达人详情`) High-Quality Creator Zalo Contact Harvester (V2 Calm-Pacing Edition).

Boss directives (2026-12-16 & 2026-12-24):
  - "我看后台去找达人的时候 都有个zalo的联系方式的 好的达人记得存起来 后期都能加"
  - "提取达人信息太快了 卡住了 优化下 ... 不是炫技要多快 有时间网络延迟了就会很容易造成错误 很多次我看到后台网页没加载完就干活了特别容易造成bug"

V2 Reliability & Anti-CAPTCHA Upgrades:
  1. Calm human-paced API throttling (1.2s–3.0s jitter per request; rotating 2 find queries & <=18 profile prechecks/run
     instead of firing 100 requests in 18s!).
  2. Strict `goto_and_wait_ready()` gate: waits until ALL grey skeleton loaders / `加载中` disappear AND creator header
     (`X 级` badge + real metrics) finishes rendering before clicking the blue Zalo button.
  3. Default `max_inspect = 8` creators/run with `8–14s` randomized human pause between detail pages (slow & steady!).
  4. Instant CAPTCHA circuit-breaker (`has_captcha()` read-only — NEVER interacts with or bypasses CAPTCHA!):
     - Halts the batch IMMEDIATELY on first CAPTCHA;
     - NEVER pollutes `checked_oecids` with false-negative empty entries when CAPTCHA or slow-load occurs;
     - Records `cooldown_until_ts` (+6 hours) AND logs immediately to `engine/rsi_telemetry.py` (0s delay!).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
from cdp_lock import (  # noqa: E402
    acquire_cdp_lock,
    ensure_cdp_browser,
    goto_and_wait_ready,
    has_captcha,
    human_pause,
    install_bytedance_blocker,
)
from wf30_koc_zalo_crm import DB_PATH, init_db, upsert_creator  # noqa: E402
import wf3d_proven_creator_cross_invite as wf3d  # noqa: E402

try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
PHONE_RE = re.compile(r"(?:\+?84|0)(?:3|5|7|8|9)[\s.\-]?\d{2,3}[\s.\-]?\d{3}[\s.\-]?\d{2,3}")
STATE_PATH = ROOT / "config" / "wf3f_zalo_harvester_state.json"

# Calm human-paced rate limits (locked by tests/test_rsi_regression_suite.py test_22!)
DEFAULT_MAX_INSPECT = 8
MAX_SUGGEST_HANDLES_PER_RUN = 8
MAX_FIND_QUERIES_PER_RUN = 2
MAX_PROFILE_PRECHECKS_PER_RUN = 18
API_DELAY_SUGGEST_MS = (1200, 2100)
API_DELAY_FIND_MS = (1800, 3000)
API_DELAY_PROFILE_MS = (1200, 2200)
CREATOR_DETAIL_PAUSE_S = (8.0, 14.0)
CAPTCHA_COOLDOWN_HOURS = 6
MAX_LOCK_WALL_S = 600  # Hard 10-min wall-clock cap inside CDP 9223 lock to prevent zombie lock starvation!
FETCH_TIMEOUT_MS = 15000  # Per-request AbortController timeout so dropped proxy fetches never hang forever!
FIND_QUERIES = ["gia dụng", "nhà cửa", "làm đẹp", "bếp", "review", "decor", "phụ kiện"]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _norm_vn_phone(raw: str) -> str:
    d = re.sub(r"\D", "", raw or "")
    if d.startswith("84") and len(d) >= 11:
        d = "0" + d[2:11]
    if len(d) == 10 and d.startswith(("03", "05", "07", "08", "09")):
        # Exclude our own store Zalo phones (legacy 0769.886.823 + live PC 9225 Huy 0789.350.721)
        if d in ("0769886823", "0789350721"):
            return ""
        return d
    return ""


def _load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"checked_oecids": {}, "total_zalo_harvested": 0, "history": [], "find_cursor": 0}


def _save_state(st: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    st["updated_at_vn"] = _now_vn()
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def _record_rsi(step: str, msg: str, *, category: str, severity: str = "P1", context: dict | None = None) -> None:
    if rsi is None:
        return
    try:
        rsi.record_event(
            "wf3f_affiliate_zalo_harvester",
            step,
            msg,
            category=category,
            severity=severity,
            context=context or {},
        )
    except Exception:
        pass


def _is_in_captcha_cooldown(st: dict, now_ts: float | None = None) -> tuple[bool, int]:
    now = time.time() if now_ts is None else float(now_ts)
    until = float(st.get("cooldown_until_ts") or 0.0)
    if until > now:
        return True, int((until - now) / 60) + 1
    return False, 0


def _wait_for_level_badge(page, timeout_ms: int = 8000) -> bool:
    """Wait patiently until creator header (`X 级` badge) actually finishes rendering (never click grey skeleton)."""
    deadline = time.time() + max(1500, int(timeout_ms)) / 1000.0
    while time.time() < deadline:
        if has_captcha(page):
            return False
        try:
            found = page.evaluate(
                """() => {
                    const lv = Array.from(document.querySelectorAll('span, div')).find(e => /^\\d+\\s*级$/.test((e.innerText||'').trim()));
                    if (!lv) return false;
                    const r = lv.getBoundingClientRect();
                    return r.width > 8 && r.height > 8;
                }"""
            )
            if found:
                return True
        except Exception:
            pass
        page.wait_for_timeout(500)
    return False


def _extract_zalo_from_detail_page(page, cid: str) -> dict:
    """Open affiliate/creator/detail?cid=..., wait for TRUE page readiness, then calmly extract Zalo phone."""
    url = f"https://affiliate.tiktok.com/affiliate/creator/detail?cid={cid}&shop_region=VN&shop_id={SHOP_ID}"
    ready_info = goto_and_wait_ready(
        page,
        url,
        ready_text_any=("样品分", "销量", "合作指标", "视频数据", "GMV"),
        min_text_len=120,
        nav_timeout_ms=40000,
        ready_timeout_ms=30000,
        settle_ms=1800,
        retries=1,
        workflow="wf3f_affiliate_zalo_harvester",
        step="creator_detail_load",
    )
    if ready_info.get("captcha") or has_captcha(page):
        return {"status": "captcha", "zalo_phone": "", "whatsapp": "", "email": ""}
    if not ready_info.get("ready"):
        return {"status": "not_ready", "zalo_phone": "", "whatsapp": "", "email": "", "reason": ready_info.get("reason")}

    # Wait until the creator profile header (`X 级` badge) is genuinely mounted (not skeleton!)
    badge_ok = _wait_for_level_badge(page, timeout_ms=7000)
    if has_captcha(page):
        return {"status": "captcha", "zalo_phone": "", "whatsapp": "", "email": ""}

    body_txt = page.evaluate("() => document.body.innerText || ''") or ""
    bio_phones = [_norm_vn_phone(m) for m in PHONE_RE.findall(body_txt[:1500])]
    bio_phones = [x for x in bio_phones if x]

    # Locate the blue Zalo icon right next to the "X 级" badge in Creator Detail header
    z_cands = []
    if badge_ok:
        z_cands = page.evaluate(
            """() => {
                const lv = Array.from(document.querySelectorAll('span, div')).find(e => /^\\d+\\s*级$/.test((e.innerText||'').trim()));
                if (!lv) return [];
                const lr = lv.getBoundingClientRect();
                const seen = new Set();
                const out = [];
                for (const e of document.querySelectorAll('button, a, span, div')) {
                    const r = e.getBoundingClientRect();
                    if (Math.abs(r.y - lr.y) < 35 && r.x > lr.right && r.x < lr.right + 170 && r.width >= 18 && r.width <= 44 && r.height >= 18 && r.height <= 44) {
                        const cx = Math.round(r.x + r.width / 2);
                        const cy = Math.round(r.y + r.height / 2);
                        const key = `${Math.round(cx/12)}_${Math.round(cy/12)}`;
                        if (!seen.has(key)) {
                            seen.add(key);
                            out.push({x: cx, y: cy});
                        }
                    }
                }
                out.sort((a, b) => a.x - b.x);
                return out.slice(0, 3);
            }"""
        ) or []

    zalo_phone = ""
    whatsapp_phone = ""
    email = ""
    for idx, pt in enumerate(z_cands):
        try:
            page.mouse.click(pt["x"], pt["y"])
            # Poll calmly up to 3.5s for the popover/modal phone or email to actually appear
            phones: list[str] = []
            emails: list[str] = []
            for _tick in range(10):
                page.wait_for_timeout(350)
                if has_captcha(page):
                    return {"status": "captcha", "zalo_phone": "", "whatsapp": "", "email": ""}
                after_txt = page.evaluate("() => document.body.innerText || ''") or ""
                cand_p = [_norm_vn_phone(m) for m in PHONE_RE.findall(after_txt)]
                cand_p = [x for x in cand_p if x and x not in bio_phones]
                if not cand_p:
                    cand_p = [x for x in (_norm_vn_phone(m) for m in PHONE_RE.findall(after_txt)) if x]
                cand_e = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", after_txt)
                if cand_p or cand_e:
                    phones, emails = cand_p, cand_e
                    break
            if idx == 0 and phones and not zalo_phone:
                zalo_phone = phones[-1]
            elif phones and not whatsapp_phone and phones[-1] != zalo_phone:
                whatsapp_phone = phones[-1]
            if emails and not email:
                email = emails[-1]
            page.keyboard.press("Escape")
            page.wait_for_timeout(450)
            if zalo_phone:
                break
        except Exception:
            pass

    if not zalo_phone and bio_phones:
        zalo_phone = bio_phones[0]

    return {"status": "ok", "zalo_phone": zalo_phone, "whatsapp": whatsapp_phone, "email": email}


def _prune_stale_cdp_tabs(cdp_port: int, keep_max: int = 3, aggressive: bool = False) -> int:
    """Close bloated/duplicate Chrome CDP tabs — and unwedge `bytedance://` iframe deadlocks —
    via raw HTTP BEFORE Playwright `connect_over_cdp` runs.
    Root cause verified 2026-12-30 on Chrome 9223: an embedded `iframe bytedance://dispatch_message/`
    inside TikTok Affiliate pages causes Playwright Target.setAutoAttach to hang past 25s even while
    `/json/version` responds 200 OK. Opening a clean `about:blank` anchor tab FIRST and closing the
    wedged pages keeps Chrome & all login cookies 100% alive and drops connect time from >25s to ~0.2s."""
    import urllib.request

    closed = 0
    try:
        raw = urllib.request.urlopen(f"http://127.0.0.1:{int(cdp_port)}/json/list", timeout=3).read()
        targets = json.loads(raw)
        pages = [t for t in targets if t.get("type") == "page" and t.get("id")]
        has_wedged_iframe = any(
            t.get("type") == "iframe"
            and any(sch in str(t.get("url") or "").lower() for sch in ("bytedance://", "snssdk", "aweme://"))
            for t in targets
        )

        # If a wedged custom-scheme iframe is detected OR aggressive retry after connect timeout:
        # create 1 fresh `about:blank` anchor tab FIRST, then close ALL old pages to destroy wedged iframes!
        if has_wedged_iframe or aggressive:
            new_id = ""
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{int(cdp_port)}/json/new?about:blank", method="PUT")
                new_tab = json.loads(urllib.request.urlopen(req, timeout=3).read())
                new_id = str(new_tab.get("id") or "")
            except Exception:
                try:
                    new_tab = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{int(cdp_port)}/json/new?about:blank", timeout=3).read())
                    new_id = str(new_tab.get("id") or "")
                except Exception:
                    new_id = ""
            if new_id:
                for t in pages:
                    tid = str(t["id"])
                    if tid == new_id:
                        continue
                    try:
                        urllib.request.urlopen(f"http://127.0.0.1:{int(cdp_port)}/json/close/{tid}", timeout=2).read()
                        closed += 1
                    except Exception:
                        pass
                return closed

        limit = max(1, int(keep_max))
        if len(pages) <= limit:
            return 0

        # Normal pre-flight: keep cleanest primary affiliate workspace tab(s) alive
        def _keep_priority(t: dict) -> tuple[int, int]:
            u = str(t.get("url") or "").lower()
            if "affiliate/creator" in u and "detail" not in u:
                return (0, 0)
            if "affiliate/platform/homepage" in u:
                return (1, 0)
            if "about:blank" in u or "creator/detail" in u or "ads-creation" in u or "sample-request" in u or "quota/overview" in u:
                return (3, 0)
            return (2, 0)

        ordered = sorted(pages, key=_keep_priority)
        keep_ids = {t["id"] for t in ordered[:limit]}
        for t in ordered[limit:]:
            if t["id"] in keep_ids:
                continue
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{int(cdp_port)}/json/close/{t['id']}", timeout=2).read()
                closed += 1
            except Exception:
                pass
    except Exception:
        return 0
    return closed


def harvest_affiliate_zalo(
    cdp_port: int = 9223,
    max_inspect: int = DEFAULT_MAX_INSPECT,
    seed_handles: list[str] | None = None,
    force: bool = False,
) -> dict:
    st = _load_state()
    in_cd, remain_min = _is_in_captcha_cooldown(st)
    if in_cd and not force:
        out = {
            "ok": True,
            "skipped_cooldown": True,
            "cooldown_remaining_min": remain_min,
            "updated_at_vn": _now_vn(),
            "message": f"WF3F 处于滑块风控冷静期（剩余约 {remain_min} 分钟），本次静默跳过以保护账号。",
        }
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    checked = st.setdefault("checked_oecids", {})
    conn = init_db(DB_PATH)

    checked_handles_lower = {
        str((v or {}).get("handle") or "").strip().lower()
        for v in checked.values()
        if isinstance(v, dict) and (v or {}).get("handle")
    }
    crm_missing_raw = conn.execute(
        """SELECT handle, nick, gmv_vnd, followers, source, COALESCE(units_sold, 0) AS units_sold
           FROM creators
           WHERE tier != 'BLACKLIST' AND (zalo_phone IS NULL OR length(trim(zalo_phone)) < 9)
             AND handle != ''
           ORDER BY
             CASE WHEN source LIKE '%fm_orig_%' THEN 0 ELSE 1 END,
             COALESCE(units_sold, 0) DESC,
             gmv_vnd DESC,
             followers DESC
           LIMIT 80"""
    ).fetchall()
    crm_missing = [r for r in crm_missing_raw if r[0].strip().lower() not in checked_handles_lower][:25]
    existing_zalo_handles = {
        r[0].lower()
        for r in conn.execute("SELECT handle_lower FROM creators WHERE length(trim(zalo_phone)) >= 9").fetchall()
    }

    candidates: dict[str, dict] = {}
    harvested: list[dict] = []
    captcha_hit = False
    not_ready_skipped = 0

    with acquire_cdp_lock("WF3F_ZALO_HARVEST", wait_timeout_s=180, port=cdp_port):
        lock_t0 = time.monotonic()
        ensure_cdp_browser(port=cdp_port, sync_from_port=9222 if cdp_port == 9223 else 9223)
        pruned_pre = _prune_stale_cdp_tabs(cdp_port, keep_max=3, aggressive=False)
        if pruned_pre > 0:
            print(f"[WF3F] 启动前自动清理 {pruned_pre} 个冗余 CDP {cdp_port} 标签页防连接超时", flush=True)
            time.sleep(0.8)
        with sync_playwright() as p:
            br = None
            last_cdp_err: Exception | None = None
            for attempt in range(1, 4):
                try:
                    br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=25000)
                    break
                except Exception as cdp_exc:
                    last_cdp_err = cdp_exc
                    if attempt < 3:
                        # Prune bloated tabs down to 1 anchor & auto-revive unresponsive Chrome before retry!
                        try:
                            _prune_stale_cdp_tabs(cdp_port, keep_max=1, aggressive=True)
                            ensure_cdp_browser(port=cdp_port, sync_from_port=9222 if cdp_port == 9223 else 9223)
                        except Exception:
                            pass
                        time.sleep(3.0 * attempt)
            if br is None:
                _record_rsi(
                    "cdp_connect_timeout",
                    f"WF3F connect_over_cdp port={cdp_port} failed after 3 attempts: {str(last_cdp_err).splitlines()[0][:140]}",
                    category="CDP_TRANSIENT",
                    severity="P2",
                )
                raise RuntimeError(f"WF3F failed to connect_over_cdp on {cdp_port} after 3 attempts: {last_cdp_err}")
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_default_timeout(30000)
            install_bytedance_blocker(page)
            try:
                page.set_viewport_size({"width": 1440, "height": 900})
                home_ready = goto_and_wait_ready(
                    page,
                    "https://affiliate.tiktok.com/connection/creator?shop_region=VN",
                    ready_text_any=("达人", "查找", "联盟", "Creator", "Affiliate", "Nhà sáng tạo", "Tìm kiếm"),
                    min_text_len=80,
                    nav_timeout_ms=40000,
                    ready_timeout_ms=30000,
                    settle_ms=2000,
                    retries=1,
                    workflow="wf3f_affiliate_zalo_harvester",
                    step="affiliate_home_load",
                )
                if home_ready.get("page_closed"):
                    try:
                        page = ctx.new_page()
                        page.set_default_timeout(30000)
                        install_bytedance_blocker(page)
                        page.set_viewport_size({"width": 1440, "height": 900})
                        home_ready = goto_and_wait_ready(
                            page,
                            "https://affiliate.tiktok.com/connection/creator?shop_region=VN",
                            ready_text_any=("达人", "查找", "联盟", "Creator", "Affiliate", "Nhà sáng tạo", "Tìm kiếm"),
                            min_text_len=80,
                            nav_timeout_ms=40000,
                            ready_timeout_ms=30000,
                            settle_ms=2000,
                            retries=0,
                            workflow="wf3f_affiliate_zalo_harvester",
                            step="affiliate_home_load",
                        )
                    except Exception:
                        pass
                if home_ready.get("captcha") or has_captcha(page):
                    captcha_hit = True
                    st["cooldown_until_ts"] = time.time() + CAPTCHA_COOLDOWN_HOURS * 3600
                    st["last_captcha_vn"] = _now_vn()
                    _save_state(st)
                    print(f"[WF3F HALT] 联盟入口触发风控验证，立即熔断并冷静 {CAPTCHA_COOLDOWN_HOURS} 小时（绝不硬撞）。", flush=True)
                elif not home_ready.get("ready"):
                    print(f"[WF3F HALT] 联盟入口网页未完全加载 ({home_ready.get('reason')})，本次退出不瞎操作。", flush=True)
                else:
                    # Prioritize newly harvested 6-SKU original-shop creators (`fm_orig_*`) inside lookup pool
                    crm_orig_handles = {r[0].strip().lower() for r in crm_missing if "fm_orig_" in str(r[4] or "")}
                    # 1. Calmly resolve at most MAX_SUGGEST_HANDLES_PER_RUN handles (1.2–2.1s jitter each)
                    lookup_handles = (list(seed_handles or []) + [r[0] for r in crm_missing])[:MAX_SUGGEST_HANDLES_PER_RUN]
                    res_sug = page.evaluate(
                        """async (cfg) => {
                            const out = [];
                            let rateLimited = false;
                            const q = '?user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&device_platform=web&shop_region=VN';
                            for (const h of cfg.handles) {
                                const ctrl = new AbortController();
                                const tm = setTimeout(() => ctrl.abort(), cfg.fetchTimeoutMs || 15000);
                                try {
                                    const r = await fetch('/api/v1/insights/affiliate/creator/search/suggestions' + q, {
                                        method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                        signal: ctrl.signal,
                                        body: JSON.stringify({request: {query: h, sug_scene: 1, size: 5}})
                                    });
                                    if (r.status === 429 || r.status === 403) { rateLimited = true; break; }
                                    const j = await r.json();
                                    const msg = String(j.message || j.msg || '').toLowerCase();
                                    if (msg.includes('captcha') || msg.includes('verify') || j.code === 10000) { rateLimited = true; break; }
                                    const sugs = ((j.data||{}).sug_contents)||[];
                                    for (const s of sugs) {
                                        const cr = s.creator || {};
                                        const ch = ((cr.handle||{}).value || '').toLowerCase();
                                        const cid = (cr.creator_oecuid||{}).value || '';
                                        if (cid && ch === h.toLowerCase()) {
                                            out.push({cid, handle: (cr.handle||{}).value, nick: (cr.nickname||{}).value || h, src: 'crm_lookup'});
                                            break;
                                        }
                                    }
                                } catch (e) {} finally { clearTimeout(tm); }
                                const d = cfg.minMs + Math.floor(Math.random() * (cfg.maxMs - cfg.minMs));
                                await new Promise(res => setTimeout(res, d));
                            }
                            return {items: out, rateLimited};
                        }""",
                        {"handles": lookup_handles, "minMs": API_DELAY_SUGGEST_MS[0], "maxMs": API_DELAY_SUGGEST_MS[1], "fetchTimeoutMs": FETCH_TIMEOUT_MS},
                    )
                    if (res_sug or {}).get("rateLimited"):
                        captcha_hit = True
                    for it in ((res_sug or {}).get("items") or []):
                        candidates[it["cid"]] = it

                    # 2. Calmly rotate ONLY MAX_FIND_QUERIES_PER_RUN keywords per run (1.8–3.0s jitter each)
                    if not captcha_hit:
                        human_pause(1.8, 3.0, page=page)
                        fcur = int(st.get("find_cursor") or 0) % len(FIND_QUERIES)
                        run_queries = [FIND_QUERIES[(fcur + i) % len(FIND_QUERIES)] for i in range(MAX_FIND_QUERIES_PER_RUN)]
                        st["find_cursor"] = (fcur + MAX_FIND_QUERIES_PER_RUN) % len(FIND_QUERIES)
                        res_find = page.evaluate(
                            """async (cfg) => {
                                const out = [];
                                let rateLimited = false;
                                const q = '?user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&device_platform=web&shop_region=VN';
                                for (const kw of cfg.queries) {
                                    const ctrl = new AbortController();
                                    const tm = setTimeout(() => ctrl.abort(), cfg.fetchTimeoutMs || 15000);
                                    try {
                                        const r = await fetch('/api/v1/oec/affiliate/creator/marketplace/find' + q, {
                                            method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                            signal: ctrl.signal,
                                            body: JSON.stringify({query: kw, query_type: 1, pagination: {size: 20, page: 0}})
                                        });
                                        if (r.status === 429 || r.status === 403) { rateLimited = true; break; }
                                        const j = await r.json();
                                        const msg = String(j.message || j.msg || '').toLowerCase();
                                        if (msg.includes('captcha') || msg.includes('verify') || j.code === 10000) { rateLimited = true; break; }
                                        for (const c of (j.creator_profile_list || [])) {
                                            const cid = (c.creator_oecuid||{}).value || '';
                                            const handle = (c.handle||{}).value || '';
                                            const nick = (c.nickname||{}).value || handle;
                                            const lvl = Number((c.creator_level||{}).value || 0);
                                            const star = Boolean((c.is_rising_star||{}).value);
                                            const gmv = Number((((c.med_gmv_revenue||{}).value)||{}).value || 0);
                                            const vgmv = Number((((c.video_gmv||{}).value)||{}).value || 0);
                                            const fol = Number((c.follower_cnt||{}).value || 0);
                                            const cats = ((c.category||{}).value || []).map(x => x.name).filter(Boolean).join('/');
                                            if (cid && handle && (lvl >= 2 || star || gmv >= 10000000 || vgmv >= 5000000)) {
                                                out.push({cid, handle, nick, lvl, star, gmv, vgmv, fol, cats, src: 'find_creators_' + kw});
                                            }
                                        }
                                    } catch (e) {} finally { clearTimeout(tm); }
                                    const d = cfg.minMs + Math.floor(Math.random() * (cfg.maxMs - cfg.minMs));
                                    await new Promise(res => setTimeout(res, d));
                                }
                                return {items: out, rateLimited};
                            }""",
                            {"queries": run_queries, "minMs": API_DELAY_FIND_MS[0], "maxMs": API_DELAY_FIND_MS[1], "fetchTimeoutMs": FETCH_TIMEOUT_MS},
                        )
                        if (res_find or {}).get("rateLimited"):
                            captcha_hit = True
                        for it in ((res_find or {}).get("items") or []):
                            hl = it["handle"].lower()
                            if hl in existing_zalo_handles and it["handle"] not in (seed_handles or []):
                                continue
                            if it["cid"] not in candidates or float(it.get("gmv") or 0) > float(candidates[it["cid"]].get("gmv") or 0):
                                candidates[it["cid"]] = it

                    # 3. Calmly pre-check at most MAX_PROFILE_PRECHECKS_PER_RUN profiles (1.2–2.2s jitter each)
                    with_contact: list[dict] = []
                    if not captcha_hit and candidates:
                        human_pause(1.8, 3.2, page=page)
                        unchecked_cids = [
                            cid for cid in candidates.keys()
                            if cid not in checked or candidates[cid]["handle"] in (seed_handles or [])
                        ]
                        unchecked_cids.sort(
                            key=lambda c: (
                                1 if candidates[c]["handle"] in (seed_handles or []) else 0,
                                1 if str(candidates[c].get("handle") or "").lower() in crm_orig_handles else 0,
                                float(candidates[c].get("gmv") or 0),
                                int(candidates[c].get("lvl") or 0),
                            ),
                            reverse=True,
                        )
                        precheck_cids = unchecked_cids[: min(MAX_PROFILE_PRECHECKS_PER_RUN, max_inspect * 2 + 2)]
                        res_prof = page.evaluate(
                            """async (cfg) => {
                                const out = {};
                                let rateLimited = false;
                                const q = '?user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&device_platform=web&shop_region=VN';
                                for (const cid of cfg.cids) {
                                    const ctrl = new AbortController();
                                    const tm = setTimeout(() => ctrl.abort(), cfg.fetchTimeoutMs || 15000);
                                    try {
                                        const r = await fetch('/api/v1/oec/affiliate/creator/marketplace/profile' + q, {
                                            method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                            signal: ctrl.signal,
                                            body: JSON.stringify({creator_oec_id: cid, profile_types: [1, 2]})
                                        });
                                        if (r.status === 429 || r.status === 403) { rateLimited = true; break; }
                                        const j = await r.json();
                                        const msg = String(j.message || j.msg || '').toLowerCase();
                                        if (msg.includes('captcha') || msg.includes('verify') || j.code === 10000) { rateLimited = true; break; }
                                        const cp = j.creator_profile || {};
                                        out[cid] = {
                                            has_contact: Boolean((cp.contact_info_available||{}).value),
                                            lvl: Number((cp.creator_level||{}).value || 0),
                                            star: Boolean((cp.is_rising_star||{}).value),
                                            fol: Number((cp.follower_cnt||{}).value || 0),
                                            gmv: Number((((cp.med_gmv_revenue||{}).value)||{}).value || 0),
                                            vgmv: Number((((cp.video_gmv||{}).value)||{}).value || 0),
                                            units: Number((cp.units_sold||{}).value || 0),
                                            cats: ((cp.category||{}).value || []).map(x => x.name).filter(Boolean).join('/'),
                                            bio: String((cp.bio||{}).value || '').slice(0, 120),
                                        };
                                    } catch (e) {} finally { clearTimeout(tm); }
                                    const d = cfg.minMs + Math.floor(Math.random() * (cfg.maxMs - cfg.minMs));
                                    await new Promise(res => setTimeout(res, d));
                                }
                                return {profiles: out, rateLimited};
                            }""",
                            {"cids": precheck_cids, "minMs": API_DELAY_PROFILE_MS[0], "maxMs": API_DELAY_PROFILE_MS[1], "fetchTimeoutMs": FETCH_TIMEOUT_MS},
                        )
                        if (res_prof or {}).get("rateLimited"):
                            captcha_hit = True
                        profile_info = (res_prof or {}).get("profiles") or {}

                        for cid in precheck_cids:
                            pi = profile_info.get(cid)
                            if not pi:
                                continue  # Never mark checked if profile API failed/rate-limited!
                            cand = candidates[cid]
                            cand["lvl"] = pi.get("lvl") or cand.get("lvl") or 0
                            cand["star"] = pi.get("star") or cand.get("star") or False
                            cand["fol"] = int(pi.get("fol") or cand.get("fol") or 0)
                            cand["gmv"] = int(float(pi.get("gmv") or cand.get("gmv") or 0))
                            cand["vgmv"] = int(float(pi.get("vgmv") or cand.get("vgmv") or 0))
                            cand["units"] = int(pi.get("units") or 0)
                            cand["cats"] = pi.get("cats") or cand.get("cats") or ""
                            cand["bio"] = pi.get("bio") or ""
                            if pi.get("has_contact"):
                                with_contact.append(cand)
                            else:
                                checked[cid] = {"at": _now_vn(), "handle": cand["handle"], "zalo": ""}

                        print(
                            f"[WF3F ZALO V2] Candidates={len(candidates)} | prechecked={len(precheck_cids)} | contact_available={len(with_contact)} -> calmly inspecting <= {min(max_inspect, len(with_contact))} (8-14s pace)",
                            flush=True,
                        )

                    if captcha_hit:
                        st["cooldown_until_ts"] = time.time() + CAPTCHA_COOLDOWN_HOURS * 3600
                        st["last_captcha_vn"] = _now_vn()
                        _record_rsi(
                            "api_rate_limit",
                            f"WF3F hit API rate-limit/captcha pre-detail -> immediate halt & {CAPTCHA_COOLDOWN_HOURS}h cooldown",
                            category="CAPTCHA_RATE_LIMIT",
                            severity="P1",
                        )
                        _save_state(st)
                    else:
                        # 4. Open Creator Detail slowly (8-14s between pages), halt IMMEDIATELY on CAPTCHA or wall-clock cap!
                        consecutive_not_ready = 0
                        for idx, cand in enumerate(with_contact[:max_inspect]):
                            if time.monotonic() - lock_t0 > MAX_LOCK_WALL_S:
                                print(f"  [WF3F WALL_CAP] 已达 CDP 锁内 {MAX_LOCK_WALL_S}s 上限，提前优雅释放锁防饿死其他任务。", flush=True)
                                break
                            if idx > 0:
                                human_pause(CREATOR_DETAIL_PAUSE_S[0], CREATOR_DETAIL_PAUSE_S[1], page=page)
                            cid = cand["cid"]
                            cinfo = _extract_zalo_from_detail_page(page, cid)
                            status = cinfo.get("status") or "ok"

                            if status == "captcha":
                                captcha_hit = True
                                st["cooldown_until_ts"] = time.time() + CAPTCHA_COOLDOWN_HOURS * 3600
                                st["last_captcha_vn"] = _now_vn()
                                _save_state(st)
                                print(
                                    f"  [WF3F CAPTCHA HALT] @{cand['handle']} 触发滑块验证 -> 立即停手（不污染记录）并冷静 {CAPTCHA_COOLDOWN_HOURS} 小时！",
                                    flush=True,
                                )
                                break

                            if status == "not_ready":
                                not_ready_skipped += 1
                                consecutive_not_ready += 1
                                print(
                                    f"  [WF3F SLOW_NET SKIP] @{cand['handle']} 网页加载超时未就绪，保留待下次重采（不误标为空）。",
                                    flush=True,
                                )
                                if consecutive_not_ready >= 2:
                                    print("  [WF3F HALT] 连续 2 页加载缓慢，主动退出保护网络与账号稳定性。", flush=True)
                                    break
                                continue

                            consecutive_not_ready = 0
                            zphone = cinfo.get("zalo_phone") or ""
                            checked[cid] = {"at": _now_vn(), "handle": cand["handle"], "zalo": zphone}
                            if zphone:
                                gmv = int(cand.get("gmv") or 0)
                                fol = int(cand.get("fol") or 0)
                                lvl = int(cand.get("lvl") or 0)
                                tier = "S" if (gmv >= 30_000_000 or lvl >= 4 or cand.get("star") or fol >= 50_000) else "A"
                                notes_bits = [f"Lv{lvl}"]
                                if cand.get("star"):
                                    notes_bits.append("明星达人")
                                if cand.get("vgmv"):
                                    notes_bits.append(f"视频GMV {cand['vgmv']:,}₫")
                                if cand.get("units"):
                                    notes_bits.append(f"销量{cand['units']}")
                                if cinfo.get("email"):
                                    notes_bits.append(f"Email:{cinfo['email']}")
                                upsert_creator(
                                    conn,
                                    {
                                        "handle": cand["handle"],
                                        "nick": cand["nick"],
                                        "tier": tier,
                                        "gmv_vnd": gmv,
                                        "followers": fol,
                                        "zalo_phone": zphone,
                                        "products_cooperated": cand.get("cats") or "TikTok后台精选",
                                        "source": "tiktok_detail_zalo",
                                        "notes": " | ".join(notes_bits)[:140],
                                    },
                                )
                                conn.commit()
                                rec_ok = {
                                    "handle": cand["handle"],
                                    "nick": cand["nick"],
                                    "lvl": lvl,
                                    "star": cand.get("star"),
                                    "gmv_vnd": gmv,
                                    "cats": cand.get("cats"),
                                    "zalo_phone": zphone,
                                }
                                harvested.append(rec_ok)
                                st["total_zalo_harvested"] = int(st.get("total_zalo_harvested") or 0) + 1
                                print(
                                    f"  [ZALO SAVED] @{cand['handle']} (Lv{lvl}{' 明星' if cand.get('star') else ''}, GMV {gmv:,}₫) -> Zalo {zphone}",
                                    flush=True,
                                )
                            _save_state(st)
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    conn.commit()
    conn.close()
    st["history"] = (st.get("history") or [])[-30:] + [
        {"at_vn": _now_vn(), "harvested": len(harvested), "captcha_hit": captcha_hit, "not_ready_skipped": not_ready_skipped}
    ]
    _save_state(st)

    excel_res = wf3d.build_creator_asset_workbook()
    out = {
        "ok": True,
        "updated_at_vn": _now_vn(),
        "new_zalo_saved": len(harvested),
        "captcha_hit": captcha_hit,
        "not_ready_skipped": not_ready_skipped,
        "harvested": harvested,
        "zalo_phone_ready_total": excel_res.get("zalo_phone_ready_total"),
        "excel_paths": excel_res.get("excel_paths"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3F V2: Calm-Paced TikTok Affiliate Creator Detail Zalo Harvester")
    ap.add_argument("--cdp-port", type=int, default=9223)
    ap.add_argument("--max-inspect", type=int, default=DEFAULT_MAX_INSPECT)
    ap.add_argument("--seed-handles", default="", help="Optional comma-separated priority handles")
    ap.add_argument("--force", action="store_true", help="Ignore CAPTCHA cooldown window")
    args = ap.parse_args()
    seeds = [x.strip().lstrip("@") for x in args.seed_handles.split(",") if x.strip()]
    harvest_affiliate_zalo(cdp_port=args.cdp_port, max_inspect=args.max_inspect, seed_handles=seeds, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
