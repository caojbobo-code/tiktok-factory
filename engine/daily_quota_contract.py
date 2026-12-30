#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Per-Shop Task & Quota Contract Engine (`engine/daily_quota_contract.py`).

Boss Directive (2026-12-29):
  - Formalize explicit daily operational KPIs per shop (B-shop 2,000 outreach/day + 6 V2 videos/day;
    C-shop dynamic live-quota outreach when Hubstudio is open + 3 E-drive reserve videos/day, L0 0 Ads;
    D-shop 200 outreach/day + 5 daily home SKUs/day; Zalo 20-25 friend adds/day + 30 phone harvests/day).
  - Replace hardcoded C-shop 498/500 assumptions with live dynamic quota state + Hubstudio online check.
  - Provide Graduated Calm CAPTCHA Backoff helper (`30m -> 60m -> 120m`, max 3 calm rechecks/day, ZERO bypass).
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
CONTRACT_PATH = CFG / "daily_shop_quota_contract.json"
V2_VAULT_ROOT = Path(r"E:\TK_Video_Factory_V2")
C_RESERVE_VAULT = Path(r"E:\TK_Video_Asset_Center\07_C_Shop_GocNha_Reserve_Vault")
VN_TZ = timezone(timedelta(hours=7))

_HUB_CACHE: dict[str, Any] = {"ts": 0.0, "online": False, "port": 0}


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def load_contract() -> dict[str, Any]:
    return _load_json(CONTRACT_PATH, {}) or {}


def compute_graduated_captcha_backoff(streak: int) -> dict[str, Any]:
    """Return graduated calm backoff parameters (`30m -> 60m -> 120m`, strictly ZERO CAPTCHA bypass)."""
    cfg = (load_contract().get("captcha_policy") or {})
    steps = list(cfg.get("backoff_minutes_steps") or [30, 60, 120])
    max_checks = int(cfg.get("max_calm_rechecks_per_day") or 3)
    s = max(1, int(streak))
    mins = int(steps[min(s - 1, len(steps) - 1)])
    return {
        "streak": s,
        "backoff_minutes": mins,
        "max_rechecks_per_day": max_checks,
        "needs_human_assist": s > max_checks,
        "bypass_allowed": False,
        "pivot_lanes": list(cfg.get("pivot_lanes_while_cooling") or ["official_p0_p1_api", "video_factory_v2_editing", "zalo_15s_private_cs"]),
    }


def detect_hubstudio_online(max_age_s: int = 30) -> tuple[bool, int]:
    """Fast cached check for whether Hubstudio `新建环境2` CDP browser is currently open."""
    now = time.time()
    if (now - float(_HUB_CACHE.get("ts") or 0.0)) < max_age_s:
        return bool(_HUB_CACHE["online"]), int(_HUB_CACHE["port"])

    online = False
    port = 0
    try:
        ps = (
            "Get-CimInstance Win32_Process -Filter \"Name like '%chrome%' or Name like '%hubstudio%'\" "
            "| Where-Object { $_.CommandLine -match 'remote-debugging-port=(\\d+)' -and $_.CommandLine -match 'hubstudio|HubStudio|c_shop|gocnha' } "
            "| Select-Object -First 1 -ExpandProperty CommandLine"
        )
        kw: dict[str, Any] = {"capture_output": True, "text": True, "timeout": 4}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], **kw)
        cmd = (r.stdout or "").strip()
        if cmd:
            import re
            m = re.search(r"remote-debugging-port=(\d+)", cmd)
            if m:
                port = int(m.group(1))
                online = True
    except Exception:
        pass
    _HUB_CACHE.update({"ts": now, "online": online, "port": port})
    return online, port


