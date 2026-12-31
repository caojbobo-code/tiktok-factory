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
from datetime import datetime, timedelta, timezone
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
import local_vlm_4080_server as vlm4080_mod
import wf7_ai_hook_generator as wf7_mod
import wf31_zalo_web_koc_cs as wf31_mod

STATE_FILE = ROOT / "config/wf0_watchdog_state.json"
CRON_LEDGER_FILE = ROOT / "config/wf0_cron_ledger.json"
ALERTS_FILE = ROOT / "config/wf0_alerts.json"
OUTREACH_PAUSE_FLAG = ROOT / "config/wf3_outreach_paused.flag"
GAME_MODE_PAUSE_FLAG = ROOT / "config/wf0_game_mode_paused.flag"
VIDEO_ONLY_ACTIVE_FLAG = ROOT / "config/wf0_video_only_active.flag"
VIDEO_ONLY_CRON_JOBS = {
    "wf17b_daily_video_rd",
    "wf17c_codex_lane_daily",
    "wf24b_multiregion_shots",
    "wf24c_deep_discover",
    "wf24d_500_raw_factory",
    "wf27b_multicat_virals",
    "wf27c_nightly_4080_vlm",
    "wf27c_nightly_4080_report",
    "wf_rsi_triage_3h",
}
OUTREACH_CRON_JOBS = {
    "wf3g_vip_repeat_binder",
    "wf3e_fastmoss_creators",
    "wf31d_tiktok_im_bridge",
}
# NOTE (2026-12-29): `wf3b_jackcao` (D-shop cross-border 15% zero-sample) MUST NEVER be blocked by legacy
# B-shop sample-pause flag `wf3_outreach_paused.flag`; it now runs its formal Daily Quota Contract (200/day)!
# NOTE (RSI 2026-12-25): wf3_outreach_paused.flag only pauses legacy sample-offering WF3 / old outreach jobs.
# Boss-approved B-shop ZERO-SAMPLE 15%+7% Turbo 4-Track jobs (`wf3h_b_*`) MUST NEVER be blocked by wf3_outreach_paused.flag!
B_NOSAMPLE_4TRACK_JOBS = {
    "wf3h_b_nosample_15_7",
    "wf3h_b_boost_n8_am",
    "wf3h_b_boost_06_pm",
    "wf3h_b_boost_eve",
    "wf3h_b_monday_lv58_sniper",
    "wf3h_b_zombie_cleaner",
}
# B店 Free-Sample Auto-Approver gate (stays paused while B店 has negative balance; only active if flag exists)
B_SAMPLES_ENABLED_FLAG = ROOT / "config/b_shop_samples_enabled.flag"
LEGACY_VIDEO_PAUSED_FLAG = ROOT / "config/legacy_video_pipeline_paused.flag"
LEGACY_VIDEO_CRON_JOBS = {
    "wf17b_daily_video_rd",
    "wf_c_shop_video_vault",
    "wf17c_codex_lane_daily",
    "wf24b_multiregion_shots",
    "wf24c_deep_discover",
    "wf24d_500_raw_factory",
    "wf27c_nightly_4080_vlm",
}
LOG_FILE = ROOT / "config/logs/wf0_watchdog.log"


def _is_outreach_paused() -> bool:
    return OUTREACH_PAUSE_FLAG.exists()


def _is_game_mode_paused() -> bool:
    return GAME_MODE_PAUSE_FLAG.exists()


def _is_video_only_active() -> bool:
    return VIDEO_ONLY_ACTIVE_FLAG.exists()
VN_TZ = timezone(timedelta(hours=7))
CORE4_SKUS = "eyebrow_razor_fulltest,laptop_stand_mini_vn,oval_face_sponge_vn,dishcloth_zero_vn,bathroom_magic_eraser_vn,nano_hair_remover_vn,volume_magic_comb_vn,pu_lotion_applicator_vn"
CORE4_PIDS = "1739046694427854222,1739046736000812430,1739227277968115086,1739046218178463118"

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
_MUTEX_HANDLE = None


