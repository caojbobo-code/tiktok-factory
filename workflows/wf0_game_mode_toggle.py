#!/usr/bin/env python3
"""Desktop Game-Mode Switch for WF0 7x24 Watchdog & Background Page Workers.

Lets the Boss pause ALL background browser/page automation (and optionally free
RTX 4080 VRAM used by local VLM) in 1 click before gaming, while keeping all 4
resident Chrome sessions (9222/9223/9224/9225) safely parked and logged in!

Usage:
  pythonw.exe workflows/wf0_game_mode_toggle.py            # Launch Desktop GUI
  python -u   workflows/wf0_game_mode_toggle.py --status   # Print JSON status
  python -u   workflows/wf0_game_mode_toggle.py --pause    # Enter Game Mode
  python -u   workflows/wf0_game_mode_toggle.py --resume   # Exit Game Mode
  python -u   workflows/wf0_game_mode_toggle.py --toggle   # Toggle Game Mode
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import silent_win  # noqa: F401 - prevent flashing black CMD windows on Windows
import local_vlm_4080_server as vlm4080_mod

GAME_MODE_FLAG = ROOT / "config/wf0_game_mode_paused.flag"
OUTREACH_PAUSE_FLAG = ROOT / "config/wf3_outreach_paused.flag"
WF0_STATE_FILE = ROOT / "config/wf0_watchdog_state.json"
WF0_SCRIPT = ROOT / "workflows/wf0_7x24_keepawake_watchdog.py"
ICON_PATH = ROOT / "assets/game_mode_watchdog.ico"

# Background workflow scripts that drive browser pages / GPU / scraping.
# Explicitly EXCLUDES: chrome.exe, wf0_7x24_keepawake_watchdog.py, wf0_game_mode_toggle.py,
# hub_web.py (:8799), web/app.py (:8788).
STOPPABLE_WORKER_RE = re.compile(
    r"workflows[\\/](wf(?:3[a-z]?|4|5|6[a-z]?|7|8|9[a-z]?|10|12[a-z]?|13|14|15|17[a-z]?|18|19[a-z]?|20|21|22|23|24[a-z]?|25|26[a-z]?|27[a-z]?|28|29[a-z]?|30|31[a-z]?)[_\.].*?\.py)",
    re.IGNORECASE,
)
NEVER_STOP_SUBSTRS = (
    "wf0_7x24_keepawake_watchdog.py",
    "wf0_game_mode_toggle.py",
    "hub_web.py",
    "web\\app.py",
    "web/app.py",
)


def _http_ok(url: str, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _list_python_processes() -> list[tuple[int, str]]:
    """Return list of (pid, cmdline) for running python/pythonw processes."""
    if os.name != "nt":
        return []
    ps_cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match '^pythonw?\\.exe$' -and $_.CommandLine } | "
        "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return []
    rows: list[tuple[int, str]] = []
    for ln in out.splitlines():
        if "\t" not in ln:
            continue
        pid_s, cmd = ln.split("\t", 1)
        try:
            rows.append((int(pid_s.strip()), cmd.strip()))
        except ValueError:
            continue
    return rows


def _terminate_pid(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False
    try:
        res = subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return res.returncode == 0
    except Exception:
        return False


def _find_wf0_pids(procs: list[tuple[int, str]] | None = None) -> list[int]:
    procs = procs if procs is not None else _list_python_processes()
    return [pid for pid, cmd in procs if "wf0_7x24_keepawake_watchdog.py" in cmd.lower()]


def _find_active_page_workers(procs: list[tuple[int, str]] | None = None) -> list[tuple[int, str]]:
    procs = procs if procs is not None else _list_python_processes()
    hits: list[tuple[int, str]] = []
    my_pid = os.getpid()
    for pid, cmd in procs:
        if pid == my_pid:
            continue
        low = cmd.lower()
        if any(s in low for s in NEVER_STOP_SUBSTRS):
            continue
        m = STOPPABLE_WORKER_RE.search(cmd)
        if m:
            hits.append((pid, m.group(1)))
    return hits


def get_status() -> dict:
    procs = _list_python_processes()
    wf0_pids = _find_wf0_pids(procs)
    workers = _find_active_page_workers(procs)
    cdp_ports = {p: _http_ok(f"http://127.0.0.1:{p}/json/version", 0.8) for p in (9222, 9223, 9224, 9225)}
    gpu = vlm4080_mod.gpu_telemetry()
    vlm_up = vlm4080_mod.is_healthy(0.8)
    wf0_updated = ""
    if WF0_STATE_FILE.exists():
        try:
            wf0_updated = json.loads(WF0_STATE_FILE.read_text(encoding="utf-8")).get("updated_at", "")
        except Exception:
            pass
    return {
        "game_mode_paused": GAME_MODE_FLAG.exists(),
        "outreach_paused": OUTREACH_PAUSE_FLAG.exists(),
        "wf0_running": bool(wf0_pids),
        "wf0_pids": wf0_pids,
        "wf0_updated_at": wf0_updated,
        "active_workers": [{"pid": pid, "script": name} for pid, name in workers],
        "active_worker_count": len(workers),
        "cdp_browsers": cdp_ports,
        "cdp_online_count": sum(1 for v in cdp_ports.values() if v),
        "vlm4080_up": vlm_up,
        "gpu_4080": gpu,
    }


def enter_game_mode(free_vram: bool = True) -> dict:
    """Pause WF0 scheduling + stop all active page-touching workers (NEVER close Chrome)."""
    GAME_MODE_FLAG.parent.mkdir(parents=True, exist_ok=True)
    GAME_MODE_FLAG.write_text(
        json.dumps(
            {
                "paused_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "reason": "Boss Game Mode (Desktop Toggle)",
                "free_vram": bool(free_vram),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    stopped: list[str] = []
    for pid, name in _find_active_page_workers():
        if _terminate_pid(pid):
            stopped.append(f"{name}(PID {pid})")

    vlm_stopped = False
    if free_vram and vlm4080_mod.is_healthy(1.0):
        try:
            vlm4080_mod.stop_server()
            vlm_stopped = True
        except Exception:
            pass

    return {
        "ok": True,
        "action": "paused_game_mode",
        "stopped_workers": stopped,
        "vlm_stopped": vlm_stopped,
        "status": get_status(),
    }


def resume_watchdog() -> dict:
    """Exit Game Mode and ensure WF0 watchdog is running cleanly."""
    GAME_MODE_FLAG.unlink(missing_ok=True)
    wf0_pids = _find_wf0_pids()
    spawned = False
    if not wf0_pids and WF0_SCRIPT.exists():
        pyw = Path(sys.executable)
        if pyw.name.lower() == "python.exe":
            cand = pyw.with_name("pythonw.exe")
            if cand.exists():
                pyw = cand
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(
            [str(pyw), str(WF0_SCRIPT)],
            cwd=str(ROOT),
            creationflags=flags,
            close_fds=True,
        )
        spawned = True
        time.sleep(1.5)
    return {
        "ok": True,
        "action": "resumed_watchdog",
        "wf0_spawned": spawned,
        "status": get_status(),
    }


def _launch_gui():
    import tkinter as tk

    # Enable crisp HiDPI text on Windows
    if os.name == "nt":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    root = tk.Tk()
    root.title("监控狗开关 · 玩游戏一键暂停")
    root.configure(bg="#0F172A")
    root.resizable(False, False)

    if ICON_PATH.exists():
        try:
            root.iconbitmap(str(ICON_PATH))
        except Exception:
            pass

    win_w, win_h = 500, 420
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{win_w}x{win_h}+{(sw - win_w) // 2}+{(sh - win_h) // 2}")

    # Colors
    BG = "#0F172A"
    CARD = "#1E293B"
    TEXT = "#F8FAFC"
    MUTED = "#94A3B8"
    GREEN = "#10B981"
    GREEN_HOVER = "#059669"
    AMBER = "#F59E0B"
    AMBER_HOVER = "#D97706"
    BORDER = "#334155"

    # Header status banner
    banner = tk.Frame(root, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    banner.pack(fill="x", padx=20, pady=(18, 12))

    lbl_status_title = tk.Label(
        banner,
        text="正在读取监控狗状态...",
        font=("Microsoft YaHei UI", 14, "bold"),
        bg=CARD,
        fg=TEXT,
        pady=12,
    )
    lbl_status_title.pack(fill="x")

    lbl_status_sub = tk.Label(
        banner,
        text="请稍候...",
        font=("Microsoft YaHei UI", 9),
        bg=CARD,
        fg=MUTED,
        pady=4,
    )
    lbl_status_sub.pack(fill="x", pady=(0, 8))

    # Telemetry card
    info = tk.Frame(root, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    info.pack(fill="x", padx=20, pady=(0, 12))

    lbl_info = tk.Label(
        info,
        text="读取中...",
        font=("Microsoft YaHei UI", 10),
        bg=CARD,
        fg=TEXT,
        justify="left",
        anchor="w",
        padx=14,
        pady=12,
    )
    lbl_info.pack(fill="x")

    # Checkbox: free RTX 4080 VRAM
    var_vram = tk.BooleanVar(value=True)
    chk_vram = tk.Checkbutton(
        root,
        text="进入游戏模式时同时释放 RTX 4080 显存（暂停本地审片模型，防游戏掉帧）",
        variable=var_vram,
        font=("Microsoft YaHei UI", 9),
        bg=BG,
        fg="#CBD5E1",
        activebackground=BG,
        activeforeground=TEXT,
        selectcolor=CARD,
        bd=0,
        highlightthickness=0,
    )
    chk_vram.pack(anchor="w", padx=22, pady=(0, 12))

    # Buttons row
    btn_row = tk.Frame(root, bg=BG)
    btn_row.pack(fill="x", padx=20, pady=(0, 10))

    busy = {"flag": False}

    def render_status(st: dict, toast: str | None = None):
        paused = st["game_mode_paused"]
        if paused:
            banner.configure(highlightbackground=AMBER)
            lbl_status_title.configure(text="游戏模式已开启 · 页面零干扰", fg=AMBER)
            lbl_status_sub.configure(
                text=toast or "已暂停所有后台自动操作网页；4 个驻守浏览器保持登录不关闭"
            )
        else:
            banner.configure(highlightbackground=GREEN)
            lbl_status_title.configure(text="监控狗运行中 · 7x24 自动守护", fg=GREEN)
            lbl_status_sub.configure(
                text=toast or "后台定时巡检与客服守护正常运行中"
            )

        wf0_txt = f"在线 (PID {st['wf0_pids'][0]})" if st["wf0_running"] else "未运行"
        w_cnt = st["active_worker_count"]
        w_names = ", ".join(w["script"].split(".")[0] for w in st["active_workers"][:3])
        if w_cnt > 3:
            w_names += f" 等{w_cnt}个"
        w_txt = "0 个（完全静默）" if w_cnt == 0 else f"{w_cnt} 个 ({w_names})"
        gpu = st.get("gpu_4080") or {}
        if gpu.get("ok"):
            vram_gb = (gpu.get("vram_used_mb") or 0) / 1024.0
            tot_gb = (gpu.get("vram_total_mb") or 16376) / 1024.0
            gpu_txt = f"{vram_gb:.1f} / {tot_gb:.1f} GB  |  {gpu.get('temp_c', '?')}°C  |  审片模型: {'运行' if st['vlm4080_up'] else '已释放'}"
        else:
            gpu_txt = f"审片模型: {'运行' if st['vlm4080_up'] else '已释放'}"
        out_txt = "已暂停（保持不变）" if st["outreach_paused"] else "开启"
        lines = [
            f"• 监控狗 WF0：{wf0_txt}",
            f"• 活跃页面脚本：{w_txt}",
            f"• 驻守浏览器：{st['cdp_online_count']} / 4 在线（绝不关闭）",
            f"• RTX 4080 显存：{gpu_txt}",
            f"• 达人建联开关：{out_txt}",
        ]
        lbl_info.configure(text="\n".join(lines))

    def set_buttons_enabled(enabled: bool):
        state = "normal" if enabled else "disabled"
        btn_pause.configure(state=state)
        btn_resume.configure(state=state)

    def run_async(fn, busy_msg: str):
        if busy["flag"]:
            return
        busy["flag"] = True
        set_buttons_enabled(False)
        lbl_status_sub.configure(text=busy_msg, fg="#38BDF8")

        def _work():
            try:
                res = fn()
                st = res.get("status") or get_status()
                if res.get("action") == "paused_game_mode":
                    n_s = len(res.get("stopped_workers") or [])
                    v_msg = "，已释放 4080 显存" if res.get("vlm_stopped") else ""
                    msg = f"已安全停掉 {n_s} 个页面脚本{v_msg}！4 个浏览器保持登录，祝老板五杀！"
                else:
                    msg = "监控狗已恢复！10 秒内自动拉起巡检与 Zalo 客服（建联暂停开关不变）"
            except Exception as exc:
                st = get_status()
                msg = f"操作提示：{exc}"

            def _done():
                busy["flag"] = False
                set_buttons_enabled(True)
                lbl_status_sub.configure(fg=MUTED)
                render_status(st, toast=msg)

            root.after(0, _done)

        threading.Thread(target=_work, daemon=True).start()

    btn_pause = tk.Button(
        btn_row,
        text="进入游戏模式\n（暂停页面操作）",
        font=("Microsoft YaHei UI", 11, "bold"),
        bg=AMBER,
        fg="#111827",
        activebackground=AMBER_HOVER,
        activeforeground="#111827",
        relief="flat",
        cursor="hand2",
        height=2,
        command=lambda: run_async(
            lambda: enter_game_mode(free_vram=var_vram.get()),
            "正在安全暂停后台页面脚本与释放显存...",
        ),
    )
    btn_pause.pack(side="left", expand=True, fill="x", padx=(0, 8))

    btn_resume = tk.Button(
        btn_row,
        text="恢复监控狗\n（继续自动巡检）",
        font=("Microsoft YaHei UI", 11, "bold"),
        bg=GREEN,
        fg="#FFFFFF",
        activebackground=GREEN_HOVER,
        activeforeground="#FFFFFF",
        relief="flat",
        cursor="hand2",
        height=2,
        command=lambda: run_async(
            resume_watchdog,
            "正在恢复监控狗自动巡检...",
        ),
    )
    btn_resume.pack(side="left", expand=True, fill="x", padx=(8, 0))

    lbl_foot = tk.Label(
        root,
        text="提示：玩游戏时可关闭此窗口，恢复时再双击桌面图标点「恢复监控狗」即可。",
        font=("Microsoft YaHei UI", 8),
        bg=BG,
        fg="#64748B",
    )
    lbl_foot.pack(pady=(4, 10))

    def poll_loop():
        if not busy["flag"]:
            def _bg():
                st = get_status()
                root.after(0, lambda: render_status(st))
            threading.Thread(target=_bg, daemon=True).start()
        root.after(4000, poll_loop)

    poll_loop()
    root.mainloop()


def main():
    ap = argparse.ArgumentParser(description="WF0 Game Mode Desktop Toggle")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--pause", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--toggle", action="store_true")
    ap.add_argument("--keep-vram", action="store_true", help="Do not stop local 4080 VLM when pausing")
    args = ap.parse_args()

    if args.status:
        print(json.dumps(get_status(), ensure_ascii=False, indent=2))
        return
    if args.pause:
        print(json.dumps(enter_game_mode(free_vram=not args.keep_vram), ensure_ascii=False, indent=2))
        return
    if args.resume:
        print(json.dumps(resume_watchdog(), ensure_ascii=False, indent=2))
        return
    if args.toggle:
        if GAME_MODE_FLAG.exists():
            print(json.dumps(resume_watchdog(), ensure_ascii=False, indent=2))
        else:
            print(json.dumps(enter_game_mode(free_vram=not args.keep_vram), ensure_ascii=False, indent=2))
        return
    _launch_gui()


if __name__ == "__main__":
    main()