def _count_b_shop_outreach_today(today_vn: str) -> dict[str, Any]:
    """Count unique confirmed B-shop invitations sent today (Vietnam day) across WF3H + WF3I + Ledger."""
    wf3i_st = _load_json(CFG / "wf3i_6sku_poach_state.json", {}) or {}
    wf3h_st = _load_json(CFG / "wf3h_b_nosample_state.json", {}) or {}
    ledger = _load_json(CFG / "wf3_outreach_ledger.json", {}) or {}

    seen_inv_ids: set[str] = set()
    total = 0
    wf3i_cnt = 0
    wf3h_cnt = 0

    if wf3i_st.get("date_vn") == today_vn:
        for b in (wf3i_st.get("batches") or []):
            if str(b.get("phase") or "").startswith("phase1_poach_c"):
                continue
            iid = str(b.get("invitation_id") or "")
            cnt = int(b.get("sent_cnt") or 0)
            if cnt > 0 and (not iid or iid not in seen_inv_ids):
                if iid:
                    seen_inv_ids.add(iid)
                wf3i_cnt += cnt
                total += cnt

    for run in (wf3h_st.get("history") or []):
        ts = str(run.get("ts_vn") or "")
        if not ts.startswith(today_vn):
            continue
        for b in (run.get("batches") or []):
            if not b.get("sent"):
                continue
            iid = str(b.get("invitation_id") or "")
            cnt = int(b.get("sent_cnt") or 0)
            if cnt > 0 and (not iid or iid not in seen_inv_ids):
                if iid:
                    seen_inv_ids.add(iid)
                wf3h_cnt += cnt
                total += cnt

    # Also capture WF3J Official P0 Zero-CAPTCHA batches (deduped by invitation_id)
    wf3j_st = _load_json(CFG / "wf3j_p0_outreach_state.json", {}) or {}
    wf3j_cnt = 0
    if wf3j_st.get("date_vn") == today_vn:
        for b in (((wf3j_st.get("shops") or {}).get("b_shop") or {}).get("batches") or []):
            iid = str(b.get("invitation_id") or "")
            cnt = int(b.get("sent_cnt") or 0)
            if cnt > 0 and (not iid or iid not in seen_inv_ids):
                if iid:
                    seen_inv_ids.add(iid)
                wf3j_cnt += cnt
                total += cnt

    # Also capture any Extension v2 / manual turbo batches recorded directly into wf3_outreach_ledger.json
    for b in (ledger.get("batches") or [])[-300:]:
        ts = str(b.get("sent_at") or "")
        if not ts.startswith(today_vn):
            continue
        iid = str(b.get("invitation_id") or "")
        cnt = int(b.get("count") or 0)
        if cnt > 0 and iid and iid not in seen_inv_ids:
            seen_inv_ids.add(iid)
            total += cnt

    cd_until = float(wf3h_st.get("captcha_cooldown_until_ts") or 0.0)
    cd_rem_min = max(0, int((cd_until - time.time()) // 60) + 1) if cd_until > time.time() else 0
    return {
        "today_sent": total,
        "wf3i_today": wf3i_cnt,
        "wf3h_today": wf3h_cnt,
        "wf3j_today": wf3j_cnt,
        "unique_batches_today": len(seen_inv_ids),
        "captcha_cooldown_min": cd_rem_min,
        "captcha_streak": int(wf3h_st.get("captcha_streak") or 0) if wf3h_st.get("captcha_streak_day") == today_vn else 0,
        "captcha_note": str(wf3h_st.get("captcha_cooldown_note") or "") if cd_rem_min > 0 else "",
    }


def _count_c_shop_outreach_today(today_vn: str) -> dict[str, Any]:
    c_ledger = _load_json(CFG / "gncn_outreach_ledger.json", {}) or {}
    c_ops = _load_json(CFG / "c_shop_ops_state.json", {}) or {}
    wf3j_st = _load_json(CFG / "wf3j_p0_outreach_state.json", {}) or {}
    seen_c_ids: set[str] = set()
    today_cnt = 0
    if wf3j_st.get("date_vn") == today_vn:
        for b in (((wf3j_st.get("shops") or {}).get("c_shop") or {}).get("batches") or []):
            iid = str(b.get("invitation_id") or "")
            cnt = int(b.get("sent_cnt") or 0)
            if cnt > 0 and (not iid or iid not in seen_c_ids):
                if iid:
                    seen_c_ids.add(iid)
                today_cnt += cnt
    for b in (c_ledger.get("target_batches") or []):
        ts = str(b.get("ts") or b.get("ts_vn") or b.get("sent_at") or "")
        iid = str(b.get("invitation_id") or "")
        if today_vn in ts and (b.get("sent") or iid):
            if iid and iid in seen_c_ids:
                continue
            if iid:
                seen_c_ids.add(iid)
            today_cnt += int(b.get("sent_cnt") or b.get("count") or len(b.get("handles") or []))
    live_q = c_ops.get("live_quota") or {}
    hub_online, hub_port = detect_hubstudio_online()
    p0_ready = (CFG / "c_shop_api_secrets.json").exists()
    return {
        "today_sent": today_cnt,
        "hubstudio_online": hub_online,
        "hubstudio_port": hub_port,
        "p0_api_ready": p0_ready,
        "live_quota": live_q,
        "last_outreach": c_ops.get("last_outreach") or {},
        "cumulative_ledger_handles": len(c_ledger.get("invited_handles") or []),
    }


def _count_d_shop_outreach_today(today_vn: str) -> dict[str, Any]:
    d_led = _load_json(CFG / "jackcao_outreach_ledger.json", {}) or {}
    d5 = _load_json(CFG / "d_shop_daily5_ledger.json", {}) or {}
    today_cnt = 0
    for b in (d_led.get("batches") or []):
        ts = str(b.get("sent_at") or b.get("ts") or "")
        if today_vn in ts:
            today_cnt += int(b.get("count") or b.get("sent_cnt") or 0)
    today_skus = 0
    for r in (d5.get("daily_runs") or d5.get("runs") or []):
        if isinstance(r, dict) and str(r.get("date_vn") or "").startswith(today_vn):
            today_skus += int(r.get("published_count") or r.get("count") or 0)
    return {
        "today_sent": today_cnt,
        "cumulative_invited": int(d_led.get("total_invited") or 0),
        "today_scouted_skus": today_skus,
    }


def _count_zalo_today(today_vn: str) -> dict[str, Any]:
    db = CFG / "koc_zalo_crm.db"
    adds_today = 0
    phones_today = 0
    if db.exists():
        try:
            conn = sqlite3.connect(str(db), timeout=5)
            try:
                adds_today = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM creators WHERE updated_at LIKE ? AND zalo_status IN ('已发好友申请','已发直链待挂车')",
                        (f"{today_vn}%",),
                    ).fetchone()[0]
                )
                phones_today = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM creators WHERE created_at LIKE ? AND zalo_phone IS NOT NULL AND TRIM(zalo_phone) != ''",
                        (f"{today_vn}%",),
                    ).fetchone()[0]
                )
            finally:
                conn.close()
        except Exception:
            pass
    return {"adds_today": adds_today, "phones_today": phones_today}


