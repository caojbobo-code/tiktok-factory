#!/usr/bin/env python3
"""
WF0: 7x24 Keep-Awake & Self-Healing Autopilot Watchdog.
1. Calls Windows SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
   every 45s so the workstation NEVER sleeps, hibernates, or suspends background jobs.
2. Monitors and auto-heals core daemons every 60s:
   - TikTok Factory WebUI (http://127.0.0.1:8788)
   - Tri-Bot Master Console (http://127.0.0.1:8799)
   - WF4 24h Video Factory Loop (Core 4 Hero SKUs, --ai-hook-target 5)
3. Runs periodic hands-free maintenance without stealing CDP 9222 lock:
   - Every 90 minutes: triggers WF6 (Affiliate Inbox Triage & Sample Follow-up) via Hub API if idle
   - Every 45 minutes: if pending `ready_to_upload` queue > 0 and WF5/WF3/WF6 are idle, triggers WF5
4. Writes live heartbeat to `config/wf0_watchdog_state.json`.
"""
from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "config/wf0_watchdog_state.json"
CORE4_SKUS = "dishcloth_zero_vn,oval_face_sponge_vn,laptop_stand_mini_vn,eyebrow_razor_fulltest"

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def keep_windows_awake() -> bool:
    if os.name != "nt":
        return False
    try:
        res = ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
        )
        return bool(res)
    except Exception:
        return False


def http_ok(url: str, timeout: int = 5) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def http_json(url: str, payload: dict | None = None, timeout: int = 10) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def spawn_detached(cmd: list[str], log_name: str):
    log_dir = ROOT / "config/logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    lf = open(log_dir / log_name, "a", encoding="utf-8", errors="replace")
    kwargs: dict = {"cwd": str(ROOT), "stdout": lf, "stderr": subprocess.STDOUT}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    subprocess.Popen(cmd, **kwargs)


def save_state(st: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def _pid_alive(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def main():
    if STATE_FILE.exists():
        try:
            old = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            old_pid = int(old.get("pid") or 0)
            if _pid_alive(old_pid):
                print(f"[WF0] Already running as PID={old_pid}; exiting duplicate.", flush=True)
                return
        except Exception:
            pass
    py = sys.executable
    last_wf6 = 0.0
    last_wf5 = 0.0
    restarts = {"web8788": 0, "hub8799": 0, "wf4": 0}
    print(f"[WF0 7x24 Watchdog] Started PID={os.getpid()} | Core4={CORE4_SKUS}", flush=True)

    while True:
        awake_ok = keep_windows_awake()
        now = time.time()
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        actions: list[str] = []

        # 1) Check WebUI :8788
        web_up = http_ok("http://127.0.0.1:8788/")
        if not web_up:
            spawn_detached([py, "-u", str(ROOT / "web/app.py"), "--host", "0.0.0.0", "--port", "8788"], "web8788.log")
            restarts["web8788"] += 1
            actions.append("restarted_web8788")
            time.sleep(3)
            web_up = http_ok("http://127.0.0.1:8788/")

        # 2) Check Tri-Bot Hub :8799
        hub_up = http_ok("http://127.0.0.1:8799/api/workflows/status")
        if not hub_up:
            spawn_detached([py, "-u", str(ROOT / "tri_agent_hub/hub_web.py"), "--host", "127.0.0.1", "--port", "8799"], "hub8799.log")
            restarts["hub8799"] += 1
            actions.append("restarted_hub8799")
            time.sleep(3)
            hub_up = http_ok("http://127.0.0.1:8799/api/workflows/status")

        wf4_running = False
        pending_total = 0
        if hub_up:
            try:
                st = http_json("http://127.0.0.1:8799/api/workflows/status")
                wfs = st.get("workflows") or {}
                wf4_running = bool((wfs.get("wf4") or {}).get("running"))
                wf3_running = bool((wfs.get("wf3") or {}).get("running"))
                wf5_running = bool((wfs.get("wf5") or {}).get("running"))
                wf6_running = bool((wfs.get("wf6") or {}).get("running"))
                wf9_running = bool((wfs.get("wf9") or {}).get("running"))
                qmap = st.get("queue_by_sku") or {}
                pending_total = sum(int(v or 0) for v in qmap.values())

                # 3) Auto-heal WF4 24h Video Factory
                if not wf4_running:
                    http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {
                            "wf_id": "wf4",
                            "skus": CORE4_SKUS,
                            "target_per_sku": 80,
                            "batch_render": 10,
                            "ai_hook_target": 5,
                            "sleep": 60,
                        },
                    )
                    restarts["wf4"] += 1
                    actions.append("restarted_wf4")
                    wf4_running = True

                cdp_busy = wf3_running or wf5_running or wf6_running or wf9_running
                # 4) Periodic WF6 inbox triage + sample follow-up (every 90 min when CDP 9222 idle)
                if not cdp_busy and (now - last_wf6) >= 5400:
                    res = http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {"wf_id": "wf6", "max_replies": 20, "max_nudges": 10},
                    )
                    if res.get("ok"):
                        last_wf6 = now
                        actions.append("triggered_wf6")
                        cdp_busy = True

                # 5) Periodic WF5 pending queue drain (every 45 min if pending > 0 and CDP 9222 idle)
                if not cdp_busy and pending_total > 0 and (now - last_wf5) >= 2700:
                    res = http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {"wf_id": "wf5", "skus": CORE4_SKUS, "batch_size": 5, "max_per_sku": 10},
                    )
                    if res.get("ok"):
                        last_wf5 = now
                        actions.append(f"triggered_wf5(pending={pending_total})")
            except Exception as exc:
                actions.append(f"hub_check_err:{exc}")

        save_state({
            "pid": os.getpid(),
            "updated_at": ts,
            "windows_awake_lock": awake_ok,
            "web8788_up": web_up,
            "hub8799_up": hub_up,
            "wf4_running": wf4_running,
            "queue_pending_total": pending_total,
            "restarts": restarts,
            "last_actions": actions,
        })
        if actions:
            print(f"[WF0 {ts}] actions={actions} | awake={awake_ok} | pending={pending_total}", flush=True)
        time.sleep(50)


if __name__ == "__main__":
    main()
