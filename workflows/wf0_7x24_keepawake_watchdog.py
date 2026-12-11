#!/usr/bin/env python3
"""
WF0: 7x24 Keep-Awake & 3-Lane Zero-Contention Self-Healing Autopilot Watchdog.
Runs permanently via Windows Task Scheduler (`TKFactory_7x24_Watchdog`) OUTSIDE any transient shell job object!

3 Independent Zero-Contention Lanes:
  - Lane A (Control & GPU 4080):
      * Keeps Windows 100% awake via SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
      * Auto-heals TikTok Factory WebUI (http://127.0.0.1:8788) & Tri-Bot Hub (http://127.0.0.1:8799)
      * Keeps WF4 24h Video Factory alive (Core 4 SKUs, HK$0 trusted-clip audit fast-pass)
      * Auto-triggers WF7 (HK$0 local V3 plate animation on RTX 4080 ComfyUI :8188) until all 4 SKUs reach 5/5 AI hooks!
  - Lane B (Chrome CDP 9222 — Seller Center Ops Dedicated):
      * Drains WF5 pending creative upload queue whenever pending > 0 (every 20 min) — NEVER blocked by Outreach!
  - Lane C (Chrome CDP 9223 — Dedicated 7x24 Affiliate Window):
      * Keeps dedicated Chrome 9223 open with mirrored TikTok session cookies
      * Runs 7x24 WF3 Single-SKU Outreach waves (`--loop-forever --cdp-port 9223`) continuously without pausing for WF5/WF8/WF9!
      * Alternates WF6 inbox triage & sample nudge cleanly on 9223 between waves!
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
sys.path.insert(0, str(ROOT / "workflows"))
import silent_win  # noqa: F401 - prevent flashing black CMD windows on Windows
from cdp_lock import ensure_cdp_browser
import disk_janitor
import wf7_ai_hook_generator as wf7_mod

STATE_FILE = ROOT / "config/wf0_watchdog_state.json"
CORE4_SKUS = "bathroom_magic_eraser_vn,oval_face_sponge_vn,dishcloth_zero_vn,laptop_stand_mini_vn,eyebrow_razor_fulltest"
CORE4_PIDS = "1739046218178463118,1738967422904927630,1738703397814371726,1738967337902704014,1738679748299097486"

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def keep_windows_awake() -> bool:
    if os.name != "nt":
        return False
    try:
        return bool(
            ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            )
        )
    except Exception:
        return False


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


def http_ok(url: str, timeout: int = 5) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def http_json(url: str, payload: dict | None = None, timeout: int = 12) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def spawn_detached(cmd: list[str], log_name: str):
    log_dir = ROOT / "config/logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    lf = open(log_dir / log_name, "a", encoding="utf-8", errors="replace")
    kwargs: dict = {"cwd": str(ROOT), "stdin": subprocess.DEVNULL, "stdout": lf, "stderr": subprocess.STDOUT}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    subprocess.Popen(cmd, **kwargs)


def save_state(st: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def heal_orphan_profile_chrome() -> list[int]:
    """Kill orphaned Playwright Chrome processes locking config/seller_browser_profile
    when no WF5/WF8/WF9 task is active and CDP 9222 is down. Never touches _affiliate (9223) or _jackcao (9224).
    """
    if os.name != "nt":
        return []
    ps_script = (
        "$all = Get-CimInstance Win32_Process; "
        "$alive = @{}; foreach ($x in $all) { $alive[[int]$x.ProcessId] = $true }; "
        "$orphans = $all | Where-Object { "
        "  $_.Name -eq 'chrome.exe' -and "
        "  $_.CommandLine -match 'seller_browser_profile(?![_])' -and "
        "  $_.CommandLine -notmatch '--type=' -and "
        "  ($_.CommandLine -match '--remote-debugging-pipe' -or -not $alive.ContainsKey([int]$_.ParentProcessId)) "
        "} | Select-Object -ExpandProperty ProcessId; "
        "$orphans | ConvertTo-Json -Compress"
    )
    killed: list[int] = []
    try:
        kwargs: dict = {"capture_output": True, "text": True, "timeout": 12}
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], **kwargs)
        raw = (res.stdout or "").strip()
        if not raw:
            return []
        pids = json.loads(raw)
        if isinstance(pids, int):
            pids = [pids]
        for pid in pids:
            pid_i = int(pid)
            subprocess.run(["taskkill", "/PID", str(pid_i), "/T", "/F"], **kwargs)
            killed.append(pid_i)
    except Exception:
        pass
    return killed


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

    py = silent_win.console_python()
    last_wf5 = 0.0
    last_wf6 = 0.0
    last_wf7 = 0.0
    last_disk_clean = 0.0
    last_9224_heal = 0.0
    restarts = {"web8788": 0, "hub8799": 0, "wf4": 0, "wf3": 0, "wf7": 0, "wf10": 0, "cdp9224": 0}
    print(f"[WF0 7x24 3-Lane Watchdog] Started PID={os.getpid()}", flush=True)

    while True:
        awake_ok = keep_windows_awake()
        now = time.time()
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        actions: list[str] = []

        # ── LANE A: WebUI :8788 & Hub :8799 ───────────────────────────────────
        web_up = http_ok("http://127.0.0.1:8788/")
        if not web_up:
            spawn_detached([py, "-u", str(ROOT / "web/app.py"), "--host", "127.0.0.1", "--port", "8788"], "web8788.log")
            restarts["web8788"] += 1
            actions.append("restarted_web8788")
            time.sleep(3)
            web_up = http_ok("http://127.0.0.1:8788/")

        hub_up = http_ok("http://127.0.0.1:8799/api/workflows/status")
        if not hub_up:
            spawn_detached([py, "-u", str(ROOT / "tri_agent_hub/hub_web.py"), "--host", "127.0.0.1", "--port", "8799"], "hub8799.log")
            restarts["hub8799"] += 1
            actions.append("restarted_hub8799")
            time.sleep(3)
            hub_up = http_ok("http://127.0.0.1:8799/api/workflows/status")

        wf4_running = wf3_running = wf5_running = wf6_running = wf7_running = wf10_running = False
        pending_total = 0
        ai_hooks_total = 0

        if hub_up:
            try:
                st = http_json("http://127.0.0.1:8799/api/workflows/status")
                wfs = st.get("workflows") or {}
                wf3_running = bool((wfs.get("wf3") or {}).get("running"))
                wf4_running = bool((wfs.get("wf4") or {}).get("running"))
                wf5_running = bool((wfs.get("wf5") or {}).get("running"))
                wf6_running = bool((wfs.get("wf6") or {}).get("running"))
                wf7_running = bool((wfs.get("wf7") or {}).get("running"))
                wf8_running = bool((wfs.get("wf8") or {}).get("running"))
                wf9_running = bool((wfs.get("wf9") or {}).get("running"))
                wf10_running = bool((wfs.get("wf10") or {}).get("running"))
                qmap = st.get("queue_by_sku") or {}
                pending_total = sum(int(v or 0) for v in qmap.values())
                ai_map = st.get("ai_hooks_by_sku") or {}
                ai_hooks_total = sum(int(v or 0) for v in ai_map.values())

                # ── LANE A (GPU 4080): WF4 blind 500-video bulk loop PAUSED per Boss directive (2026-12-08) ─
                # Switch from blind 500-video dilution to curated WF17 0-2s Hook Fission (top 10-15/week)!
                auto_restart_wf4 = (ROOT / "config" / "wf4_enable_bulk_loop.flag").exists()
                if auto_restart_wf4 and not wf4_running:
                    res = http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {
                            "wf_id": "wf4",
                            "skus": CORE4_SKUS,
                            "target_per_sku": 500,
                            "batch_render": 10,
                            "ai_hook_target": 0,
                            "sleep": 45,
                        },
                    )
                    if res.get("ok"):
                        restarts["wf4"] += 1
                        actions.append("restarted_wf4")
                        wf4_running = True

                # ── LANE A (Agent Patrol): Keep WF10 Auto-Dispatch Patrol alive 7x24 ─
                if not wf10_running:
                    res = http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {
                            "wf_id": "wf10",
                            "interval": 180,
                            "max_codex_per_day": 6,
                            "stale_hours": 8.0,
                        },
                    )
                    if res.get("ok"):
                        restarts["wf10"] += 1
                        actions.append("started_wf10_patrol")
                        wf10_running = True

                # Fill only truly eligible unrendered AI original hooks (never retry quarantined collage scenes!)
                wf7_eligible = sum(wf7_mod.count_eligible_missing(s) for s in CORE4_SKUS.split(","))
                if not wf7_running and wf7_eligible > 0 and (now - last_wf7) >= 300:
                    res = http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {"wf_id": "wf7", "skus": CORE4_SKUS, "next_missing": 1},
                    )
                    if res.get("ok"):
                        last_wf7 = now
                        restarts["wf7"] += 1
                        actions.append(f"started_wf7_hk0(eligible={wf7_eligible})")
                        wf7_running = True

                # ── DISK JANITOR: Daily scheduled cleanup + <50GB auto deep clean ─
                d_stat = disk_janitor._drive_stats(ROOT)
                need_urgent_clean = d_stat["free_gb"] < disk_janitor.WARN_FREE_GB and (now - last_disk_clean) >= 3600
                need_daily_clean = (now - last_disk_clean) >= 86400
                if need_urgent_clean or need_daily_clean:
                    c_res = disk_janitor.run_cleanup(
                        dry_run=False,
                        keep_samples=5,
                        upload_grace_hours=0 if need_urgent_clean else 24,
                        reject_days=0 if need_urgent_clean else 3,
                        include_delisted=True,
                        include_sliced_raw=True,
                        raw_days=1 if need_urgent_clean else 7,
                    )
                    last_disk_clean = now
                    if c_res.get("freed_mb", 0) > 1.0 or need_urgent_clean:
                        actions.append(f"disk_clean({c_res['freed_gb']}GB_freed,free={c_res['drive_after']['free_gb']}GB)")

                # ── LANE B (Chrome 9222): Drain WF5 Creative Upload Queue ─────
                cdp9222_busy = wf5_running or wf8_running or wf9_running
                if not cdp9222_busy and not http_ok("http://127.0.0.1:9222/json/version", timeout=2):
                    healed_pids = heal_orphan_profile_chrome()
                    if healed_pids:
                        actions.append(f"healed_orphan_chrome_9222(pids={healed_pids})")
                if not cdp9222_busy and pending_total > 0 and (now - last_wf5) >= 900:
                    res = http_json(
                        "http://127.0.0.1:8799/api/workflows/run",
                        {"wf_id": "wf5", "skus": CORE4_SKUS, "batch_size": 10, "max_per_sku": 20, "include_razor": True},
                    )
                    if res.get("ok"):
                        last_wf5 = now
                        actions.append(f"started_wf5_9222(pending={pending_total})")
                        wf5_running = True

                # ── LANE C (Dedicated Chrome 9223): 7x24 Affiliate Outreach + Inbox ─
                if ensure_cdp_browser(port=9223, sync_from_port=9222):
                    # Periodically run WF6 inbox triage every 90 min (when WF3 isn't holding 9223)
                    if not wf3_running and not wf6_running and (now - last_wf6) >= 5400:
                        res = http_json(
                            "http://127.0.0.1:8799/api/workflows/run",
                            {"wf_id": "wf6", "max_replies": 20, "max_nudges": 10, "cdp_port": 9223},
                        )
                        if res.get("ok"):
                            last_wf6 = now
                            actions.append("started_wf6_9223")
                            wf6_running = True
                    # Keep 7x24 WF3 running nonstop on dedicated Chrome 9223!
                    elif not wf3_running and not wf6_running:
                        res = http_json(
                            "http://127.0.0.1:8799/api/workflows/run",
                            {
                                "wf_id": "wf3",
                                "products": CORE4_PIDS,
                                "commission": 15,
                                "target": 20000,
                                "per_product": 100,
                                "batch_size": 50,
                                "wave_prefix": "Auto24h",
                                "cdp_port": 9223,
                                "loop_forever": True,
                                "sleep_between_waves": 900,
                            },
                        )
                        if res.get("ok"):
                            restarts["wf3"] += 1
                            actions.append("started_wf3_7x24_9223")
                            wf3_running = True

                # ── LANE D (Cross-Border jackcao Chrome 9224): Isolated Auto-Heal (NEVER syncs local cookies!) ─
                if not http_ok("http://127.0.0.1:9224/json/version", timeout=2) and (now - last_9224_heal) >= 300:
                    if ensure_cdp_browser(port=9224, sync_from_port=None):
                        restarts["cdp9224"] += 1
                        actions.append("healed_cdp_9224_jackcao")
                    last_9224_heal = now
            except Exception as exc:
                actions.append(f"hub_check_err:{exc}")

        d_cur = disk_janitor._drive_stats(ROOT)
        save_state({
            "pid": os.getpid(),
            "updated_at": ts,
            "windows_awake_lock": awake_ok,
            "web8788_up": web_up,
            "hub8799_up": hub_up,
            "wf3_running_9223": wf3_running,
            "wf4_running_gpu": wf4_running,
            "wf5_running_9222": wf5_running,
            "wf6_running_9223": wf6_running,
            "wf7_running_4080": wf7_running,
            "wf10_running_patrol": wf10_running,
            "cdp9224_jackcao_up": http_ok("http://127.0.0.1:9224/json/version", timeout=2),
            "ai_hooks_total": ai_hooks_total,
            "queue_pending_total": pending_total,
            "disk_free_gb": d_cur["free_gb"],
            "disk_level": d_cur["level"],
            "restarts": restarts,
            "last_actions": actions,
        })
        if actions:
            print(f"[WF0 {ts}] {actions} | awake={awake_ok} | ai_hooks={ai_hooks_total}/20 | pending={pending_total}", flush=True)
        time.sleep(50)


if __name__ == "__main__":
    main()
