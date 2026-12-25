#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local Bridge API for KimCat B-Shop Affiliate Turbo Chrome Extension (`shop_id=7494953502464379278` ONLY!).

Provides:
  1. `get_bootstrap(shop_id)` -> Strictly validates B-shop ID (`7494953502464379278`, hard-rejects C-shop / unknown shops!),
     returns all 7 B-shop SKUs + VN high-conversion templates (`{{user_name}}` + Zalo `0789.350.721`),
     exact historical dedup handle sets from `config/outreach_ledger.json` (34,900+ records!),
     today's live sent/batch stats, and preloaded competitor/A-shop precision handle lists!
  2. `log_batch(payload)` -> Atomically records a confirmed batch (`invitation_id` required!) into:
     - `config/outreach_ledger.json`
     - `config/wf3h_b_nosample_state.json` (auto-feeds 12:00/17:00 B/C/D daily briefing!)
     - `config/ops_change_log.json`
  3. `report_captcha(payload)` -> Records CAPTCHA event into RSI telemetry + sets 3h cooldown in `wf3h_b_nosample_state.json`
     so unattended WF0 waves pause safely without hammering TikTok.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
if str(ROOT / "workflows") not in sys.path:
    sys.path.insert(0, str(ROOT / "workflows"))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

B_SHOP_ID = "7494953502464379278"
C_SHOP_ID = "7495154641057121753"
VN_TZ = timezone(timedelta(hours=7))

LEDGER_PATH = CFG / "outreach_ledger.json"
WF3H_STATE_PATH = CFG / "wf3h_b_nosample_state.json"
OPS_LOG_PATH = CFG / "ops_change_log.json"
POACH_LISTS_PATH = CFG / "wf3c_poach_lists.json"

_BRIDGE_LOCK = threading.Lock()


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def validate_b_shop_only(shop_id: str) -> tuple[bool, str]:
    sid = str(shop_id or "").strip()
    if sid == C_SHOP_ID:
        return False, "L0安全拦截：严禁在 C店 (Góc Nhà Của Nàng) 使用 B店极速插件！"
    if sid != B_SHOP_ID:
        return False, f"店铺校验未通过：仅允许 B店 ({B_SHOP_ID})，当前={sid or '空'}"
    return True, "ok"


def _load_b_skus() -> list[dict[str, Any]]:
    try:
        import wf3h_b_nosample_daily_wave as wf3h
        skus = []
        for s in wf3h.B_NOSAMPLE_SKUS:
            msg = str(s.get("msg_vi") or "")
            if "{{user_name}}" not in msg and msg.startswith("Chào bạn!"):
                msg = msg.replace("Chào bạn!", "Chào {{user_name}}!", 1)
            skus.append({
                "pid": str(s["pid"]),
                "sku": str(s["sku"]),
                "name_zh": str(s["name_zh"]),
                "plan_prefix": str(s["plan_prefix"]),
                "std_comm": int(s.get("std_comm") or 15),
                "ads_comm": int(s.get("ads_comm") or 7),
                "keywords": list(s.get("keywords") or []),
                "msg_vi": msg,
            })
        return skus
    except Exception:
        return [
            {
                "pid": "1739046218178463118",
                "sku": "bathroom_magic_eraser_vn",
                "name_zh": "#01B 浴室玻璃水垢魔力擦 (15%+7%零寄样)",
                "plan_prefix": "B_NoSamp15_7_Canxi",
                "std_comm": 15,
                "ads_comm": 7,
                "keywords": ["tẩy cặn canxi", "mút chà kính", "vệ sinh nhà tắm"],
                "msg_vi": "Chào {{user_name}}! Shop Kim Cát (kho Bình Dương) mời gắn link Mút Chà Cặn Canxi 2 Mặt (không cần chờ mẫu): Hoa hồng 22% (15% chuẩn + 7% Ads) + Freeship. Zalo 0789.350.721 ❤️",
            }
        ]


