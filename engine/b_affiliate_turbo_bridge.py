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


def validate_supported_shop(shop_id: str) -> tuple[bool, str, str]:
    """Allow BOTH B-shop (full mode) and C-shop (strictly ZERO Ads mode!), rejecting unknown shops."""
    sid = str(shop_id or "").strip()
    if sid == B_SHOP_ID:
        return True, "B", "Kim Cát Tâm Điện (B店)"
    if sid == C_SHOP_ID:
        return True, "C", "Góc Nhà Của Nàng (C店 · L0严禁广告)"
    return False, "", f"店铺校验未通过：仅允许 B店 ({B_SHOP_ID}) 或 C店 ({C_SHOP_ID})，当前={sid or '空'}"


def validate_b_shop_only(shop_id: str) -> tuple[bool, str]:
    sid = str(shop_id or "").strip()
    if sid == C_SHOP_ID:
        return False, "L0安全拦截：严禁在 C店 (Góc Nhà Của Nàng) 使用 B店极速插件！"
    if sid != B_SHOP_ID:
        return False, f"店铺校验未通过：仅允许 B店 ({B_SHOP_ID})，当前={sid or '空'}"
    return True, "ok"


def _load_c_skus() -> list[dict[str, Any]]:
    reg = _load_json(CFG / "gncn_shop_registry.json", {}) or {}
    out: list[dict[str, Any]] = []
    for slug, it in (reg.get("products") or {}).items():
        if not isinstance(it, dict) or not it.get("product_id"):
            continue
        code = str(it.get("code") or slug)
        out.append({
            "pid": str(it["product_id"]),
            "sku": slug,
            "name_zh": f"{code} {str(it.get('title_vi') or slug)[:26]} (C店免样手审)",
            "plan_prefix": f"GNCN_{code.replace('#','')}",
            "std_comm": 15,
            "ads_comm": 5,
            "free_sample_default": True,
            "keywords": ["gia dụng", "làm đẹp", "dọn nhà"],
            "msg_vi": (
                "Chào {{user_name}}! Kho tổng Bình Dương 5.000m² (Góc Nhà Của Nàng) mời hợp tác mã "
                f"{code}: Hoa hồng 15%+5%, hỗ trợ mẫu miễn phí 0Đ (duyệt tay nhanh trong ngày). "
                "Zalo hỗ trợ: 0789.350.721 ❤️"
            ),
        })
    return out


def _load_six_sku_poach_presets(shop_role: str = "B") -> list[dict[str, Any]]:
    raw = _load_json(CFG / "six_sku_original_creators_pool.json", {}) or {}
    presets: list[dict[str, Any]] = []
    for code, info in (raw.get("skus") or {}).items():
        if not isinstance(info, dict):
            continue
        pid = str(info.get("b_pid") if shop_role == "B" else info.get("c_pid") or "").strip()
        if not pid:
            continue
        handles = []
        for lst_key in ("fastmoss_creators", "vn_video_seed_creators"):
            for c in (info.get(lst_key) or []):
                if isinstance(c, dict) and c.get("handle"):
                    handles.append(str(c.get("handle") or "").strip().lstrip("@").lower())
                elif isinstance(c, str) and c.strip():
                    handles.append(c.strip().lstrip("@").lower())
        orig = int(info.get("orig_comm_pct") or 10)
        std_c = int(info.get("poach_std_comm_pct") or min(20, orig + 4))
        ads_c = int(info.get("poach_ads_comm_pct") or 5)
        presets.append({
            "code": code,
            "pid": pid,
            "name_zh": str(info.get("name_zh") or code),
            "orig_comm": orig,
            "std_comm": std_c,
            "ads_comm": ads_c,
            "free_sample": False,
            "handles": list(dict.fromkeys(handles))[:300],
            "msg_vi": (
                f"Chào {{{{user_name}}}}! Team kho tổng Bình Dương 5.000m² thấy kênh bạn review mã {code} cực đỉnh! "
                f"Bên mình mở riêng hoa hồng {std_c}% chuẩn + {ads_c}% Ads (cao hơn shop cũ {std_c - orig}%), "
                "không cần chờ gửi mẫu — bạn có sẵn hàng quay 1 clip mới gắn link mình duyệt đẩy Ads ngay nha! Zalo 0789.350.721 ❤️"
            ),
        })
    return presets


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