def _count_video_v2_today(today_vn: str) -> dict[str, Any]:
    approved_total = 0
    approved_today = 0
    pending_total = 0
    scarce_skus: list[dict[str, Any]] = []
    per_sku: dict[str, dict[str, int]] = {}
    ap_root = V2_VAULT_ROOT / "05_approved_ready"
    if ap_root.exists():
        for sku_dir in sorted(ap_root.iterdir()):
            if not sku_dir.is_dir():
                continue
            mp4s = list(sku_dir.glob("*.mp4"))
            t_cnt = 0
            for f in mp4s:
                dt = datetime.fromtimestamp(f.stat().st_mtime, VN_TZ).strftime("%Y-%m-%d")
                if dt == today_vn:
                    t_cnt += 1
            approved_total += len(mp4s)
            approved_today += t_cnt
            per_sku[sku_dir.name] = {"approved_total": len(mp4s), "approved_today": t_cnt, "clean_shots": 0}
    pr_root = V2_VAULT_ROOT / "04_pending_review"
    if pr_root.exists():
        for sku_dir in sorted(pr_root.iterdir()):
            if sku_dir.is_dir():
                pending_total += len(list(sku_dir.glob("*.mp4")))
    cs_root = V2_VAULT_ROOT / "03_clean_shots"
    if cs_root.exists():
        for sku_dir in sorted(cs_root.iterdir()):
            if not sku_dir.is_dir():
                continue
            lib = sku_dir / "shot_library_v2.json"
            lib_cnt = 0
            if lib.exists():
                try:
                    lib_cnt = len((json.loads(lib.read_text(encoding="utf-8-sig"))).get("shots") or [])
                except Exception:
                    lib_cnt = 0
            mp4_cnt = len(list(sku_dir.rglob("*.mp4")))
            cnt = max(lib_cnt, mp4_cnt)
            per_sku.setdefault(sku_dir.name, {"approved_total": 0, "approved_today": 0, "clean_shots": 0})["clean_shots"] = cnt
            if cnt < 25:
                scarce_skus.append({"sku": sku_dir.name, "clean_shots": cnt})
    c_vault_total = len(list(C_RESERVE_VAULT.rglob("*.mp4"))) if C_RESERVE_VAULT.exists() else 0
    return {
        "approved_total": approved_total,
        "approved_today": approved_today,
        "pending_total": pending_total,
        "c_reserve_vault_total": c_vault_total,
        "scarce_shot_skus": scarce_skus,
        "per_sku": per_sku,
    }