def _log(msg: str):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 2 * 1024 * 1024:
            tail = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-400:]
            LOG_FILE.write_text("\n".join(tail) + "\n", encoding="utf-8")
        with open(LOG_FILE, "a", encoding="utf-8", errors="replace") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _acquire_singleton_mutex() -> bool:
    """Use a Win32 Named Mutex so duplicate WF0 launches exit cleanly without killing the live watchdog."""
    global _MUTEX_HANDLE
    if os.name != "nt":
        return True
    try:
        k32 = ctypes.windll.kernel32
        k32.SetLastError(0)
        h = k32.CreateMutexW(None, False, "Local\\TKFactory_WF0_Watchdog_Singleton")
        err = k32.GetLastError()
        if not h:
            return True
        if err == 183:  # ERROR_ALREADY_EXISTS
            k32.CloseHandle(h)
            return False
        _MUTEX_HANDLE = h
        return True
    except Exception:
        return True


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
    if os.name == "nt":
        # CRITICAL: Never call os.kill(pid, 0) on Windows — it calls TerminateProcess(pid, 0) and KILLS the process!
        try:
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return k32.GetLastError() == 5
            code = ctypes.c_ulong(0)
            ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
            k32.CloseHandle(h)
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def http_ok(url: str, timeout: float = 3.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def http_ok_retry(urls: list[str], attempts: int = 2, timeout: float = 3.0, gap_s: float = 1.0) -> bool:
    for i in range(max(1, attempts)):
        for u in urls:
            if http_ok(u, timeout=timeout):
                return True
        if i + 1 < attempts:
            time.sleep(gap_s)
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
    log_path = log_dir / log_name
    try:
        if log_path.exists() and log_path.stat().st_size > 5 * 1024 * 1024:
            tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-500:]
            log_path.write_text("\n".join(tail) + "\n", encoding="utf-8")
    except Exception:
        pass
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    lf = open(log_path, "a", encoding="utf-8", errors="replace")
    try:
        kwargs: dict = {
            "cwd": str(ROOT),
            "stdin": subprocess.DEVNULL,
            "stdout": lf,
            "stderr": subprocess.STDOUT,
            "env": env,
            "close_fds": True,
        }
        if os.name == "nt":
            base_flags = (
                subprocess.CREATE_NEW_PROCESS_GROUP
                | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
            breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
            try:
                subprocess.Popen(cmd, creationflags=(base_flags | breakaway), **kwargs)
            except OSError:
                subprocess.Popen(cmd, creationflags=base_flags, **kwargs)
        else:
            subprocess.Popen(cmd, start_new_session=True, **kwargs)
    finally:
        lf.close()


def _kill_hung_port_listener(port: int, script_hint: str) -> list[int]:
    """Terminate ONLY unresponsive python listeners still holding `port` matching `script_hint`."""
    if os.name != "nt":
        return []
    ps = (
        f"$pids = Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue "
        "| Select-Object -ExpandProperty OwningProcess -Unique; "
        "$out = @(); "
        "foreach ($p in $pids) { "
        "  $proc = Get-CimInstance Win32_Process -Filter \"ProcessId=$p\" -ErrorAction SilentlyContinue; "
        f"  if ($proc -and $proc.Name -match '^python' -and $proc.CommandLine -match '{script_hint}') {{ $out += [int]$p }} "
        "}; "
        "$out | ConvertTo-Json -Compress"
    )
    killed: list[int] = []
    try:
        kw = {"capture_output": True, "text": True, "timeout": 8, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], **kw)
        raw = (res.stdout or "").strip()
        if not raw:
            return []
        pids = json.loads(raw)
        if isinstance(pids, int):
            pids = [pids]
        for pid in pids:
            pid_i = int(pid)
            if pid_i > 0 and pid_i != os.getpid():
                subprocess.run(["taskkill", "/PID", str(pid_i), "/F"], **kw)
                killed.append(pid_i)
    except Exception:
        pass
    return killed


def _has_running_python_cmd(pattern: str) -> bool:
    if os.name != "nt":
        return False
    ps = (
        "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
        f"Where-Object {{ $_.CommandLine -match '{pattern}' }} | Select-Object -First 1 -ExpandProperty ProcessId"
    )
    try:
        kw = {"capture_output": True, "text": True, "timeout": 8, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], **kw)
        return bool((res.stdout or "").strip())
    except Exception:
        return False