def _load_precision_pools() -> dict[str, list[str]]:
    pools: dict[str, list[str]] = {}
    raw = _load_json(POACH_LISTS_PATH, {})
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, list):
                cleaned = []
                for item in v:
                    if isinstance(item, str) and item.strip():
                        cleaned.append(item.strip().lstrip("@").lower())
                    elif isinstance(item, dict) and (item.get("handle") or item.get("user_name")):
                        cleaned.append(str(item.get("handle") or item.get("user_name")).strip().lstrip("@").lower())
                if cleaned:
                    pools[str(k)] = list(dict.fromkeys(cleaned))[:500]
    return pools


def get_bootstrap(shop_id: str) -> dict[str, Any]:
    ok, err = validate_b_shop_only(shop_id)
    if not ok:
        return {"ok": False, "error": err, "shop_id": shop_id}

    with _BRIDGE_LOCK:
        ledger = _load_json(LEDGER_PATH, {}) or {}
        st = _load_json(WF3H_STATE_PATH, {}) or {}

    by_prod = ledger.get("by_product") or {}
    known_by_pid: dict[str, list[str]] = {}
    all_known: set[str] = set()
    for pid, pinfo in by_prod.items():
        if isinstance(pinfo, dict):
            hs = [str(h).strip().lstrip("@").lower() for h in (pinfo.get("invited_handles") or []) if h]
            known_by_pid[str(pid)] = hs
            all_known.update(hs)

    today = _today_vn()
    today_confirmed = 0
    today_batches = 0
    for h in (st.get("history") or []):
        if str(h.get("ts_vn") or "").startswith(today):
            for b in (h.get("batches") or []):
                today_batches += 1
                if b.get("sent") or b.get("invitation_id"):
                    today_confirmed += int(b.get("sent_cnt") or 0)

    cd_until = float(st.get("captcha_cooldown_until_ts") or 0.0)
    cd_rem_min = max(0, int((cd_until - time.time()) // 60) + 1) if cd_until > time.time() else 0

    return {
        "ok": True,
        "shop_id": B_SHOP_ID,
        "shop_name": "Kim Cát Tâm Điện (B店)",
        "zalo_phone": "789350721",
        "zalo_display": "0789.350.721",
        "skus": _load_b_skus(),
        "known_by_pid": known_by_pid,
        "known_total_unique": len(all_known),
        "ledger_total_invited": int(ledger.get("total_invited") or 0),
        "today_vn": today,
        "today_confirmed_sent": today_confirmed,
        "today_batches": today_batches,
        "captcha_cooldown_min": cd_rem_min,
        "precision_pools": _load_precision_pools(),
        "categories_vn": [
            {"id": "600001", "name": "家居用品 (Home Supplies)"},
            {"id": "601450", "name": "美妆个护 (Beauty & Personal Care)"},
            {"id": "600024", "name": "厨具 (Kitchenware)"},
            {"id": "605248", "name": "电脑和办公设备 (Computers & Office)"},
            {"id": "604453", "name": "时尚配饰 (Fashion Accessories)"},
            {"id": "601739", "name": "女装和内衣 (Womenswear)"},
            {"id": "604579", "name": "家用电器 (Home Appliances)"},
            {"id": "604968", "name": "家纺布艺 (Textiles)"},
        ],
    }


def log_batch(payload: dict[str, Any]) -> dict[str, Any]:
    shop_id = str(payload.get("shop_id") or "")
    ok, err = validate_b_shop_only(shop_id)
    if not ok:
        return {"ok": False, "error": err}

    inv_id = str(payload.get("invitation_id") or "").strip()
    pid = str(payload.get("product_id") or "").strip()
    if not inv_id or not pid:
        return {"ok": False, "error": "Missing invitation_id or product_id"}

    handles = [
        str(h).strip().lstrip("@").lower()
        for h in (payload.get("handles") or [])
        if str(h).strip()
    ]
    sent_cnt = int(payload.get("sent_cnt") or len(handles) or 0)
    plan_name = str(payload.get("plan_name") or f"KC_Turbo_{pid[-4:]}")[:30]
    sku = str(payload.get("sku") or pid)
    product_name = str(payload.get("product_name") or sku)
    std_comm = int(payload.get("std_comm") or 15)
    ads_comm = int(payload.get("ads_comm") or 7)
    free_sample = bool(payload.get("free_sample", False))
    source = str(payload.get("source") or "KimCat_B_Turbo_Extension")
    keyword = str(payload.get("keyword") or "")
    now_str = _now_vn_str()

    with _BRIDGE_LOCK:
        # 1) Update outreach_ledger.json
        ledger = _load_json(LEDGER_PATH, {"total_invited": 0, "batches": [], "by_product": {}}) or {}
        bp = ledger.setdefault("by_product", {})
        pr = bp.setdefault(pid, {"total_invited": 0, "invited_handles": []})
        known = set(str(x).strip().lstrip("@").lower() for x in (pr.get("invited_handles") or []) if x)
        known.update(handles)
        pr["invited_handles"] = sorted(known)
        pr["total_invited"] = int(pr.get("total_invited") or 0) + sent_cnt
        ledger["total_invited"] = int(ledger.get("total_invited") or 0) + sent_cnt
        ledger.setdefault("batches", []).append({
            "batch": plan_name,
            "invitation_id": inv_id,
            "product_id": pid,
            "product_name": product_name,
            "count": sent_cnt,
            "std_comm": std_comm,
            "ads_comm": ads_comm,
            "free_sample": free_sample,
            "source": source,
            "sample_handles": handles[:10],
            "sent_at": now_str,
        })
        _save_json(LEDGER_PATH, ledger)

        # 2) Update wf3h_b_nosample_state.json (feeds BCD daily briefing automatically!)
        st = _load_json(WF3H_STATE_PATH, {"cursor": 0, "total_sent": 0, "history": []}) or {}
        st["total_sent"] = int(st.get("total_sent") or 0) + sent_cnt
        st["updated_at_vn"] = now_str
        st.setdefault("history", []).append({
            "ts_vn": now_str,
            "batches": [
                {
                    "sku": sku,
                    "pid": pid,
                    "keyword": keyword,
                    "plan_name": plan_name,
                    "sent": True,
                    "sent_cnt": sent_cnt,
                    "overlap_removed": int(payload.get("overlap_removed") or 0),
                    "invitation_id": inv_id,
                    "free_sample": free_sample,
                    "std_comm": std_comm,
                    "ads_comm": ads_comm,
                    "source": source,
                }
            ],
        })
        st["history"] = st["history"][-120:]
        _save_json(WF3H_STATE_PATH, st)

        # 3) Append to ops_change_log.json
        ops = _load_json(OPS_LOG_PATH, [])
        if isinstance(ops, list):
            ops.append({
                "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S"),
                "actor": source,
                "shop": "B店 Kim Cát Tâm Điện (7494953502464379278)",
                "action": "targeted_affiliate_outreach",
                "target": f"{plan_name} (PID={pid})",
                "before": f"known={len(known) - len(handles)}",
                "after": f"sent={sent_cnt} inv={inv_id} comm={std_comm}%+{ads_comm}% free_sample={free_sample}",
            })
            _save_json(OPS_LOG_PATH, ops)

    return {
        "ok": True,
        "invitation_id": inv_id,
        "sent_cnt": sent_cnt,
        "product_known_total": len(known),
        "wf3h_total_sent": int(st["total_sent"]),
    }


def report_captcha(payload: dict[str, Any]) -> dict[str, Any]:
    shop_id = str(payload.get("shop_id") or "")
    ok, err = validate_b_shop_only(shop_id)
    if not ok:
        return {"ok": False, "error": err}
    cooldown_hours = max(1.0, min(6.0, float(payload.get("cooldown_hours") or 3.0)))
    reason = str(payload.get("reason") or "captcha_detected_in_turbo_extension")[:200]
    with _BRIDGE_LOCK:
        st = _load_json(WF3H_STATE_PATH, {"cursor": 0, "total_sent": 0, "history": []}) or {}
        st["captcha_cooldown_until_ts"] = time.time() + cooldown_hours * 3600.0
        st["captcha_reason"] = reason
        st["updated_at_vn"] = _now_vn_str()
        _save_json(WF3H_STATE_PATH, st)
    try:
        import rsi_telemetry as rsi
        rsi.log_error(
            workflow="kimcat_b_affiliate_turbo",
            step="captcha_circuit_breaker",
            error_type="CAPTCHA_TRIGGERED",
            message=reason,
            zone="HUMAN_GATE_RED",
        )
    except Exception:
        pass
    return {"ok": True, "cooldown_hours": cooldown_hours}