def get_daily_contract_progress() -> dict[str, Any]:
    """Aggregate live Today Actual vs Daily Quota Contract for B/C/D/Zalo/V2."""
    today = _today_vn()
    contract = load_contract()
    shops = contract.get("shops") or {}

    b_cfg = shops.get("b_shop") or {}
    c_cfg = shops.get("c_shop") or {}
    d_cfg = shops.get("d_shop") or {}
    z_cfg = shops.get("zalo_crm") or {}

    b_act = _count_b_shop_outreach_today(today)
    c_act = _count_c_shop_outreach_today(today)
    d_act = _count_d_shop_outreach_today(today)
    z_act = _count_zalo_today(today)
    v2_act = _count_video_v2_today(today)

    b_tgt = int(b_cfg.get("daily_outreach_target") or 2000)
    b_rem = max(0, b_tgt - b_act["today_sent"])
    if b_act["captcha_cooldown_min"] > 0:
        b_status = "COOLDOWN_BACKOFF"
    elif b_act["today_sent"] >= b_tgt:
        b_status = "DONE"
    else:
        b_status = "IN_PROGRESS"

    # C-shop dynamic target: Official P0 API (6mchau0c91n69) unlocks ZERO-CAPTCHA outreach even without Hubstudio!
    c_live_q = c_act.get("live_quota") or {}
    c_tgt = int(c_cfg.get("daily_outreach_target") or 4000)
    if c_act["today_sent"] >= c_tgt:
        c_status = "DONE"
        c_note = "今日 C 店 P0 官方建联达标 (0滑块·0广告)"
    elif c_act.get("p0_api_ready"):
        c_status = "READY_TO_RUN"
        c_note = "官方 P0 API (6mchau0c91n69) 0滑块直连就绪 (无需开 Hubstudio · L0 0广告)"
    elif not c_act["hubstudio_online"]:
        c_status = "BLOCKED_HUBSTUDIO_CLOSED"
        c_note = "Hubstudio 新建环境2 未开启，无法实时探测 C 店刷新额度；打开后自动探测并建联（L0 0广告）"
    elif c_live_q and not c_live_q.get("is_unlimited") and int(c_live_q.get("rem_total", 1)) == 0:
        c_status = "QUOTA_EXHAUSTED_LIVE"
        c_note = f"实时探测额度已满 ({c_live_q.get('used_num')}/{c_live_q.get('max_quota')})，等待平台刷新"
    else:
        c_status = "READY_TO_RUN"
        c_note = f"Hubstudio 在线 (:{c_act['hubstudio_port']}) · 动态探测额度中"

    d_tgt = int(d_cfg.get("daily_outreach_target") or 200)
    d_status = "DONE" if d_act["today_sent"] >= d_tgt else "IN_PROGRESS"

    z_tgt = int(z_cfg.get("daily_friend_add_target") or 25)
    z_status = "DONE" if z_act["adds_today"] >= z_tgt else "IN_PROGRESS"

    v2_tgt = int(b_cfg.get("daily_video_v2_target") or 6)
    v2_status = "DONE" if v2_act["approved_today"] >= v2_tgt else "IN_PROGRESS"

    return {
        "ok": True,
        "date_vn": today,
        "updated_at_vn": _now_vn(),
        "captcha_policy": contract.get("captcha_policy") or {},
        "lanes": {
            "b_shop_outreach": {
                "label": "B店 达人建联",
                "actual": b_act["today_sent"],
                "target": b_tgt,
                "remaining": b_rem,
                "pct": min(100, int(round(100.0 * b_act["today_sent"] / max(1, b_tgt)))),
                "status": b_status,
                "detail": f"WF3J(P0)={b_act.get('wf3j_today',0)} · WF3I={b_act['wf3i_today']} · WF3H={b_act['wf3h_today']} · 批次={b_act['unique_batches_today']}",
                "captcha_cooldown_min": b_act["captcha_cooldown_min"],
                "captcha_note": b_act["captcha_note"],
            },
            "c_shop_outreach": {
                "label": "C店 达人建联 (动态额度·0广告)",
                "actual": c_act["today_sent"],
                "target": c_tgt,
                "remaining": max(0, c_tgt - c_act["today_sent"]),
                "pct": min(100, int(round(100.0 * c_act["today_sent"] / max(1, c_tgt)))),
                "status": c_status,
                "hubstudio_online": c_act["hubstudio_online"],
                "live_quota": c_live_q,
                "detail": c_note,
                "ads_allowed": False,
            },
            "d_shop_outreach": {
                "label": "D店 jackcao 达人建联",
                "actual": d_act["today_sent"],
                "target": d_tgt,
                "remaining": max(0, d_tgt - d_act["today_sent"]),
                "pct": min(100, int(round(100.0 * d_act["today_sent"] / max(1, d_tgt)))),
                "status": d_status,
                "detail": f"累计 {d_act['cumulative_invited']} 人 · 今日选品 {d_act['today_scouted_skus']}/{d_cfg.get('daily_scout_skus_target', 5)}",
            },
            "zalo_adds": {
                "label": "Zalo 私域加好友",
                "actual": z_act["adds_today"],
                "target": z_tgt,
                "remaining": max(0, z_tgt - z_act["adds_today"]),
                "pct": min(100, int(round(100.0 * z_act["adds_today"] / max(1, z_tgt)))),
                "status": z_status,
                "detail": f"今日新提号 {z_act['phones_today']} 个 · 15s 客服守护运行中",
            },
            "video_v2": {
                "label": "Video V2 今日过审成片",
                "actual": v2_act["approved_today"],
                "target": v2_tgt,
                "remaining": max(0, v2_tgt - v2_act["approved_today"]),
                "pct": min(100, int(round(100.0 * v2_act["approved_today"] / max(1, v2_tgt)))),
                "status": v2_status,
                "detail": f"总过审 {v2_act['approved_total']} 条 · 待审 {v2_act['pending_total']} 条 · C店金库 {v2_act['c_reserve_vault_total']} 条",
                "scarce_shot_skus": v2_act["scarce_shot_skus"],
            },
        },
    }


if __name__ == "__main__":
    print(json.dumps(get_daily_contract_progress(), ensure_ascii=False, indent=2))