def save_state(st: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


def _load_cron_ledger() -> dict:
    if CRON_LEDGER_FILE.exists():
        try:
            d = json.loads(CRON_LEDGER_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def _save_cron_ledger(d: dict) -> None:
    CRON_LEDGER_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CRON_LEDGER_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CRON_LEDGER_FILE)


def _run_zero_token_crons(py: str, allowed_jobs: set[str] | None = None) -> list[str]:
    """Execute all deterministic scheduled workflows locally at ZERO LLM token cost (Vietnam Time UTC+7).
    Each job runs at most once per scheduled window and spawns detached so WF0's 15s web guard never stalls.
    """
    now_vn = datetime.now(VN_TZ)
    day_vn = now_vn.strftime("%Y-%m-%d")
    cur_min = now_vn.hour * 60 + now_vn.minute
    ledger = _load_cron_ledger()
    triggered: list[str] = []

    # (job_id, [(hour_vn, min_vn), ...], window_mins, cmd_args, script_pattern_to_avoid_dup)
    # Boss Stability Directive (2026-12-24): Staggered, calm, low-frequency B-shop browser schedule (zero rapid tab open/close!)
    jobs: list[tuple[str, list[tuple[int, int]], int, list[str], str]] = [
        ("wf28_cs_guard", [(9, 25), (12, 25), (15, 25), (18, 25), (21, 25)], 12, [py, "-u", str(ROOT / "workflows/wf28_compliant_cs_and_review_guard.py"), "--apply"], r"wf28_compliant_cs_and_review_guard\.py"),
        ("wf12_roi_read", [(10, 5), (15, 5), (20, 5)], 12, [py, "-u", str(ROOT / "workflows/wf12_gmvmax_tuner.py"), "--read"], r"wf12_gmvmax_tuner\.py"),
        ("wf19d_boost_guard", [(h, 50) for h in range(9, 23, 2)], 12, [py, "-u", str(ROOT / "workflows/wf19d_creator_boost_guard.py"), "--apply", "--cdp-port", "9222"], r"wf19d_creator_boost_guard\.py"),
        ("wf13_daily_pnl", [(8, 30)], 15, [py, "-u", str(ROOT / "workflows/wf13_daily_pnl.py")], r"wf13_daily_pnl\.py"),
        ("wf6c_sample_review", [(9, 0), (12, 0), (15, 25)], 12, [py, "-u", str(ROOT / "workflows/wf6c_auto_sample_approver.py"), "--apply", "--cdp-port", "9222"], r"wf6c_auto_sample_approver\.py"),
        ("wf6_aff_inbox", [(11, 0), (16, 0)], 12, [py, "-u", str(ROOT / "workflows/wf6_affiliate_inbox_and_followup.py"), "--cdp-port", "9223"], r"wf6_affiliate_inbox_and_followup\.py"),
        ("wf6d_video_harvest", [(11, 30), (19, 30)], 12, [py, "-u", str(ROOT / "workflows/wf6d_creator_video_tracker.py")], r"wf6d_creator_video_tracker\.py"),
        ("wf31_zalo_add_batch", [(9, 0), (11, 0), (13, 0), (15, 0), (17, 0), (19, 30)], 15, [py, "-u", str(ROOT / "workflows/wf31_zalo_web_koc_cs.py"), "--add-batch", "--max-add", "5", "--apply"], r"wf31_zalo_web_koc_cs\.py.*--add-batch"),
        ("wf31b_vip9_fulfill", [(10, 10), (16, 10)], 12, [py, "-u", str(ROOT / "workflows/wf31b_vip9_fulfillment.py"), "--from-commitments", "--apply", "--notify-zalo", "--cdp-port", "9222"], r"wf31b_vip9_fulfillment\.py"),
        ("wf31d_tiktok_im_bridge", [(h, m) for h in range(24) for m in (20, 50)], 12, [py, "-u", str(ROOT / "workflows/wf31d_tiktok_im_bridge.py"), "--apply", "--max-targets", "5", "--cdp-port", "9222"], r"wf31d_tiktok_im_bridge\.py"),
        ("wf3b_jackcao", [(10, 0), (13, 0), (16, 0), (19, 0)], 15, [py, "-u", str(ROOT / "workflows/wf3b_jackcao_outreach.py"), "--cdp-port", "9224"], r"wf3b_jackcao_outreach\.py"),
        # D店 (jackcao) Daily 5-SKU 100%-Matched Home Supplies S+ Blue-Ocean Scout (starts 2026-12-25, 09:20 VN daily)
        ("wf_d_shop_daily5_home", [(9, 20)], 15, [py, "-u", str(ROOT / "workflows/wf_d_shop_daily5_home_scout.py"), "--count", "5", "--cdp-port", "9224"], r"wf_d_shop_daily5_home_scout\.py"),
        # Official TikTok 202511 Bestselling 1D/7D/30D Black-Horse Radar x FastMoss Dual-Engine Scout (09:00 & 16:00 VN daily, 0 CAPTCHA official core!)
        ("wf22e_official_x_fastmoss", [(9, 0), (16, 0)], 15, [py, "-u", str(ROOT / "workflows/wf22e_official_bestselling_x_fastmoss.py"), "--enrich-fastmoss", "12", "--cdp-port", "9222"], r"wf22e_official_bestselling_x_fastmoss\.py"),
        # FastMoss Vietnam 5-Wave Daily Blue-Ocean Product Scouting (09:15 / 11:15 / 13:15 / 15:15 / 17:15 VN) + 18:45 Summary
        ("wf22b_fastmoss_w1", [(9, 15)], 15, [py, "-u", str(ROOT / "workflows/wf22b_fastmoss_blueocean_5wave.py"), "--wave", "1", "--cdp-port", "9222"], r"wf22b_fastmoss_blueocean_5wave\.py"),
        ("wf22b_fastmoss_w2", [(11, 15)], 15, [py, "-u", str(ROOT / "workflows/wf22b_fastmoss_blueocean_5wave.py"), "--wave", "2", "--cdp-port", "9222"], r"wf22b_fastmoss_blueocean_5wave\.py"),
        ("wf22b_fastmoss_w3", [(13, 15)], 15, [py, "-u", str(ROOT / "workflows/wf22b_fastmoss_blueocean_5wave.py"), "--wave", "3", "--cdp-port", "9222"], r"wf22b_fastmoss_blueocean_5wave\.py"),
        ("wf22b_fastmoss_w4", [(15, 15)], 15, [py, "-u", str(ROOT / "workflows/wf22b_fastmoss_blueocean_5wave.py"), "--wave", "4", "--cdp-port", "9222"], r"wf22b_fastmoss_blueocean_5wave\.py"),
        ("wf22b_fastmoss_w5", [(17, 15)], 15, [py, "-u", str(ROOT / "workflows/wf22b_fastmoss_blueocean_5wave.py"), "--wave", "5", "--cdp-port", "9222"], r"wf22b_fastmoss_blueocean_5wave\.py"),
        ("wf22b_fastmoss_summary", [(18, 45)], 15, [py, "-u", str(ROOT / "workflows/wf22b_fastmoss_blueocean_5wave.py"), "--summary"], r"wf22b_fastmoss_blueocean_5wave\.py"),
        # C店 (Góc Nhà Của Nàng) 2x Daily Ops Patrol & 6x Daily Dynamic-Quota A-Creator Wave (0 Ad Touch; live probes refreshed quota!)
        ("wf_c_ops_patrol_2x", [(9, 40), (19, 40)], 15, [py, "-u", str(ROOT / "workflows/wf_c_shop_ops_guard.py"), "--mode", "patrol"], r"wf_c_shop_ops_guard\.py"),
        ("wf_c_a_outreach_4x", [(9, 50), (11, 50), (13, 50), (15, 50), (17, 50), (19, 50)], 15, [py, "-u", str(ROOT / "workflows/wf_c_shop_ops_guard.py"), "--mode", "outreach-wave", "--max-creators", "35"], r"wf_c_shop_ops_guard\.py"),
        # B+C店 Official P0 Zero-CAPTCHA 4,000+4,000 Category-Bundled Outreach & IM Double-Touch (09:05 / 14:15 / 18:15 VN, L0 C-shop 0 Ads!)
        ("wf3j_p0_bc_4k_outreach", [(9, 5), (14, 15), (18, 15)], 15, [py, "-u", str(ROOT / "workflows/wf3j_p0_4k_category_outreach_and_im.py"), "--shop", "both", "--target-b", "4000", "--target-c", "4000", "--im-top-k", "60"], r"wf3j_p0_4k_category_outreach_and_im\.py"),
        # B店 Daily Quota Contract Auto-Catchup (13:20 / 16:20 / 19:20 VN): auto-launches WF3I high-sales 15%+5% if B-shop < target!
        ("wf3i_b_quota_catchup", [(13, 20), (16, 20), (19, 20)], 15, [py, "-u", str(ROOT / "workflows/wf3i_6sku_poach_and_scale.py"), "--phase", "scale", "--no-c-shop", "--target-total", "4000", "--cdp-port", "9223"], r"wf3i_6sku_poach_and_scale\.py"),
        # B店 4-Track Turbo Outreach System (Target 1,800/day Lv.0-4 + Monday 650 Lv.5-8 Golden Sniper, Chrome 9223, 3h CAPTCHA cooldown!)
        # Track 1: 12 hourly half-past waves x 2 batches x 50 = 1,200/day (2x weighted toward #N8/#06/#01B/#04!)
        ("wf3h_b_nosample_15_7", [(h, 30) for h in range(8, 20)], 15, [py, "-u", str(ROOT / "workflows/wf3h_b_nosample_daily_wave.py"), "--max-batches", "2", "--batch-size", "50", "--cdp-port", "9223"], r"wf3h_b_nosample_daily_wave\.py"),
        # Track 2: 3 staggered precision new-SKU boosters (+600/day -> 1,800/day total; never collides with :30 waves!)
        ("wf3h_b_boost_n8_am", [(9, 5)], 15, [py, "-u", str(ROOT / "workflows/wf3h_b_nosample_daily_wave.py"), "--target-sku", "nano_hair_remover_vn", "--max-batches", "4", "--batch-size", "50", "--cdp-port", "9223"], r"wf3h_b_nosample_daily_wave\.py"),
        ("wf3h_b_boost_06_pm", [(14, 5)], 15, [py, "-u", str(ROOT / "workflows/wf3h_b_nosample_daily_wave.py"), "--target-sku", "volume_magic_comb_vn", "--max-batches", "4", "--batch-size", "50", "--cdp-port", "9223"], r"wf3h_b_nosample_daily_wave\.py"),
        ("wf3h_b_boost_eve", [(19, 50)], 15, [py, "-u", str(ROOT / "workflows/wf3h_b_nosample_daily_wave.py"), "--target-sku", "auto_evening", "--max-batches", "4", "--batch-size", "50", "--cdp-port", "9223"], r"wf3h_b_nosample_daily_wave\.py"),
        # Track 3: Monday 09:15 VN (10:15 CST) Weekly 650 Lv.5-8 Golden Quota Sniper strictly on A-shop/competitor precision pools!
        ("wf3h_b_monday_lv58_sniper", [(9, 15)], 15, [py, "-u", str(ROOT / "workflows/wf3h_b_nosample_daily_wave.py"), "--monday-lv58-sniper", "--cdp-port", "9223"], r"wf3h_b_nosample_daily_wave\.py"),
        # B店 Zombie Plan Capacity Guard (07:50 & 18:10 VN): when active >= 880/1000, auto-close ONLY >14d 0-accept/0-post/0-sample/0-impact zombies!
        ("wf3h_b_zombie_cleaner", [(7, 50), (18, 10)], 15, [py, "-u", str(ROOT / "workflows/wf3h_b_zombie_plan_cleaner.py"), "--apply", "--trigger-threshold", "880", "--target-active", "760", "--min-age-days", "14", "--max-close", "80", "--cdp-port", "9223"], r"wf3h_b_zombie_plan_cleaner\.py"),
        ("wf22_scout", [(9, 45), (11, 45), (13, 45), (15, 45), (17, 45)], 12, [py, "-u", str(ROOT / "workflows/wf22_standalone_cod_scout.py"), "--wave", "auto"], r"wf22_standalone_cod_scout\.py"),
        ("wf9g_pc_matrix_audit", [(10, 0)], 12, [py, "-u", str(ROOT / "workflows/wf9g_pc_matrix_gmvmax_auditor.py"), "--cdp-port", "9222"], r"wf9g_pc_matrix_gmvmax_auditor\.py"),
        ("wf9i_rolling_flash_72h", [(14, 50)], 15, [py, "-u", str(ROOT / "workflows/wf9i_rolling_flash_deal.py"), "--publish", "--hours", "72", "--cdp-port", "9222"], r"wf9i_rolling_flash_deal\.py"),
        # B店 30+/SKU Multi-Framework Video Factory (12 waves/day staggered every 2h, strict clip_usage_ledger anti-dedup!)
        ("wf17b_daily_video_rd", [(h, 30) for h in range(0, 24, 2)], 18, [py, "-u", str(ROOT / "workflows/wf17b_balanced_5sku_factory.py"), "--max-skus", "4", "--slots-per-sku", "3", "--max-rounds", "2", "--voice-engine", "ugc", "--mode", "multi_framework"], r"wf17b_balanced_5sku_factory\.py"),
        # C店 (Góc Nhà Của Nàng) Priority E-Drive Reserve Video Vault (30+/SKU, 0 upload, 0 Ad Account touch!)
        ("wf_c_shop_video_vault", [(h, 30) for h in range(1, 24, 2)], 18, [py, "-u", str(ROOT / "workflows/wf_c_shop_video_vault_factory.py"), "--max-skus", "3", "--slots-per-sku", "2", "--target-per-sku", "30"], r"wf_c_shop_video_vault_factory\.py"),
        ("wf17c_codex_lane_daily", [(10, 30), (14, 30), (18, 30)], 15, [py, "-u", str(ROOT / "workflows/wf17c_codex_lane_factory.py"), "--max-per-sku", "2"], r"wf17c_codex_lane_factory\.py"),
        ("wf3d_creator_assets", [(15, 0)], 12, [py, "-u", str(ROOT / "workflows/wf3d_proven_creator_cross_invite.py"), "--export-only"], r"wf3d_proven_creator_cross_invite\.py"),
        ("wf3g_vip_repeat_binder", [(15, 5)], 12, [py, "-u", str(ROOT / "workflows/wf3g_vip_proven_repeat_binder.py"), "--send-existing-im", "--max-send", "10", "--apply", "--cdp-port", "9223"], r"wf3g_vip_proven_repeat_binder\.py"),
        ("wf3e_fastmoss_creators", [(15, 15)], 12, [py, "-u", str(ROOT / "workflows/wf3e_fastmoss_creator_asset_builder.py"), "--cdp-port", "9222", "--max-pages", "2"], r"wf3e_fastmoss_creator_asset_builder\.py"),
        ("wf3f_affiliate_zalo", [(9, 35), (12, 35), (15, 35), (18, 35)], 15, [py, "-u", str(ROOT / "workflows/wf3f_affiliate_zalo_harvester.py"), "--cdp-port", "9223", "--max-inspect", "8"], r"wf3f_affiliate_zalo_harvester\.py"),
        ("wf30_public_bio_zalo", [(8, 30), (14, 30)], 15, [py, "-u", str(ROOT / "workflows/wf30_koc_zalo_crm.py"), "--scan-bios", "--limit", "120", "--workers", "4"], r"wf30_koc_zalo_crm\.py.*--scan-bios"),
        ("wf22_daily_excel", [(18, 30)], 12, [py, "-u", str(ROOT / "workflows/wf22_standalone_cod_scout.py"), "--export-excel"], r"wf22_standalone_cod_scout\.py.*--export-excel"),
        ("wf27b_multicat_virals", [(19, 30)], 15, [py, "-u", str(ROOT / "workflows/wf27b_multicat_viral_harvester.py"), "--download-seeds"], r"wf27b_multicat_viral_harvester\.py"),
        ("wf27_video_asset_backfill", [(20, 0)], 15, [py, "-u", str(ROOT / "workflows/wf27_video_asset_iteration_engine.py"), "--pull-live", "--cdp-port", "9222"], r"wf27_video_asset_iteration_engine\.py"),
        # B店 Daily Weak-Video Auto-Culling & Winner-Slot Replacement (20:30 VN, right after WF27 live funnel backfill; B-shop only, 0 C-shop touch!)
        ("wf19f_b_weak_video_cull", [(20, 30)], 15, [py, "-u", str(ROOT / "workflows/wf19f_b_shop_weak_video_culler.py"), "--apply", "--cdp-port", "9222"], r"wf19f_b_shop_weak_video_culler\.py"),
        ("wf27d_7d_horse_race", [(20, 15)], 15, [py, "-u", str(ROOT / "workflows/wf27d_ab_lane_horse_race.py"), "--post-hub"], r"wf27d_ab_lane_horse_race\.py"),
        ("wf27c_nightly_4080_vlm", [(2, 30)], 20, [py, "-u", str(ROOT / "workflows/wf27c_1000_crosscat_engine.py"), "--stage", "classify_vlm"], r"wf27c_1000_crosscat_engine\.py"),
        ("wf27c_nightly_4080_report", [(3, 15)], 20, [py, "-u", str(ROOT / "workflows/wf27c_1000_crosscat_engine.py"), "--stage", "report"], r"wf27c_1000_crosscat_engine\.py"),
        ("wf24b_multiregion_shots", [(3, 45)], 20, [py, "-u", str(ROOT / "workflows/wf24b_multiregion_shot_harvester.py"), "--skus", "bathroom_magic_eraser_vn,volume_magic_comb_vn,nano_hair_remover_vn,pu_lotion_applicator_vn", "--max-videos", "50", "--workers", "4"], r"wf24b_multiregion_shot_harvester\.py"),
        ("wf24c_deep_discover", [(1, 15), (12, 15)], 20, [py, "-u", str(ROOT / "workflows/wf24c_meta_adlib_harvester.py"), "--bing-pages", "3", "--meta-scrolls", "5"], r"wf24c_meta_adlib_harvester\.py"),
        ("wf24d_500_raw_factory", [(h, 20) for h in range(0, 24, 2)], 18, [py, "-u", str(ROOT / "workflows/wf24d_500_raw_video_factory.py"), "--target-raw", "500", "--per-sku-wave", "30", "--max-skus", "6", "--waves", "1", "--workers", "5"], r"wf24d_500_raw_video_factory\.py"),
        ("wf_rsi_triage_3h", [(h, 15) for h in range(0, 24, 3)], 15, [py, "-u", str(ROOT / "workflows/wf_rsi_triage_agent.py")], r"wf_rsi_triage_agent\.py"),
    ]

    dirty = False
    outreach_paused = _is_outreach_paused()
    for job_id, slots, win_m, cmd, dup_pat in jobs:
        if allowed_jobs is not None and job_id not in allowed_jobs:
            continue
        if outreach_paused and job_id in OUTREACH_CRON_JOBS:
            continue
        if job_id in ("wf6c_sample_review", "wf31b_vip9_fulfill") and not B_SAMPLES_ENABLED_FLAG.exists():
            continue
        if LEGACY_VIDEO_PAUSED_FLAG.exists() and job_id in LEGACY_VIDEO_CRON_JOBS:
            continue
        for sh, sm in slots:
            slot_min = sh * 60 + sm
            if 0 <= (cur_min - slot_min) < win_m:
                slot_key = f"{day_vn}_{sh:02d}{sm:02d}"
                if ledger.get(job_id) == slot_key:
                    continue
                if _has_running_python_cmd(dup_pat):
                    ledger[job_id] = slot_key
                    dirty = True
                    continue
                # Respect 7-day A/B horse-race lane status (auto-cut loser lane cleanly!)
                if job_id == "wf17c_codex_lane_daily":
                    if not (ROOT / "workflows/wf17c_codex_lane_factory.py").exists():
                        continue
                    try:
                        rc = json.loads((ROOT / "config/ab_lane_horse_race.json").read_text(encoding="utf-8"))
                        if ((rc.get("lanes") or {}).get("lane_b_codex") or {}).get("status") != "ACTIVE":
                            continue
                    except Exception:
                        pass
                # B-shop Daily Quota Catch-up guard: skip if today's confirmed count already >= daily contract target or in CAPTCHA cooldown!
                if job_id == "wf3i_b_quota_catchup":
                    try:
                        sys.path.insert(0, str(ROOT / "engine"))
                        import daily_quota_contract as dqc
                        b_lane = ((dqc.get_daily_contract_progress().get("lanes") or {}).get("b_shop_outreach") or {})
                        if int(b_lane.get("remaining") or 0) <= 0 or int(b_lane.get("captcha_cooldown_min") or 0) > 0:
                            ledger[job_id] = slot_key
                            dirty = True
                            continue
                    except Exception:
                        pass
                # 72h rolling Seller Flash Deal: only renew when >= 68 hours elapsed since last verified launch!
                if job_id == "wf9i_rolling_flash_72h":
                    f_latest = ROOT / "config/wf9i_rolling_flash_deal_latest.json"
                    if f_latest.exists():
                        age_h = (time.time() - f_latest.stat().st_mtime) / 3600.0
                        if age_h < 68.0:
                            ledger[job_id] = slot_key
                            dirty = True
                            continue
                spawn_detached(cmd, f"cron_{job_id}.log")
                ledger[job_id] = slot_key
                dirty = True
                triggered.append(f"0tok_cron:{job_id}@{sh:02d}:{sm:02d}VN")
                break
    if dirty:
        _save_cron_ledger(ledger)
    return triggered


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
    if not _acquire_singleton_mutex():
        _log("[WF0] Singleton mutex already held by live watchdog; exiting duplicate cleanly.")
        return
    if STATE_FILE.exists():
        try:
            old = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            old_pid = int(old.get("pid") or 0)
            if _pid_alive(old_pid):
                _log(f"[WF0] Already running as PID={old_pid}; exiting duplicate cleanly.")
                return
        except Exception:
            pass

    py = silent_win.console_python()
    last_heavy_lane = 0.0
    last_wf5 = 0.0
    last_wf6 = 0.0
    last_wf7 = 0.0
    last_wf31_check = 0.0
    last_disk_clean = 0.0
    last_9224_heal = 0.0
    last_vlm4080_heal = 0.0
    restarts = {"web8788": 0, "hub8799": 0, "wf31": 0, "wf4": 0, "wf3": 0, "wf7": 0, "wf10": 0, "cdp9224": 0, "vlm4080": 0}
    wf4_running = wf3_running = wf5_running = wf6_running = wf7_running = wf10_running = wf31_running = False
    vlm4080_up = False
    gpu_info: dict = {}
    pending_total = 0
    ai_hooks_total = 0
    _log(f"[WF0 7x24 Hardened Watchdog] Started PID={os.getpid()} (15s web guard / 60s full lane)")
    script_path = Path(__file__).resolve()
    try:
        script_mtime_start = script_path.stat().st_mtime
    except Exception:
        script_mtime_start = 0.0

    while True:
        try:
            # RSI Guard (2026-12-31): Auto-reload when wf0_7x24_keepawake_watchdog.py is updated on disk
            # so newly added cron jobs (e.g. wf3j_p0_bc_4k_outreach) NEVER stay stranded in a stale process!
            try:
                cur_mtime = script_path.stat().st_mtime
            except Exception:
                cur_mtime = script_mtime_start
            if script_mtime_start > 0 and cur_mtime > script_mtime_start + 1.0:
                _log(f"[WF0 AUTO-RELOAD] Detected updated script on disk (mtime {script_mtime_start:.0f} -> {cur_mtime:.0f}); reloading fresh process...")
                global _MUTEX_HANDLE
                if _MUTEX_HANDLE and os.name == "nt":
                    try:
                        ctypes.windll.kernel32.CloseHandle(_MUTEX_HANDLE)
                    except Exception:
                        pass
                    _MUTEX_HANDLE = None
                try:
                    save_state({"pid": 0, "reloading_at": time.strftime("%Y-%m-%d %H:%M:%S")})
                except Exception:
                    pass
                spawn_detached([sys.executable, str(script_path)], "wf0_reloaded.log")
                return

            awake_ok = keep_windows_awake()
            now = time.time()
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            actions: list[str] = []

            # ── GAME MODE PAUSE GATE (supports optional Video-Only Autopilot via wf0_video_only_active.flag!) ─
            if _is_game_mode_paused():
                video_only = _is_video_only_active()
                gpu_info = vlm4080_mod.gpu_telemetry()
                vlm4080_up = vlm4080_mod.is_healthy(1.2)
                web_up = http_ok("http://127.0.0.1:8788/api/health", timeout=1.5)
                hub_up = http_ok("http://127.0.0.1:8799/api/health", timeout=1.5)
                if video_only and (now - last_heavy_lane) >= 60:
                    last_heavy_lane = now
                    try:
                        # 1) Keep RTX 4080 Local VLM alive (<78C) for GPU video auditing!
                        if (not vlm4080_up) and (not vlm4080_mod.comfyui_busy()) and (now - last_vlm4080_heal) >= 120:
                            temp_c = int(gpu_info.get("temp_c") or 0)
                            if temp_c < 78:
                                last_vlm4080_heal = now
                                res_vlm = vlm4080_mod.ensure_started(wait_s=90.0)
                                if res_vlm.get("ok"):
                                    vlm4080_up = True
                                    restarts["vlm4080"] += 1
                                    actions.append(f"video_only:healed_vlm4080({res_vlm.get('startup_s', 0)}s)")
                        # 2) Run ONLY Video Production / Shot Harvesting 0-Token Crons (WF17B/WF17C/WF24B/WF27B/WF27C)
                        cron_hits = _run_zero_token_crons(py, allowed_jobs=VIDEO_ONLY_CRON_JOBS)
                        if cron_hits:
                            actions.extend(cron_hits)
                        # 3) Drain WF5 Creative Upload Queue on 9222 whenever approved videos > 0 (0 outreach / 0 Zalo!)
                        if hub_up:
                            st_v = http_json("http://127.0.0.1:8799/api/workflows/status")
                            wfs_v = st_v.get("workflows") or {}
                            wf5_running = bool((wfs_v.get("wf5") or {}).get("running"))
                            qmap_v = st_v.get("queue_by_sku") or {}
                            pending_total = sum(int(v or 0) for v in qmap_v.values())
                            if (not wf5_running) and pending_total > 0 and (now - last_wf5) >= 900:
                                res5 = http_json(
                                    "http://127.0.0.1:8799/api/workflows/run",
                                    {"wf_id": "wf5", "skus": CORE4_SKUS, "batch_size": 10, "max_per_sku": 20, "include_razor": True},
                                )
                                if res5.get("ok"):
                                    last_wf5 = now
                                    actions.append(f"video_only:started_wf5_9222(pending={pending_total})")
                                    wf5_running = True
                    except Exception as v_exc:
                        actions.append(f"video_only_err:{str(v_exc)[:80]}")
                d_cur = disk_janitor._drive_stats(ROOT)
                save_state({
                    "pid": os.getpid(),
                    "updated_at": ts,
                    "windows_awake_lock": awake_ok,
                    "game_mode_paused": True,
                    "video_only_active": video_only,
                    "outreach_paused": _is_outreach_paused(),
                    "web8788_up": web_up,
                    "hub8799_up": hub_up,
                    "wf31_zalo_cs_running": False,
                    "wf3_running_9223": False,
                    "wf4_running_gpu": False,
                    "wf5_running_9222": wf5_running if video_only else False,
                    "wf6_running_9223": False,
                    "wf7_running_4080": False,
                    "vlm4080_up": vlm4080_up,
                    "gpu_4080": gpu_info,
                    "wf10_running_patrol": False,
                    "cdp9222_seller_up": http_ok("http://127.0.0.1:9222/json/version", timeout=1.5),
                    "cdp9223_affiliate_up": http_ok("http://127.0.0.1:9223/json/version", timeout=1.5),
                    "cdp9224_jackcao_up": http_ok("http://127.0.0.1:9224/json/version", timeout=1.5),
                    "cdp9225_zalo_up": http_ok("http://127.0.0.1:9225/json/version", timeout=1.5),
                    "ai_hooks_total": ai_hooks_total,
                    "queue_pending_total": pending_total,
                    "disk_free_gb": d_cur["free_gb"],
                    "disk_level": d_cur["level"],
                    "restarts": restarts,
                    "last_actions": actions if actions else (["video_only_active_guarding"] if video_only else ["game_mode_paused_idle"]),
                })
                if actions:
                    _log(f"[VIDEO_ONLY] {actions} | vlm4080={vlm4080_up} | pending={pending_total}")
                last_wf31_check = 0.0
                if not video_only:
                    last_heavy_lane = 0.0
                time.sleep(10)
                continue

            # ── LANE A (FAST 15s GUARD): WebUI :8788 & Hub :8799 ──────────────
            web_up = http_ok_retry(["http://127.0.0.1:8788/api/health", "http://127.0.0.1:8788/"], attempts=2, timeout=3.0, gap_s=1.0)
            if not web_up:
                killed = _kill_hung_port_listener(8788, r"web[\\/]app\.py")
                if killed:
                    actions.append(f"killed_hung_web8788({killed})")
                    time.sleep(0.6)
                spawn_detached([py, "-u", str(ROOT / "web/app.py"), "--host", "0.0.0.0", "--port", "8788"], "web8788.log")
                restarts["web8788"] += 1
                actions.append("restarted_web8788")
                for _ in range(12):
                    time.sleep(0.5)
                    if http_ok("http://127.0.0.1:8788/api/health", timeout=2.0):
                        web_up = True
                        break

            hub_up = http_ok_retry(["http://127.0.0.1:8799/api/health", "http://127.0.0.1:8799/api/workflows/status"], attempts=2, timeout=3.0, gap_s=1.0)
            if not hub_up:
                killed = _kill_hung_port_listener(8799, r"tri_agent_hub[\\/]hub_web\.py")
                if killed:
                    actions.append(f"killed_hung_hub8799({killed})")
                    time.sleep(0.6)
                spawn_detached([py, "-u", str(ROOT / "tri_agent_hub/hub_web.py"), "--host", "127.0.0.1", "--port", "8799"], "hub8799.log")
                restarts["hub8799"] += 1
                actions.append("restarted_hub8799")
                for _ in range(14):
                    time.sleep(0.5)
                    if http_ok("http://127.0.0.1:8799/api/health", timeout=2.0):
                        hub_up = True
                        break

            # ── ZALO KOC REAL-TIME 5s AUTO-CS & PERMANENT 9225 RESIDENT GUARD ─
            if (now - last_wf31_check) >= 45:
                last_wf31_check = now
                if not http_ok("http://127.0.0.1:9225/json/version", timeout=2.0):
                    try:
                        wf31_mod.ensure_zalo_cdp(port=9225, bring_front=False)
                        actions.append("healed_cdp_9225_zalo")
                    except Exception as exc:
                        actions.append(f"cdp9225_heal_err:{exc}")
                if http_ok("http://127.0.0.1:9225/json/version", timeout=2.0):
                    # Guard Boss-approved C店 15s Zalo Instant-Reply Daemon (never spawn legacy B店 wf31 --loop to avoid 9225 conflict!)
                    wf31_running = _has_running_python_cmd(r"gncn_zalo_instant_reply_daemon\.py")
                    if not wf31_running:
                        spawn_detached(
                            [py, "-u", str(ROOT / "workflows/gncn_zalo_instant_reply_daemon.py")],
                            "gncn_zalo_instant_reply.log",
                        )
                        restarts["wf31"] += 1
                        actions.append("restarted_gncn_zalo_instant_15s")
                        wf31_running = True
                else:
                    wf31_running = False

            # ── HEAVY WORKFLOW LANES + PERMANENT 4-BROWSER GUARD + 0-TOKEN CRONS (every 60s) ─
            if hub_up and (now - last_heavy_lane) >= 60:
                last_heavy_lane = now
                try:
                    # 0) Keep Seller Center Chrome CDP 9222 PERMANENTLY RESIDENT in background (never close!)
                    if not http_ok("http://127.0.0.1:9222/json/version", timeout=2.0):
                        healed_pids = heal_orphan_profile_chrome()
                        if healed_pids:
                            actions.append(f"healed_orphan_chrome_9222(pids={healed_pids})")
                        if ensure_cdp_browser(port=9222, sync_from_port=9223):
                            actions.append("healed_cdp_9222_seller")

                    # 0b) Execute 0-Token local Python scheduled workflows (WF28/WF12/WF13/WF6C/WF6/WF6D/WF31-add/WF3B/WF22)
                    cron_hits = _run_zero_token_crons(py)
                    if cron_hits:
                        actions.extend(cron_hits)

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

                    # Fill only truly eligible unrendered AI original hooks
                    wf7_eligible = sum(wf7_mod.count_eligible_missing(s) for s in CORE4_SKUS.split(","))
                    if not wf7_running and wf7_eligible > 0 and (now - last_wf7) >= 300:
                        if vlm4080_mod.is_healthy(1.2):
                            vlm4080_mod.stop_server()
                            actions.append("yielded_vlm4080_for_wf7")
                        res = http_json(
                            "http://127.0.0.1:8799/api/workflows/run",
                            {"wf_id": "wf7", "skus": CORE4_SKUS, "next_missing": 1},
                        )
                        if res.get("ok"):
                            last_wf7 = now
                            restarts["wf7"] += 1
                            actions.append(f"started_wf7_hk0(eligible={wf7_eligible})")
                            wf7_running = True

                    # ── LANE A2 (RTX 4080 SUPER Local Vision Server :11435 — 7x24 VRAM-Safe Self-Healing) ─
                    gpu_info = vlm4080_mod.gpu_telemetry()
                    comfy_active = wf7_running or vlm4080_mod.comfyui_busy()
                    vlm4080_up = vlm4080_mod.is_healthy(1.5)
                    if comfy_active and vlm4080_up:
                        vlm4080_mod.stop_server()
                        vlm4080_up = False
                        actions.append("yielded_vlm4080_for_comfyui")
                    elif (not comfy_active) and (not vlm4080_up) and (now - last_vlm4080_heal) >= 120:
                        temp_c = int(gpu_info.get("temp_c") or 0)
                        if temp_c < 78:
                            last_vlm4080_heal = now
                            res_vlm = vlm4080_mod.ensure_started(wait_s=90.0)
                            if res_vlm.get("ok"):
                                vlm4080_up = True
                                restarts["vlm4080"] += 1
                                actions.append(f"healed_vlm4080(startup={res_vlm.get('startup_s', 0)}s)")
                            else:
                                actions.append(f"vlm4080_heal_err:{str(res_vlm.get('error', ''))[:80]}")
                        else:
                            actions.append(f"vlm4080_thermal_pause({temp_c}C)")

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
                    if (not LEGACY_VIDEO_PAUSED_FLAG.exists()) and (not cdp9222_busy) and pending_total > 0 and (now - last_wf5) >= 3600:
                        res = http_json(
                            "http://127.0.0.1:8799/api/workflows/run",
                            {"wf_id": "wf5", "skus": CORE4_SKUS, "batch_size": 10, "max_per_sku": 20, "include_razor": True},
                        )
                        if res.get("ok"):
                            last_wf5 = now
                            actions.append(f"started_wf5_9222(pending={pending_total})")
                            wf5_running = True

                    # ── LANE C (Dedicated Chrome 9223): Calm Staggered Affiliate Inbox (every 3h) ─
                    outreach_paused = _is_outreach_paused()
                    if ensure_cdp_browser(port=9223, sync_from_port=9222):
                        if not wf3_running and not wf6_running and (now - last_wf6) >= 10800:
                            res = http_json(
                                "http://127.0.0.1:8799/api/workflows/run",
                                {"wf_id": "wf6", "max_replies": 20, "max_nudges": 10, "cdp_port": 9223},
                            )
                            if res.get("ok"):
                                last_wf6 = now
                                actions.append("started_wf6_9223")
                                wf6_running = True
                        elif (not outreach_paused) and (not wf3_running) and (not wf6_running):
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
                                    "sleep_between_waves": 180,
                                },
                            )
                            if res.get("ok"):
                                restarts["wf3"] += 1
                                actions.append("started_wf3_7x24_9223")
                                wf3_running = True

                    # ── LANE D (Cross-Border jackcao Chrome 9224): Only auto-heal when outreach is NOT paused (avoid idle extra browser!) ─
                    if (not outreach_paused) and (not http_ok("http://127.0.0.1:9224/json/version", timeout=2)) and (now - last_9224_heal) >= 300:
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
                "game_mode_paused": False,
                "web8788_up": web_up,
                "hub8799_up": hub_up,
                "wf31_zalo_cs_running": wf31_running,
                "outreach_paused": _is_outreach_paused(),
                "wf3_running_9223": wf3_running,
                "wf4_running_gpu": wf4_running,
                "wf5_running_9222": wf5_running,
                "wf6_running_9223": wf6_running,
                "wf7_running_4080": wf7_running,
                "vlm4080_up": vlm4080_up,
                "gpu_4080": gpu_info,
                "wf10_running_patrol": wf10_running,
                "cdp9222_seller_up": http_ok("http://127.0.0.1:9222/json/version", timeout=2),
                "cdp9223_affiliate_up": http_ok("http://127.0.0.1:9223/json/version", timeout=2),
                "cdp9224_jackcao_up": http_ok("http://127.0.0.1:9224/json/version", timeout=2),
                "cdp9225_zalo_up": http_ok("http://127.0.0.1:9225/json/version", timeout=2),
                "ai_hooks_total": ai_hooks_total,
                "queue_pending_total": pending_total,
                "disk_free_gb": d_cur["free_gb"],
                "disk_level": d_cur["level"],
                "restarts": restarts,
                "last_actions": actions,
            })
            if actions:
                _log(f"{actions} | web8788={web_up} | hub8799={hub_up} | wf31={wf31_running} | pending={pending_total}")
        except Exception as exc:
            _log(f"[WF0 LOOP ERR] {exc}")
        time.sleep(15)


if __name__ == "__main__":
    main()
