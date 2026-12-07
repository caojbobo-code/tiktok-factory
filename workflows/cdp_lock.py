#!/usr/bin/env python3
"""
Cross-process file lock for shared Chrome CDP 9222 (`config/.cdp9222.lock`).
Ensures WF3 (Affiliate Outreach) and WF5 (Creative Assets Uploader) never fight
for the same Chrome debugger session or foreground tab focus at the same time.
Auto-recovers stale locks if the owning PID no longer exists.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "config/.cdp9222.lock"


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


@contextmanager
def acquire_cdp_lock(owner: str, wait_timeout_s: int = 600):
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    notified = False
    while True:
        try:
            fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"owner": owner, "pid": os.getpid(), "acquired_at": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
            break
        except FileExistsError:
            # Check if lock is stale
            stale = False
            holder = "unknown"
            try:
                info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
                holder = f"{info.get('owner')} (PID {info.get('pid')})"
                if not _pid_alive(int(info.get("pid") or 0)):
                    stale = True
            except Exception:
                # Corrupt/empty lock older than 10s
                if LOCK_PATH.exists() and (time.time() - LOCK_PATH.stat().st_mtime > 10):
                    stale = True
            if stale:
                try:
                    LOCK_PATH.unlink(missing_ok=True)
                except Exception:
                    pass
                continue
            if time.time() - t0 > wait_timeout_s:
                raise TimeoutError(f"等待 Chrome CDP 9222 锁超时 ({wait_timeout_s}s)，当前占用者：{holder}")
            if not notified:
                print(f"[{owner}] 专用 Chrome (CDP 9222) 正由 {holder} 使用，排队等待释放（互不冲突）...", flush=True)
                notified = True
            time.sleep(3)
    try:
        yield
    finally:
        try:
            if LOCK_PATH.exists():
                info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
                if int(info.get("pid") or 0) == os.getpid():
                    LOCK_PATH.unlink(missing_ok=True)
        except Exception:
            pass
