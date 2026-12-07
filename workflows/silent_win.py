"""Windows silent subprocess helper: prevents flashing black CMD console windows
for ffmpeg / ffprobe / python / node (Playwright) / yt-dlp child processes
launched from pythonw.exe / background daemons, while leaving Chrome/Edge GUI untouched.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

_PATCHED = False


def console_python() -> str:
    """Return python.exe sibling when running under pythonw.exe.
    Combined with CREATE_NO_WINDOW + SW_HIDE, python.exe spawns ZERO CMD windows
    while preserving valid stdin/stdout/stderr pipes (avoiding pythonw WinError 6 & dropped logs)."""
    exe = Path(sys.executable)
    if os.name == "nt" and exe.name.lower() == "pythonw.exe":
        cand = exe.with_name("python.exe")
        if cand.exists():
            return str(cand)
    return str(exe)


def enable_silent_subprocesses():
    global _PATCHED
    if _PATCHED or os.name != "nt":
        return
    _PATCHED = True
    CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
    _orig_init = subprocess.Popen.__init__

    def _silent_init(self, args, *pargs, **kwargs):
        cmd_str = " ".join(str(x) for x in args).lower() if isinstance(args, (list, tuple)) else str(args).lower()
        is_browser_gui = ("chrome.exe" in cmd_str) or ("msedge.exe" in cmd_str)
        if not is_browser_gui:
            flags = int(kwargs.get("creationflags") or 0)
            # Windows forbids combining DETACHED_PROCESS and CREATE_NO_WINDOW; prefer CREATE_NO_WINDOW!
            flags = (flags & ~DETACHED_PROCESS) | CREATE_NO_WINDOW
            kwargs["creationflags"] = flags
            si = kwargs.get("startupinfo")
            if si is None:
                si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE
            kwargs["startupinfo"] = si
            if kwargs.get("stdin") is None and sys.stdin is None:
                kwargs["stdin"] = subprocess.DEVNULL
        if (kwargs.get("text") or kwargs.get("universal_newlines")) and not kwargs.get("encoding"):
            kwargs["encoding"] = "utf-8"
            kwargs.setdefault("errors", "replace")
        return _orig_init(self, args, *pargs, **kwargs)

    subprocess.Popen.__init__ = _silent_init
    try:
        import asyncio.windows_utils as _awu
        _orig_awu_init = _awu.Popen.__init__

        def _silent_awu_init(self, args, *pargs, **kwargs):
            cmd_str = " ".join(str(x) for x in args).lower() if isinstance(args, (list, tuple)) else str(args).lower()
            is_browser_gui = ("chrome.exe" in cmd_str) or ("msedge.exe" in cmd_str)
            if not is_browser_gui:
                flags = int(kwargs.get("creationflags") or 0)
                flags = (flags & ~DETACHED_PROCESS) | CREATE_NO_WINDOW
                kwargs["creationflags"] = flags
                si = kwargs.get("startupinfo")
                if si is None:
                    si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0
                kwargs["startupinfo"] = si
            return _orig_awu_init(self, args, *pargs, **kwargs)

        _awu.Popen.__init__ = _silent_awu_init
    except Exception:
        pass


enable_silent_subprocesses()
