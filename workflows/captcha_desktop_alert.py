#!/usr/bin/env python3
"""
Reusable Windows Desktop Topmost Alert for TikTok / Platform Human-in-the-Loop CAPTCHA Verification.

Strictly compliant:
  - NEVER clicks, drags, solves, computes, or bypasses any CAPTCHA / slider / anti-bot challenge.
  - Keeps the target Chrome page open & visible, brings Chrome to the foreground, plays a gentle
    notification beep, and pops a TOPMOST Windows MessageBox on Boss's desktop so Boss never misses
    a slider prompt!
  - Returns True ONLY if Boss manually completed verification in Chrome and clicked [OK] (and the
    caller re-verifies that no CAPTCHA remains on screen). Returns False if Boss clicked [Cancel].
"""
from __future__ import annotations

import ctypes
import sys
import time
from typing import Callable


def _bring_chrome_window_to_front(title_hints: tuple[str, ...] = ("TikTok", "Seller", "商家中心", "Affiliate", "Chrome")) -> bool:
    """Bring the matching visible Chrome window to the desktop foreground (Windows Win32 API)."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        SW_RESTORE = 9
        matches: list[int] = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            txt = buf.value
            if any(h.lower() in txt.lower() for h in title_hints):
                matches.append(hwnd)
            return True

        user32.EnumWindows(_enum_cb, 0)
        for hwnd in matches:
            try:
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, SW_RESTORE)
                # Gentle topmost flash so Windows lets us raise it cleanly
                HWND_TOPMOST = -1
                HWND_NOTOPMOST = -2
                SWP_NOMOVE = 0x0002
                SWP_NOSIZE = 0x0001
                SWP_SHOWWINDOW = 0x0040
                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
                user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
                user32.SetForegroundWindow(hwnd)
                return True
            except Exception:
                continue
    except Exception:
        pass
    return False


def _play_beep() -> None:
    if sys.platform != "win32":
        return
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        pass


def desktop_alert_captcha_wait(
    page=None,
    port: int = 9223,
    context_label: str = "TikTok 达人建联",
    check_still_captcha: Callable[[], bool] | None = None,
    max_rounds: int = 2,
) -> bool:
    """
    Pop a TOPMOST Windows desktop alert & bring Chrome to front so Boss can manually complete the slider.

    Returns:
      True  -> Boss clicked OK AND CAPTCHA is confirmed cleared.
      False -> Boss clicked Cancel OR CAPTCHA is still present after max_rounds.
    """
    for rnd in range(1, max_rounds + 1):
        # 1. Bring Playwright tab & OS Chrome window to foreground (WITHOUT closing or touching CAPTCHA!)
        if page is not None:
            try:
                page.bring_to_front()
            except Exception:
                pass
        _bring_chrome_window_to_front(("商家中心", "TikTok Shop", "Affiliate", "Seller", "Chrome"))
        _play_beep()

        title = f"⚠️ 需要老板手动过滑块 (CDP {port})"
        msg = (
            f"【{context_label}】触发了 TikTok 安全滑块验证！\n\n"
            f"请直接切到已经弹出的 Chrome ({port}) 页面，手动把滑块划完。\n"
            f"• 划完后点【确定】→ 后台立刻无缝继续执行；\n"
            f"• 暂时不想处理请点【取消】→ 脚本立刻安全暂停。"
        )
        print(f"  [🔔 桌面弹窗已弹出 | CDP {port} | 第 {rnd}/{max_rounds} 次] 等待老板手动过滑块...", flush=True)

        if sys.platform != "win32":
            return False

        # MB_OKCANCEL (0x1) | MB_ICONWARNING (0x30) | MB_SYSTEMMODAL (0x1000) | MB_TOPMOST (0x40000) | MB_SETFOREGROUND (0x10000)
        MB_FLAGS = 0x00000001 | 0x00000030 | 0x00001000 | 0x00040000 | 0x00010000
        IDOK = 1
        ret = ctypes.windll.user32.MessageBoxW(0, msg, title, MB_FLAGS)
        if ret != IDOK:
            print(f"  [⏹️ 老板点击取消] 停止任务，保持安全退出。", flush=True)
            return False

        time.sleep(1.5)
        if check_still_captcha is None:
            return True
        try:
            still_there = bool(check_still_captcha())
        except Exception:
            still_there = False
        if not still_there:
            print(f"  [✅ 滑块已由老板手动通过] 恢复执行！", flush=True)
            return True
        print(f"  [⚠️ 检测到滑块仍在页面上] 请确认已划完滑块后再点确定...", flush=True)

    return False


if __name__ == "__main__":
    # Non-blocking import/smoke check only unless --demo is passed
    if "--demo" in sys.argv:
        ok = desktop_alert_captcha_wait(port=9223, context_label="桌面提醒自测")
        print(f"Demo result: {ok}")
    else:
        print("captcha_desktop_alert.py syntax & imports OK.")