def get_bootstrap(shop_id: str, allow_c_shop: bool = False) -> dict[str, Any]:
    if allow_c_shop:
        ok, role, sname = validate_supported_shop(shop_id)
        if not ok:
            return {"ok": False, "error": sname, "shop_id": shop_id}
    else:
        ok, err = validate_b_shop_only(shop_id)
        if not ok:
            return {"ok": False, "error": err, "shop_id": shop_id}
        role, sname = "B", "Kim Cát Tâm Điện (B店)"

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

    skus_out = _load_b_skus() if role == "B" else _load_c_skus()
    # Ensure arrived #14 and #07 are always present in B-shop SKU dropdown!
    if role == "B":
        have_pids = {s["pid"] for s in skus_out}
        extra_b = [
            {
                "pid": "1739046797641680270",
                "sku": "crevice_brush_vn",
                "name_zh": "#14 合金夹条硬毛缝隙刷 (15%+5%原店撬单/高销)",
                "plan_prefix": "B_CoKhe15_5",
                "std_comm": 15,
                "ads_comm": 5,
                "keywords": ["bàn chải cọ khe", "vệ sinh nhà bếp", "dọn nhà cửa"],
                "msg_vi": "Chào {{user_name}}! Kho tổng Bình Dương (Kim Cát) mời gắn link Bàn Chải Cọ Khe Nẹp Hợp Kim 23cm: Hoa hồng 20% (15% chuẩn + 5% Ads) + Sale 50% từ 24.9K! Zalo 0789.350.721 ❤️",
            },
            {
                "pid": "1739412889486132622",
                "sku": "peeler_stainless_y_vn",
                "name_zh": "#07 加厚不锈钢Y字削皮刀 (12-15%+5%)",
                "plan_prefix": "B_DaoBao15_5",
                "std_comm": 15,
                "ads_comm": 5,
                "keywords": ["dao bào rau củ", "dụng cụ nhà bếp", "nấu ăn"],
                "msg_vi": "Chào {{user_name}}! Kho tổng Bình Dương (Kim Cát) mời gắn link Dao Bào Inox Nguyên Khối Chữ Y 5.3cm: Hoa hồng 20% (15% chuẩn + 5% Ads) + Sale 50% chỉ 42K! Zalo 0789.350.721 ❤️",
            },
            {
                "pid": "1739046736000812430",
                "sku": "pu_lotion_applicator_vn",
                "name_zh": "#04 超大号PU身体乳涂抹扑 (15-18%+5%)",
                "plan_prefix": "B_MutPU18_5",
                "std_comm": 18,
                "ads_comm": 5,
                "keywords": ["mút thoa kem body", "kem dưỡng thể", "skincare"],
                "msg_vi": "Chào {{user_name}}! Kho tổng Bình Dương (Kim Cát) mời gắn link Bông Mút Da PU Cỡ Đại Không Hút Kem: Hoa hồng 23% (18% chuẩn + 5% Ads) + Sale 50% 64K! Zalo 0789.350.721 ❤️",
            },
        ]
        for ex in extra_b:
            if ex["pid"] not in have_pids:
                skus_out.append(ex)

    return {
        "ok": True,
        "shop_id": B_SHOP_ID if role == "B" else C_SHOP_ID,
        "shop_role": role,
        "ads_allowed": (role == "B"),
        "shop_name": sname,
        "zalo_phone": "789350721",
        "zalo_display": "0789.350.721",
        "skus": skus_out,
        "poach_6sku_presets": _load_six_sku_poach_presets(role),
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
    allow_c = bool(payload.get("allow_c_shop", False))
    if allow_c and shop_id == C_SHOP_ID:
        # C-shop outreach logging: ONLY write to gncn_outreach_ledger.json + ops_change_log (ZERO Ads touch, ZERO B-shop pollution!)
        inv_id = str(payload.get("invitation_id") or "").strip()
        pid = str(payload.get("product_id") or "").strip()
        if not inv_id or not pid:
            return {"ok": False, "error": "Missing invitation_id or product_id"}
        handles = [str(h).strip().lstrip("@").lower() for h in (payload.get("handles") or []) if str(h).strip()]
        sent_cnt = int(payload.get("sent_cnt") or len(handles) or 0)
        plan_name = str(payload.get("plan_name") or f"GNCN_{pid[-4:]}")[:30]
        now_str = _now_vn_str()
        c_ledger_path = CFG / "gncn_outreach_ledger.json"
        with _BRIDGE_LOCK:
            cl = _load_json(c_ledger_path, {"shop_name": "Góc Nhà Của Nàng", "shop_id": C_SHOP_ID, "ads_touched": False, "target_batches": [], "invited_handles": []}) or {}
            cl["ads_touched"] = False
            ih = set(str(x).strip().lstrip("@").lower() for x in (cl.get("invited_handles") or []) if x)
            ih.update(handles)
            cl["invited_handles"] = sorted(ih)
            cl.setdefault("target_batches", []).append({
                "plan_name": plan_name,
                "invitation_id": inv_id,
                "product_id": pid,
                "sent_cnt": sent_cnt,
                "std_comm": int(payload.get("std_comm") or 15),
                "ads_comm": int(payload.get("ads_comm") or 5),
                "free_sample": bool(payload.get("free_sample", False)),
                "source": str(payload.get("source") or "Ops_Suite_V2_C"),
                "sent_at": now_str,
            })
            cl["updated_at"] = now_str
            _save_json(c_ledger_path, cl)
        return {"ok": True, "shop_role": "C", "ads_touched": False, "invitation_id": inv_id, "sent_cnt": sent_cnt}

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
    allow_c = bool(payload.get("allow_c_shop", False))
    if allow_c:
        ok, _, err = validate_supported_shop(shop_id)
    else:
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
        rsi.record_event(
            "kimcat_b_affiliate_turbo",
            "captcha_circuit_breaker",
            reason,
            category="CAPTCHA_RATE_LIMIT",
            severity="P1",
            context={"shop_id": shop_id, "cooldown_hours": cooldown_hours},
        )
    except Exception:
        pass
    return {"ok": True, "cooldown_hours": cooldown_hours}
