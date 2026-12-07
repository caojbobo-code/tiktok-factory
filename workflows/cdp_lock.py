#!/usr/bin/env python3
"""
Cross-process file lock & dual-Chrome launcher for shared CDP sessions:
  - Port 9222 (`config/seller_browser_profile`, `config/.cdp9222.lock`):
      Dedicated to Seller Center ops (WF5 Creative Uploader, WF8 Campaigns, WF9 V3 Listings, WF2 Listings).
  - Port 9223 (`config/seller_browser_profile_affiliate`, `config/.cdp9223.lock`):
      Dedicated 7x24 Affiliate Chrome window (WF3 Single-SKU Outreach + WF6 Inbox/VIP Follow-up)
      so Affiliate Outreach NEVER pauses while WF5 uploads videos or WF8/WF9 edits listings!
Auto-recovers stale locks if the owning PID no longer exists.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
PROFILE_9222 = ROOT / "config/seller_browser_profile"
PROFILE_9223 = ROOT / "config/seller_browser_profile_affiliate"


def lock_path_for_port(port: int) -> Path:
    return ROOT / f"config/.cdp{int(port)}.lock"


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True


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
    except PermissionError:
        return True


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


def ensure_cdp_browser(
    port: int = 9223,
    profile_dir: Path | None = None,
    start_url: str = "https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id=7494953502464379278",
    sync_from_port: int | None = 9222,
) -> bool:
    """Ensure a dedicated Chrome CDP window is listening on `port`.
    If newly launched on 9223 and 9222 is logged in, automatically mirrors TikTok session cookies via CDP!
    """
    port = int(port)
    if cdp_is_up(port):
        return True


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
    pdir = profile_dir or (PROFILE_9223 if port == 9223 else PROFILE_9222)
    pdir.mkdir(parents=True, exist_ok=True)
    exe = _find_chrome_exe()
    cmd = [
        exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={pdir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-blink-features=AutomationControlled",
        "--window-size=1440,920",
        start_url,
    ]
    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
    for _ in range(25):
        if cdp_is_up(port, timeout=1.5):
            break
        time.sleep(0.8)
    if not cdp_is_up(port):
        return False

    # Mirror logged-in TikTok cookies from 9222 -> 9223 over live CDP (zero file lock conflict!)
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
                            b_dst.contexts[0].pages[0].goto(start_url, wait_until="domcontentloaded", timeout=20000)
                        except Exception:
                            pass
                    print(f"[CDP {port}] 已自动同步 {len(tk_cookies)} 条 TikTok 登录 Cookie（免重复扫码，7x24 独立建联窗口就绪）！", flush=True)
        except Exception as exc:
            print(f"[CDP {port}] Cookie 同步提示: {exc}", flush=True)
    return True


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


@contextmanager
def acquire_cdp_lock(owner: str, wait_timeout_s: int = 600, port: int = 9222):
    lpath = lock_path_for_port(port)
    lpath.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    notified = False
    while True:
        try:
            fd = os.open(str(lpath), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"owner": owner, "port": port, "pid": os.getpid(), "acquired_at": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
            break
        except FileExistsError:
            stale = False
            holder = "unknown"
            try:
                info = json.loads(lpath.read_text(encoding="utf-8"))
                holder = f"{info.get('owner')} (PID {info.get('pid')})"
                if not _pid_alive(int(info.get("pid") or 0)):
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
        try:
            if lpath.exists():
                info = json.loads(lpath.read_text(encoding="utf-8"))
                if int(info.get("pid") or 0) == os.getpid():
                    lpath.unlink(missing_ok=True)
        except Exception:
            pass
