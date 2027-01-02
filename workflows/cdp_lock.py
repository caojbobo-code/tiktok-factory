#!/usr/bin/env python3
"""
Cross-process file lock & 3-Lane Chrome launcher for isolated CDP sessions:
  - Port 9222 (`config/seller_browser_profile`, `config/.cdp9222.lock`):
      Dedicated to Local Store `Kim Cát Tâm Điện` ops (WF5 Creative Uploader, WF8 Campaigns, WF9 V3 Listings, WF2 Listings).
  - Port 9223 (`config/seller_browser_profile_affiliate`, `config/.cdp9223.lock`):
      Dedicated 7x24 Affiliate Chrome window (WF3 Single-SKU Outreach + WF6 Inbox/VIP Follow-up).
  - Port 9224 (`config/seller_browser_profile_jackcao`, `config/.cdp9224.lock`):
      Dedicated Cross-Border Racing Test Store `jackcao` (7494941859874899251) + Miaoshou ERP + 1688 window!
      Strictly isolated profile so cross-border `jackcao` cookies NEVER mix with local store `Kim Cát Tâm Điện`!
Auto-recovers stale locks if the owning PID no longer exists.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401 - keep Playwright node.exe & subprocesses 100% console-free
except Exception:
    pass
PROFILE_9222 = ROOT / "config/seller_browser_profile"
PROFILE_9223 = ROOT / "config/seller_browser_profile_affiliate"
PROFILE_9224 = ROOT / "config/seller_browser_profile_jackcao"

PORT_PROFILES = {
    9222: PROFILE_9222,
    9223: PROFILE_9223,
    9224: PROFILE_9224,
}

PORT_DEFAULT_URLS = {
    9222: ["https://seller-vn.tiktok.com/ads-creation/manage-analyze?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video"],
    9223: ["https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id=7494953502464379278"],
    9224: [
        "https://seller.tiktokglobalshop.com/product/manage",
        "https://erp.91miaoshou.com/",
        "https://www.1688.com/",
    ],
}


def lock_path_for_port(port: int) -> Path:
    return ROOT / f"config/.cdp{int(port)}.lock"


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        # NOTE: on Windows os.kill(pid, 0) calls TerminateProcess(pid, 0) and KILLS the
        # lock holder silently (exit code 0). Probe liveness via OpenProcess instead.
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return k32.GetLastError() == 5  # access denied => exists
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def cdp_is_up(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{int(port)}/json/version", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _find_chrome_exe() -> str:
    for cand in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(cand).exists():
            return cand
    return "chrome.exe"


def install_bytedance_blocker(page):
    """Block `bytedance://` / `snssdk*://` / `aweme://` deep-link probes inside Playwright pages
    so Windows never pops up '获取打开此 bytedance 链接的应用'."""
    js = """() => {
        const isBlocked = (u) => typeof u === 'string' && /^(bytedance|snssdk\\d*|aweme|lark|feishu):/i.test(u.trim());
        const origOpen = window.open;
        window.open = function(url, ...rest) {
            if (isBlocked(url)) return null;
            return origOpen.call(this, url, ...rest);
        };
        document.addEventListener('click', (e) => {
            const a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
            if (a && isBlocked(a.getAttribute('href'))) {
                e.preventDefault();
                e.stopImmediatePropagation();
            }
        }, true);
    }"""
    try:
        page.add_init_script(js)
    except Exception:
        pass
    try:
        page.evaluate(js)
    except Exception:
        pass


def ensure_cdp_browser(
    port: int = 9223,
    profile_dir: Path | None = None,
    start_url: str | list[str] | None = None,
    sync_from_port: int | None = 9222,
) -> bool:
    """Ensure a dedicated Chrome CDP window is listening on `port`.
    - Port 9222: Local store ops (WF5/WF8/WF9)
    - Port 9223: Local store 7x24 Affiliate (mirrors cookies from 9222 when available)
    - Port 9224: Cross-border `jackcao` + Miaoshou ERP + 1688 (NEVER syncs local store cookies!)
    """
    port = int(port)
    if cdp_is_up(port):
        return True
    pdir = profile_dir or PORT_PROFILES.get(port, PROFILE_9222)
    pdir.mkdir(parents=True, exist_ok=True)
    if start_url is None:
        urls = PORT_DEFAULT_URLS.get(port, PORT_DEFAULT_URLS[9222])
    elif isinstance(start_url, str):
        urls = [start_url]
    else:
        urls = list(start_url)
    # Never mix local store cookies into jackcao cross-border profile 9224!
    if port == 9224:
        sync_from_port = None
    exe = _find_chrome_exe()
    ext_flags: list[str] = []
    if port == 9223:
        b_ext_dir = ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo"
        if (b_ext_dir / "manifest.json").exists():
            ext_flags = [f"--load-extension={b_ext_dir}"]
    cmd = [
        exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={pdir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-blink-features=AutomationControlled",
        "--window-size=1440,920",
        *ext_flags,
        *urls,
    ]
    kwargs: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        base_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
        try:
            subprocess.Popen(cmd, creationflags=(base_flags | breakaway), **kwargs)
        except OSError:
            subprocess.Popen(cmd, creationflags=base_flags, **kwargs)
    else:
        subprocess.Popen(cmd, start_new_session=True, **kwargs)
    for _ in range(25):
        if cdp_is_up(port, timeout=1.5):
            break
        time.sleep(0.8)
    if not cdp_is_up(port):
        return False

    if sync_from_port and int(sync_from_port) != port and cdp_is_up(sync_from_port):
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                b_src = p.chromium.connect_over_cdp(f"http://127.0.0.1:{int(sync_from_port)}", timeout=6000)
                src_cookies = b_src.contexts[0].cookies()
                tk_cookies = [c for c in src_cookies if "tiktok" in (c.get("domain") or "").lower()]
                if tk_cookies:
                    b_dst = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=6000)
                    b_dst.contexts[0].add_cookies(tk_cookies)
                    if b_dst.contexts[0].pages:
                        try:
                            b_dst.contexts[0].pages[0].goto(urls[0], wait_until="domcontentloaded", timeout=20000)
                        except Exception:
                            pass
                    print(f"[CDP {port}] 已自动同步 {len(tk_cookies)} 条 TikTok 登录 Cookie（免重复扫码，7x24 独立窗口就绪）！", flush=True)
        except Exception as exc:
            print(f"[CDP {port}] Cookie 同步提示: {exc}", flush=True)
    return True


DEFAULT_MAX_LOCK_AGE_S = 2400  # 40 min hard ceiling: evicts hung zombie processes (e.g. 5.5h stuck CDP holder)


def _terminate_hung_pid(pid: int) -> bool:
    """Best-effort terminate a provably hung CDP lock holder (>max_lock_age_s)."""
    if pid <= 0 or pid == os.getpid():
        return False
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(int(pid)), "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
            )
            return True
        os.kill(int(pid), 9)
        return True
    except Exception:
        return False


@contextmanager
def acquire_cdp_lock(
    owner: str,
    wait_timeout_s: int = 600,
    port: int = 9222,
    max_lock_age_s: int = DEFAULT_MAX_LOCK_AGE_S,
):
    lpath = lock_path_for_port(port)
    lpath.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    notified = False
    while True:
        try:
            fd = os.open(str(lpath), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "owner": owner,
                        "port": port,
                        "pid": os.getpid(),
                        "acquired_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "acquired_ts": time.time(),
                    },
                    f,
                )
            break
        except FileExistsError:
            stale = False
            holder = "unknown"
            try:
                info = json.loads(lpath.read_text(encoding="utf-8"))
                holder_pid = int(info.get("pid") or 0)
                holder = f"{info.get('owner')} (PID {holder_pid})"
                lock_age_s = max(0.0, time.time() - float(info.get("acquired_ts") or lpath.stat().st_mtime))
                if not _pid_alive(holder_pid):
                    stale = True
                elif max_lock_age_s > 0 and lock_age_s > float(max_lock_age_s):
                    print(
                        f"[{owner}] ⚠️ CDP {port} 锁已被 {holder} 僵死占用 {int(lock_age_s)}s (>{max_lock_age_s}s)，自动清理僵尸锁防饥饿！",
                        flush=True,
                    )
                    _inline_rsi_log(
                        owner,
                        "cdp_lock_zombie_evict",
                        f"Evicted hung CDP {port} lock held by {holder} for {int(lock_age_s)}s (> {max_lock_age_s}s)",
                        category="LOCK_STARVATION",
                        severity="P1",
                        context={"port": port, "holder": holder, "lock_age_s": int(lock_age_s)},
                    )
                    _terminate_hung_pid(holder_pid)
                    stale = True
            except Exception:
                if lpath.exists() and (time.time() - lpath.stat().st_mtime > 10):
                    stale = True
            if stale:
                try:
                    lpath.unlink(missing_ok=True)
                except Exception:
                    pass
                continue
            if time.time() - t0 > wait_timeout_s:
                raise TimeoutError(f"等待 Chrome CDP {port} 锁超时 ({wait_timeout_s}s)，当前占用者：{holder}")
            if not notified:
                print(f"[{owner}] 专用 Chrome (CDP {port}) 正由 {holder} 使用，排队等待释放（互不冲突）...", flush=True)
                notified = True
            time.sleep(3)
    try:
        yield
    finally:
        # Calm 3s settle breather so back-to-back tasks never snap-open/snap-close tabs in Chrome!
        try:
            time.sleep(3.0)
        except Exception:
            pass
        try:
            if lpath.exists():
                info = json.loads(lpath.read_text(encoding="utf-8"))
                if int(info.get("pid") or 0) == os.getpid():
                    lpath.unlink(missing_ok=True)
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════════
# Universal Calm-Pacing, Page-Readiness Gate & Instant-RSI CAPTCHA Circuit-Breaker
# Boss Directive (2026-12-24):
#   - NEVER act before page skeletons / spinners finish loading!
#   - NEVER rush API/page calls (slow & steady > fast & buggy)!
#   - On CAPTCHA or slow-load failure: log to RSI IMMEDIATELY (0s delay) & stop!
#   - ABSOLUTE RULE: has_captcha() is strictly READ-ONLY; NEVER interact with/bypass CAPTCHA!
# ══════════════════════════════════════════════════════════════════════════════

CAPTCHA_TEXT_TOKENS: tuple[str, ...] = (
    "请完成下列验证后继续",
    "按住左边按钮拖动",
    "拖动完成上方拼图",
    "verify to continue",
    "drag the slider",
    "complete the verification",
    "puzzle verification",
)


def _inline_rsi_log(
    workflow: str,
    step: str,
    message: str,
    *,
    category: str,
    severity: str = "P1",
    context: dict | None = None,
) -> None:
    """Record browser friction/CAPTCHA immediately into SQLite RSI DB (never waits for 3h patrol)."""
    try:
        eng_dir = str(ROOT / "engine")
        if eng_dir not in sys.path:
            sys.path.insert(0, eng_dir)
        import rsi_telemetry as rsi  # type: ignore

        rsi.record_event(
            workflow or "browser_cdp",
            step or "page_ready",
            message,
            category=category,
            severity=severity,
            context=context or {},
        )
    except Exception:
        pass


def human_pause(min_s: float = 2.5, max_s: float = 5.5, page=None) -> float:
    """Calm randomized human-like delay (prevents machine-gun cadence & lets network breathe)."""
    lo = max(0.3, float(min_s))
    hi = max(lo, float(max_s))
    secs = random.uniform(lo, hi)
    if page is not None:
        try:
            page.wait_for_timeout(int(secs * 1000))
            return secs
        except Exception:
            pass
    time.sleep(secs)
    return secs


def has_captcha(page) -> bool:
    """Read-only DOM check for TikTok/ByteDance CAPTCHA or slider verification popup."""
    try:
        res = page.evaluate(
            """(tokens) => {
                const txt = ((document.body && document.body.innerText) || '').toLowerCase();
                for (const t of tokens) {
                    if (txt.includes(t.toLowerCase())) return true;
                }
                const sels = [
                    '#captcha_container',
                    '[id*="captcha-verify"]',
                    '[class*="secsdk-captcha"]',
                    '[class*="captcha_verify"]',
                    'iframe[src*="captcha"]',
                    'iframe[src*="verify"]'
                ];
                for (const s of sels) {
                    for (const el of document.querySelectorAll(s)) {
                        const r = el.getBoundingClientRect();
                        const st = window.getComputedStyle(el);
                        if (r.width > 40 && r.height > 40 && st.display !== 'none' && st.visibility !== 'hidden' && parseFloat(st.opacity || '1') > 0.05) {
                            return true;
                        }
                    }
                }
                return false;
            }""",
            list(CAPTCHA_TEXT_TOKENS),
        )
        return bool(res)
    except Exception:
        return False


def is_login_or_session_redirect(expected_url: str, current_url: str, body_text: str = "") -> bool:
    """Detect TikTok Seller/Affiliate unauthenticated login or global-landing redirects so wait_page_ready
    fast-fails in ~1s instead of burning 32s x 2 retries and emitting bogus PAGE_LOAD_TIMEOUT."""
    cur = str(current_url or "").strip().lower()
    exp = str(expected_url or "").strip().lower()
    if not cur:
        return False
    # Never treat intentional navigation to a login page as an unexpected redirect
    if "/account/login" in exp or "/passport/" in exp:
        return False
    if "/account/login" in cur or "/passport/login" in cur or "/login?redirect_url=" in cur:
        return True
    # Authenticated sub-path bounced back to bare global landing `https://seller.tiktok.com/`
    if exp and ("seller-vn.tiktok.com/" in exp or "affiliate.tiktok.com/" in exp):
        cur_base = cur.split("?", 1)[0].rstrip("/")
        if cur_base in ("https://seller.tiktok.com", "https://seller-vn.tiktok.com"):
            return True
    return False


def _is_page_closed_error(exc: Exception | str) -> bool:
    s = str(exc or "").lower()
    return (
        "target page, context or browser has been closed" in s
        or "target closed" in s
        or "browser has been closed" in s
        or "page closed" in s
    )


def _page_is_closed(page) -> bool:
    try:
        fn = getattr(page, "is_closed", None)
        return bool(fn()) if callable(fn) else False
    except Exception:
        return True


def wait_page_ready(
    page,
    *,
    ready_selector: str | None = None,
    ready_text_any: tuple[str, ...] | list[str] = (),
    min_text_len: int = 80,
    timeout_ms: int = 28000,
    settle_ms: int = 1500,
    poll_ms: int = 650,
    workflow: str = "",
    step: str = "page_ready",
    expected_url: str = "",
    log_rsi: bool = True,
) -> dict:
    """Wait patiently until blocking masks/skeletons vanish AND real content renders; abort immediately on CAPTCHA.

    RSI Fix (2026-12-24):
      TikTok Seller/Affiliate pages often keep 1-4 background `.arco-skeleton` / `[aria-busy="true"]`
      widgets mounted in sidebars/charts permanently even after main content is 100% interactive.
      We distinguish hard `blocking_masks` (which ALWAYS block) from `bg_loaders`:
        - First 5.5s: require BOTH `blocking_masks == 0` AND `visible_loaders == 0`.
        - After >=5.5s: if `blocking_masks == 0`, `sel_ok && txt_ok`, real `text_len >= max(min_text_len, 240)`
          has stabilized across 2 consecutive polls, and target text/selector (if provided) is visibly rendered,
          treat as ready (`ok_with_bg_loaders`) instead of burning 30s and firing false PAGE_LOAD_TIMEOUT!
    """
    t0 = time.time()
    deadline = t0 + max(3000, int(timeout_ms)) / 1000.0
    last_snap: dict = {}
    prev_text_len: int = -1
    stable_polls: int = 0
    has_explicit_target = bool(ready_selector or (ready_text_any and len(ready_text_any) > 0))

    while time.time() < deadline:
        if _page_is_closed(page):
            return {
                "ready": False,
                "captcha": False,
                "page_closed": True,
                "reason": "page_closed",
                "elapsed_ms": int((time.time() - t0) * 1000),
                "url": "",
            }
        if has_captcha(page):
            elapsed_ms = int((time.time() - t0) * 1000)
            url_now = ""
            try:
                url_now = page.url or ""
            except Exception:
                pass
            _inline_rsi_log(
                workflow or "browser_cdp",
                step,
                f"CAPTCHA/Slider detected while waiting for page ready ({url_now[:140]}) -> immediate circuit-breaker halt",
                category="CAPTCHA_RATE_LIMIT",
                severity="P1",
                context={"url": url_now[:200], "elapsed_ms": elapsed_ms},
            )
            return {
                "ready": False,
                "captcha": True,
                "reason": "captcha_detected",
                "elapsed_ms": elapsed_ms,
                "url": url_now,
            }

        try:
            snap = page.evaluate(
                """(cfg) => {
                    const rs = document.readyState || '';
                    const txt = ((document.body && document.body.innerText) || '').trim();
                    const textLen = txt.length;
                    const loadingOnly = /^(加载中|loading\\.*|请稍候\\.*)$/i.test(txt);
                    let visibleLoaders = 0;
                    let blockingMasks = 0;
                    const maskSels = [
                        '.arco-spin-mask',
                        '[class*="loading-mask"]',
                        '[class*="page-loading"]'
                    ];
                    const loaderSels = [
                        '.arco-skeleton',
                        '[class*="skeleton-animation"]',
                        '[class*="skeleton-image"]',
                        '[class*="skeleton-text"]',
                        '.arco-spin-loading',
                        '[class*="pulse-loading"]',
                        '[aria-busy="true"]'
                    ];
                    const vw = window.innerWidth || 1440;
                    const vh = window.innerHeight || 900;
                    const isVis = (el, minW, minH) => {
                        const r = el.getBoundingClientRect();
                        if (r.width < minW || r.height < minH) return false;
                        if (r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) return false;
                        const st = window.getComputedStyle(el);
                        if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') <= 0.05) return false;
                        return true;
                    };
                    for (const sel of maskSels) {
                        for (const el of document.querySelectorAll(sel)) {
                            if (isVis(el, 80, 80)) blockingMasks++;
                        }
                    }
                    const seen = new Set();
                    for (const sel of loaderSels) {
                        for (const el of document.querySelectorAll(sel)) {
                            if (seen.has(el)) continue;
                            seen.add(el);
                            // Ignore Arco wrapper containers that already hold rendered business text!
                            if ((el.innerText || '').trim().length >= 8) continue;
                            if (isVis(el, 28, 20)) visibleLoaders++;
                        }
                    }
                    let selOk = true;
                    if (cfg.ready_selector) {
                        const m = document.querySelector(cfg.ready_selector);
                        if (!m) {
                            selOk = false;
                        } else {
                            const r = m.getBoundingClientRect();
                            const st = window.getComputedStyle(m);
                            selOk = r.width > 0 && r.height > 0 && st.display !== 'none' && st.visibility !== 'hidden';
                        }
                    }
                    let txtOk = true;
                    if (cfg.ready_text_any && cfg.ready_text_any.length > 0) {
                        const low = txt.toLowerCase();
                        txtOk = cfg.ready_text_any.some(k => low.includes(String(k).toLowerCase()));
                    }
                    const isNotFound = (
                        rs === 'complete'
                        && visibleLoaders === 0
                        && blockingMasks === 0
                        && textLen > 0
                        && textLen < 240
                        && /(404|page not found|cannot get|not found|页面不存在|找不到页面)/i.test(txt)
                    );
                    return {
                        ready_state: rs,
                        text_len: textLen,
                        loading_only: loadingOnly,
                        visible_loaders: visibleLoaders,
                        blocking_masks: blockingMasks,
                        sel_ok: selOk,
                        txt_ok: txtOk,
                        is_not_found: isNotFound,
                    };
                }""",
                {
                    "ready_selector": ready_selector or "",
                    "ready_text_any": list(ready_text_any or ()),
                },
            )
            last_snap = snap or {}
            elapsed_ms = int((time.time() - t0) * 1000)
            cur_len = int(last_snap.get("text_len") or 0)
            if cur_len > 0 and prev_text_len > 0 and abs(cur_len - prev_text_len) <= 40:
                stable_polls += 1
            else:
                stable_polls = 0
            prev_text_len = cur_len

            rs_ok = last_snap.get("ready_state") == "complete" or (
                last_snap.get("ready_state") == "interactive" and elapsed_ms >= 6000
            )
            b_masks = int(last_snap.get("blocking_masks") or 0)
            v_loaders = int(last_snap.get("visible_loaders") or 0)
            if last_snap.get("is_not_found") and stable_polls >= 1 and elapsed_ms >= 800:
                url_now = getattr(page, "url", "") or ""
                return {
                    "ready": False,
                    "captcha": False,
                    "not_found": True,
                    "reason": "http_404_not_found",
                    "elapsed_ms": elapsed_ms,
                    "url": url_now,
                    **last_snap,
                }
            url_now = ""
            try:
                url_now = getattr(page, "url", "") or ""
            except Exception:
                pass
            if (
                rs_ok
                and b_masks == 0
                and v_loaders == 0
                and stable_polls >= 1
                and elapsed_ms >= 800
                and is_login_or_session_redirect(expected_url, url_now)
            ):
                _inline_rsi_log(
                    workflow or "browser_cdp",
                    step,
                    f"Session login/landing redirect detected ({url_now[:140]}) -> fast-fail without 30s timeout",
                    category="AUTH_SESSION_EXPIRED",
                    severity="P1",
                    context={"url": url_now[:200], "expected_url": (expected_url or "")[:160], "elapsed_ms": elapsed_ms},
                )
                return {
                    "ready": False,
                    "captcha": False,
                    "login_required": True,
                    "reason": "session_login_redirect",
                    "elapsed_ms": elapsed_ms,
                    "url": url_now,
                    **last_snap,
                }
            content_ok = (
                rs_ok
                and not last_snap.get("loading_only")
                and b_masks == 0
                and cur_len >= int(min_text_len)
                and bool(last_snap.get("sel_ok", True))
                and bool(last_snap.get("txt_ok", True))
            )
            clean_ready = content_ok and v_loaders == 0
            bg_loader_ready = (
                content_ok
                and v_loaders > 0
                and elapsed_ms >= 5500
                and stable_polls >= 2
                and (has_explicit_target or cur_len >= max(int(min_text_len), 260))
            )
            if clean_ready or bg_loader_ready:
                if settle_ms > 0:
                    try:
                        page.wait_for_timeout(int(settle_ms))
                    except Exception:
                        time.sleep(settle_ms / 1000.0)
                if has_captcha(page):
                    url_now = getattr(page, "url", "") or ""
                    _inline_rsi_log(
                        workflow or "browser_cdp",
                        step,
                        f"CAPTCHA appeared during settle window ({url_now[:140]}) -> immediate halt",
                        category="CAPTCHA_RATE_LIMIT",
                        severity="P1",
                        context={"url": url_now[:200], "elapsed_ms": int((time.time() - t0) * 1000)},
                    )
                    return {
                        "ready": False,
                        "captcha": True,
                        "reason": "captcha_detected_after_settle",
                        "elapsed_ms": int((time.time() - t0) * 1000),
                        "url": url_now,
                    }
                return {
                    "ready": True,
                    "captcha": False,
                    "reason": "ok" if clean_ready else "ok_with_bg_loaders",
                    "elapsed_ms": int((time.time() - t0) * 1000),
                    **last_snap,
                }
        except Exception as exc:
            if _is_page_closed_error(exc) or _page_is_closed(page):
                return {
                    "ready": False,
                    "captcha": False,
                    "page_closed": True,
                    "reason": "page_closed",
                    "elapsed_ms": int((time.time() - t0) * 1000),
                    "url": "",
                    "eval_error": str(exc)[:140],
                }
            last_snap = {"eval_error": str(exc)[:140]}

        try:
            page.wait_for_timeout(int(poll_ms))
        except Exception:
            time.sleep(poll_ms / 1000.0)

    elapsed_ms = int((time.time() - t0) * 1000)
    url_now = ""
    try:
        url_now = page.url or ""
    except Exception:
        pass
    if log_rsi:
        _inline_rsi_log(
            workflow or "browser_cdp",
            step,
            f"Page not ready after {elapsed_ms}ms (loaders={last_snap.get('visible_loaders')}, text_len={last_snap.get('text_len')}, url={url_now[:120]})",
            category="PAGE_LOAD_TIMEOUT",
            severity="P1",
            context={"url": url_now[:200], "elapsed_ms": elapsed_ms, "snapshot": last_snap},
        )
    return {
        "ready": False,
        "captcha": False,
        "reason": "timeout_not_ready",
        "elapsed_ms": elapsed_ms,
        "url": url_now,
        **last_snap,
    }


def goto_and_wait_ready(
    page,
    url: str,
    *,
    ready_selector: str | None = None,
    ready_text_any: tuple[str, ...] | list[str] = (),
    min_text_len: int = 80,
    nav_timeout_ms: int = 40000,
    ready_timeout_ms: int = 28000,
    settle_ms: int = 1500,
    retries: int = 1,
    workflow: str = "",
    step: str = "goto",
) -> dict:
    """Navigate with generous network tolerance, wait until truly loaded (zero skeleton), retry once on slow network, never retry CAPTCHA."""
    last_res: dict = {"ready": False, "captcha": False, "reason": "not_started"}
    for attempt in range(max(0, int(retries)) + 1):
        is_final_attempt = attempt >= int(retries)
        if _page_is_closed(page):
            return {"ready": False, "captcha": False, "page_closed": True, "reason": "page_closed", "url": ""}
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=int(nav_timeout_ms))
        except Exception as exc:
            if _is_page_closed_error(exc) or _page_is_closed(page):
                return {
                    "ready": False,
                    "captcha": False,
                    "page_closed": True,
                    "reason": "page_closed",
                    "error": str(exc)[:140],
                    "url": "",
                }
            if is_final_attempt:
                _inline_rsi_log(
                    workflow or "browser_cdp",
                    step,
                    f"Navigation timeout/error on {url[:120]}: {str(exc)[:140]}",
                    category="PAGE_LOAD_TIMEOUT",
                    severity="P1",
                    context={"url": url[:200], "attempt": attempt + 1},
                )
        res = wait_page_ready(
            page,
            ready_selector=ready_selector,
            ready_text_any=ready_text_any,
            min_text_len=min_text_len,
            timeout_ms=ready_timeout_ms,
            settle_ms=settle_ms,
            workflow=workflow,
            step=step,
            expected_url=url,
            log_rsi=is_final_attempt,
        )
        last_res = res
        if res.get("ready") or res.get("captcha") or res.get("not_found") or res.get("login_required") or res.get("page_closed"):
            return res
        if not is_final_attempt:
            print(f"  [PAGE_READY RETRY] {workflow or 'cdp'} 网页尚未完全加载，冷静等待后重试一次...", flush=True)
            human_pause(3.0, 5.0, page=page)
    return last_res
