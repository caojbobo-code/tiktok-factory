#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sample Follow-up & Weekly Review Engine (`engine/sample_followup_engine.py`) — 交片追踪 + 自动催片 + 白嫖黑名单 + 每周审样复盘.

Boss 2027-01-02:
  1) 寄样 7 天内没发视频 → 官方 P0 IM 自动越语催片（最多 2 次，间隔 ≥3 天）；
  2) 14 天还不发 → 拉进白嫖黑名单 `config/sample_ghost_blacklist.json`，审样台自动打红灯、以后不再放样；
  3) 每周按 SKU 出复盘表：寄样数 / 出片率 / 出单视频数 / 出单 / GMV / B店投流 ROI → 决定加码还是止损。

Data source: `engine/sample_outcome_tracker.py` cohort ledger (Official P0 sample status + shop video perf + affiliate orders,
B-shop only P1 GMV Max). C-shop L0: ZERO Ads API touch, IM copy never mentions Kim Cát / Ads.

CLI:
  python engine/sample_followup_engine.py --daily [--dry-run]     # refresh outcomes + nudge + blacklist
  python engine/sample_followup_engine.py --weekly                # refresh outcomes + weekly SKU review (md/xlsx)
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
SHARED_DIR = ROOT / "tri_agent_hub" / "shared_files"
for _p in (str(ROOT), str(ROOT / "engine"), str(ROOT / "workflows")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

GHOST_PATH = CFG / "sample_ghost_blacklist.json"
FOLLOWUP_LEDGER_PATH = CFG / "sample_followup_ledger.json"
WEEKLY_JSON_PATH = CFG / "sample_weekly_review.json"
WEEKLY_MD = SHARED_DIR / "每周审样复盘_latest.md"
WEEKLY_XLSX = SHARED_DIR / "每周审样复盘_latest.xlsx"

VN_TZ = timezone(timedelta(hours=7))
FX_VND_PER_RMB = 3930.0
NUDGE_FIRST_DAY = 7
GHOST_DAY = 14
MAX_NUDGES = 2
NUDGE_GAP_DAYS = 3
SHIPPED_STATES = ("SHIPPED", "CONTENT_PENDING")
_LOCK = threading.Lock()

C_SHOP_FORBIDDEN_WORDS = ("kim cát", "kim cat", "gmv max", "ads", "quảng cáo", "bơm quỹ")

SKU_VI: dict[str, tuple[str, str]] = {
    "N8": ("Đá tẩy lông Nano", "chà thử lên tay/chân cho thấy lông sạch ngay trước camera"),
    "06": ("Lược tạo phồng chân tóc", "chải thử trước–sau cho thấy chân tóc phồng rõ"),
    "04": ("Mút PU thoa kem body", "lấy kem thoa lên tay/chân bằng mút cho thấy tán đều, không tốn kem"),
    "01B": ("Mút tẩy cặn canxi kính", "chà vết cặn trên kính/vòi nước cho thấy sạch trước–sau"),
    "14": ("Bàn chải cọ khe hợp kim", "cọ khe bẩn (ron gạch/cửa lùa) cho thấy sạch ngay"),
    "07": ("Dao bào inox chữ Y", "bào củ quả thật (cà rốt/khoai) cho thấy bào mỏng, nhanh"),
    "OLD_RAZOR": ("Dao tỉa lông mày 2 đầu", "tỉa gọn lông mày trước–sau thật rõ trong 10 giây"),
    "OLD_CLOTH": ("Khăn lưới bạc rửa chén", "chà nồi chảo bẩn rồi xả nước trôi sạch dầu mỡ ngay"),
    "OLD_STAND": ("Giá đỡ laptop mini", "dán và kê laptop thật cho thấy chắc chắn, thoáng khí"),
    "OLD_SPONGE": ("Bông mút rửa mặt", "nhúng nước tạo bọt rửa mặt thật cho thấy mềm mịn"),
}

SKU_ZH_LABELS: dict[str, str] = {
    "N8": "#N8 纳米玻璃脱毛器",
    "06": "#06 透灰高颅顶魔力梳",
    "04": "#04 PU身体乳涂抹扑",
    "01B": "#01B 浴室玻璃水垢魔力擦",
    "14": "#14 合金硬毛缝隙刷",
    "07": "#07 不锈钢Y字削皮刀",
    "OLD_RAZOR": "老品·双头修眉刀",
    "OLD_CLOTH": "老品·银丝洗碗布",
    "OLD_STAND": "老品·迷你笔记本支架",
    "OLD_SPONGE": "老品·椭圆洗脸扑",
}

PID_TO_CODE: dict[str, str] = {
    "1739227277968115086": "N8",
    "1739046694427854222": "06",
    "1739046736000812430": "04",
    "1739046218178463118": "01B",
    "1739046797641680270": "14",
    "1739412889486132622": "07",
    "1738703397814371726": "OLD_RAZOR",
    "1738679748299097486": "OLD_CLOTH",
    "1738967337902704014": "OLD_STAND",
    "1738967422904927630": "OLD_SPONGE",
}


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


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(str(v).replace(",", "").strip())
    except Exception:
        return default


def _to_int(v: Any, default: int = 0) -> int:
    try:
        return int(round(_to_float(v, float(default))))
    except Exception:
        return default


def _days_since(ts_str: str) -> int:
    s = str(ts_str or "").strip()[:10]
    if not s:
        return 0
    try:
        return max(0, (datetime.now(VN_TZ).date() - datetime.strptime(s, "%Y-%m-%d").date()).days)
    except Exception:
        return 0


def sku_code_of(product_title: str, product_id: str = "") -> str:
    pid = str(product_id or "").strip()
    if pid in PID_TO_CODE:
        return PID_TO_CODE[pid]
    t = str(product_title or "").strip()
    m = re.search(r"#\s*(N8|01B|06|04|14|07)\b", t, re.I)
    if m:
        return m.group(1).upper()
    tl = t.lower()
    if "lông mày" in tl or "修眉刀" in t:
        return "OLD_RAZOR"
    if "khăn lưới" in tl or "rửa chén" in tl or "洗碗布" in t:
        return "OLD_CLOTH"
    if "laptop" in tl or "笔记本支架" in t:
        return "OLD_STAND"
    if "rửa mặt" in tl or "洗脸扑" in t:
        return "OLD_SPONGE"
    return t[:14] if t else (f"PID{pid[-6:]}" if pid else "未知商品")


def sku_label_of(product_title: str, product_id: str = "") -> str:
    code = sku_code_of(product_title, product_id)
    if code in SKU_ZH_LABELS:
        return SKU_ZH_LABELS[code]
    return code


# ---------------------------------------------------------------- Ghost blacklist
def load_ghost_blacklist() -> dict[str, Any]:
    raw = _load_json(GHOST_PATH, None)
    if isinstance(raw, dict) and isinstance(raw.get("shops"), dict):
        raw["shops"].setdefault("b_shop", {})
        raw["shops"].setdefault("c_shop", {})
        return raw
    return {"updated_at_vn": "", "shops": {"b_shop": {}, "c_shop": {}}}


_GHOST_CACHE: dict[str, Any] = {"mtime": None, "data": None}


def is_ghost_creator(shop_key: str, handle: str) -> dict[str, Any] | None:
    """Fast mtime-cached lookup used by `sample_audit_v4.score_applicant_v4` to hard-block 14d no-video freeloaders."""
    hk = str(handle or "").strip().lstrip("@").lower()
    if not hk or not GHOST_PATH.exists():
        return None
    try:
        mt = GHOST_PATH.stat().st_mtime
        if _GHOST_CACHE["mtime"] != mt:
            _GHOST_CACHE["data"] = load_ghost_blacklist()
            _GHOST_CACHE["mtime"] = mt
        shops = (_GHOST_CACHE["data"] or {}).get("shops") or {}
        # A freeloader in one shop is a freeloader in both (same creator, same behavior)
        return (shops.get(shop_key) or {}).get(hk) or next((v.get(hk) for v in shops.values() if isinstance(v, dict) and v.get(hk)), None)
    except Exception:
        return None


# ---------------------------------------------------------------- IM nudge copy
def build_nudge_text(shop_key: str, handle: str, product_title: str, nudge_no: int, days: int) -> str:
    u = str(handle or "").strip().lstrip("@")
    greet = f"@{u}" if u else "bạn"
    code = sku_code_of(product_title)
    name_vi, tip_vi = SKU_VI.get(code, ("sản phẩm mẫu", "mở hộp và dùng thử thật ngay trước camera"))
    if nudge_no <= 1:
        txt = (
            f"Chào {greet} ❤️ Mẫu {name_vi} shop gửi bạn đã nhận được chưa ạ? "
            f"Bạn quay giúp shop 1 clip 15-30s gắn giỏ hàng nhé. Mẹo ra đơn nhanh: {tip_vi}, nói cảm nhận thật bằng giọng của bạn. "
        )
        if shop_key == "b_shop":
            txt += "Clip lên xong nhắn shop, team sẽ hỗ trợ đẩy thêm view cho clip nha ✨"
        else:
            txt += "Clip lên xong nhắn shop để shop hỗ trợ ghim và chia sẻ thêm nha ✨"
    else:
        txt = (
            f"Chào {greet}, shop nhắc nhẹ lần 2 về clip mẫu {name_vi} (đã {days} ngày) ạ 🙏 "
            f"Chỉ cần 1 clip 15-30s: {tip_vi} là đủ. "
            f"Nếu quá {GHOST_DAY} ngày chưa có clip, hệ thống shop sẽ tạm dừng duyệt mẫu cho tài khoản. Cảm ơn bạn nhiều ❤️"
        )
    if shop_key == "c_shop":
        low = txt.lower()
        for bad in C_SHOP_FORBIDDEN_WORDS:
            if bad in low:
                raise ValueError(f"L0 C-SHOP VIOLATION: forbidden term '{bad}' in C-shop nudge copy!")
    return txt


def _send_im_text(shop_key: str, open_id: str, text: str) -> dict[str, Any]:
    import wf3j_p0_4k_category_outreach_and_im as wf3j

    r_cv = wf3j._call_shop_api(shop_key, "/affiliate_seller/202508/conversations", method="POST",
                               json_body={"creator_open_id": open_id, "only_need_conversation_id": False})
    if not r_cv.get("ok") and (r_cv.get("http_status") == 429 or "too many requests" in str(r_cv.get("message") or "").lower()):
        time.sleep(3.5)
        r_cv = wf3j._call_shop_api(shop_key, "/affiliate_seller/202508/conversations", method="POST",
                                   json_body={"creator_open_id": open_id, "only_need_conversation_id": False})
    if not r_cv.get("ok"):
        return {"ok": False, "stage": "conversation", "message": str(r_cv.get("message") or r_cv.get("code") or "")}
    d = r_cv.get("data") or {}
    conv_id = str(d.get("conversation_id") or (d.get("conversation") or {}).get("id") or "")
    if not conv_id:
        return {"ok": False, "stage": "conversation", "message": "empty conversation_id"}
    r_m = wf3j._call_shop_api(shop_key, f"/affiliate_seller/202412/conversations/{conv_id}/messages", method="POST",
                              json_body={"msg_type": "TEXT", "content": json.dumps({"content": text}, ensure_ascii=False)})
    if not r_m.get("ok"):
        return {"ok": False, "stage": "message", "message": str(r_m.get("message") or r_m.get("code") or "")}
    return {"ok": True, "conversation_id": conv_id}


def _is_quota_msg(msg: str) -> bool:
    m = str(msg or "").lower()
    return any(k in m for k in ("quota", "weekly", "daily", "limit", "exceed", "reach the max", "too many requests"))


# ---------------------------------------------------------------- Daily follow-up
def plan_followups(records: list[dict[str, Any]], fl_ledger: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Pure function: classify every ledger record into nudge / ghost / awaiting-ship buckets."""
    nudge, ghost, await_ship, posted = [], [], [], []
    today = _today_vn()
    hist = fl_ledger.get("records") or {}
    for r in records:
        if r.get("outcome_code") == "CANCELLED":
            continue
        st = str(r.get("sample_status") or "").upper()
        days = _days_since(str(r.get("approved_at_vn") or ""))
        posted_n = _to_int(r.get("posted_videos_count"), 0)
        key = str(r.get("cohort_key") or f"{r.get('shop_key')}:{r.get('handle_lower')}")
        h = hist.get(key) or {}
        row = {
            "cohort_key": key,
            "shop_key": r.get("shop_key"),
            "handle": r.get("handle"),
            "handle_lower": str(r.get("handle_lower") or r.get("handle") or "").lower(),
            "open_id": str(r.get("creator_open_id") or ""),
            "product_title": r.get("product_title") or "",
            "sku": sku_code_of(r.get("product_title") or "", r.get("product_id") or ""),
            "days": days,
            "sample_status": st,
            "nudges_sent": _to_int(h.get("nudges_sent"), 0),
            "last_nudge_date": str(h.get("last_nudge_date") or ""),
        }
        if posted_n > 0 or st == "COMPLETED":
            posted.append(row)
            continue
        if st in ("AWAITING_SHIPMENT", "APPROVED_LOCAL"):
            if days >= 2:
                await_ship.append(row)
            continue
        if st not in SHIPPED_STATES:
            continue
        if days >= GHOST_DAY:
            ghost.append(row)
            continue
        if days >= NUDGE_FIRST_DAY and row["nudges_sent"] < MAX_NUDGES:
            gap_ok = (not row["last_nudge_date"]) or _days_since(row["last_nudge_date"]) >= NUDGE_GAP_DAYS
            if gap_ok and row["last_nudge_date"] != today:
                nudge.append(row)
    return {"nudge": nudge, "ghost": ghost, "await_ship": await_ship, "posted": posted}


def run_daily_followup(shop_scope: str = "both", *, dry_run: bool = False, max_nudges_per_shop: int = 60, refresh: bool = True) -> dict[str, Any]:
    import sample_outcome_tracker as sot

    t0 = time.time()
    if refresh:
        try:
            sot.refresh_outcomes(shop_scope=shop_scope, days=30, include_backfill=True)
        except Exception as exc:
            print(f"[FOLLOWUP] refresh_outcomes warn: {exc}", flush=True)
    ledger = sot.load_ledger()
    shops = ["b_shop", "c_shop"] if shop_scope in ("both", "all") else [shop_scope]
    records = [r for r in (ledger.get("records") or {}).values() if r.get("shop_key") in shops]

    with _LOCK:
        fl = _load_json(FOLLOWUP_LEDGER_PATH, {"records": {}, "runs": []})
        fl.setdefault("records", {})
        plan = plan_followups(records, fl)

        # 1) Nudge via Official P0 IM (TEXT only, C-shop zero-ads copy)
        sent, failed, skipped_no_oid = [], [], []
        quota_hit: dict[str, str] = {}
        per_shop_cnt: dict[str, int] = {}
        for row in plan["nudge"]:
            sk = str(row["shop_key"])
            if sk in quota_hit or per_shop_cnt.get(sk, 0) >= max_nudges_per_shop:
                continue
            if not row["open_id"]:
                skipped_no_oid.append(row["handle"])
                continue
            nudge_no = row["nudges_sent"] + 1
            text = build_nudge_text(sk, row["handle"], row["product_title"], nudge_no, row["days"])
            if dry_run:
                sent.append({**row, "nudge_no": nudge_no, "text": text, "dry_run": True})
                continue
            res = _send_im_text(sk, row["open_id"], text)
            if res.get("ok"):
                per_shop_cnt[sk] = per_shop_cnt.get(sk, 0) + 1
                rec = fl["records"].setdefault(row["cohort_key"], {})
                rec.update({
                    "shop_key": sk, "handle": row["handle"], "nudges_sent": nudge_no,
                    "last_nudge_date": _today_vn(), "last_nudge_at_vn": _now_vn(),
                })
                rec.setdefault("history", []).append({"ts_vn": _now_vn(), "nudge_no": nudge_no, "days": row["days"]})
                sent.append({**row, "nudge_no": nudge_no})
                time.sleep(1.2)
            else:
                failed.append({"handle": row["handle"], "shop": sk, "error": res.get("message")})
                if _is_quota_msg(res.get("message") or ""):
                    quota_hit[sk] = str(res.get("message") or "")

        # 2) Ghost blacklist (14d no video) -> hard red in sample audit
        new_ghosts = []
        if not dry_run and plan["ghost"]:
            gb = load_ghost_blacklist()
            for row in plan["ghost"]:
                sk = str(row["shop_key"])
                hk = row["handle_lower"]
                if hk and hk not in gb["shops"][sk]:
                    gb["shops"][sk][hk] = {
                        "handle": row["handle"], "sku": row["sku"], "product_title": row["product_title"],
                        "days_no_video": row["days"], "nudges_sent": row["nudges_sent"], "blacklisted_at_vn": _now_vn(),
                        "reason": f"寄样 {row['days']} 天未交片（已催 {row['nudges_sent']} 次）",
                    }
                    new_ghosts.append(row)
            gb["updated_at_vn"] = _now_vn()
            _save_json(GHOST_PATH, gb)

        summary = {
            "ts_vn": _now_vn(),
            "dry_run": dry_run,
            "tracked": len(records),
            "posted_creators": len(plan["posted"]),
            "nudge_due": len(plan["nudge"]),
            "nudged": len(sent),
            "nudge_failed": len(failed),
            "skipped_no_open_id": len(skipped_no_oid),
            "quota_hit": quota_hit,
            "ghost_total_due": len(plan["ghost"]),
            "ghost_new_blacklisted": len(new_ghosts),
            "await_ship_over_2d": len(plan["await_ship"]),
            "elapsed_s": round(time.time() - t0, 1),
        }
        if not dry_run:
            fl["runs"] = (fl.get("runs") or [])[-60:] + [summary]
            fl["last_run"] = summary
            _save_json(FOLLOWUP_LEDGER_PATH, fl)

    return {
        "ok": True,
        **summary,
        "nudged_list": [{"shop": x["shop_key"], "handle": x["handle"], "sku": x["sku"], "days": x["days"], "nudge_no": x.get("nudge_no")} for x in sent][:80],
        "failed_list": failed[:20],
        "new_ghost_list": [{"shop": x["shop_key"], "handle": x["handle"], "sku": x["sku"], "days": x["days"]} for x in new_ghosts][:80],
        "await_ship_list": [{"shop": x["shop_key"], "handle": x["handle"], "sku": x["sku"], "days": x["days"]} for x in plan["await_ship"]][:80],
        "sample_text": (sent[0].get("text") if sent and sent[0].get("text") else ""),
    }


# ---------------------------------------------------------------- Weekly SKU review
def compute_sku_summary(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in records:
        if r.get("outcome_code") == "CANCELLED":
            continue
        sk = str(r.get("shop_key") or "")
        groups.setdefault((sk, sku_label_of(r.get("product_title") or "", r.get("product_id") or "")), []).append(r)
    rows: list[dict[str, Any]] = []
    for (sk, sku), arr in groups.items():
        n = len(arr)
        shipped = [x for x in arr if str(x.get("sample_status") or "").upper() in ("SHIPPED", "CONTENT_PENDING", "COMPLETED")]
        due = [x for x in shipped if _days_since(str(x.get("approved_at_vn") or "")) >= NUDGE_FIRST_DAY]
        posted = [x for x in arr if _to_int(x.get("posted_videos_count")) > 0 or str(x.get("sample_status") or "").upper() == "COMPLETED"]
        posted_due = [x for x in due if x in posted]
        converting = [x for x in arr if _to_int(x.get("total_orders")) > 0]
        ghosts = [x for x in arr if x.get("outcome_code") == "GHOSTED_OVERDUE"]
        await_ship = [x for x in arr if str(x.get("sample_status") or "").upper() in ("AWAITING_SHIPMENT", "APPROVED_LOCAL")]
        cost_rmb = round(sum(_to_float(x.get("sample_cost_rmb"), 7.5) for x in arr), 1)
        orders = sum(_to_int(x.get("total_orders")) for x in arr)
        gmv = sum(_to_int(x.get("total_gmv_vnd")) for x in arr)
        ad_cost = sum(_to_int(x.get("ad_cost_vnd")) for x in arr)
        ad_gmv = sum(_to_int(x.get("ad_gmv_vnd")) for x in arr)
        ad_roi = round(ad_gmv / ad_cost, 2) if ad_cost > 0 else 0.0
        post_rate = round(len(posted_due) * 100.0 / len(due), 1) if due else None
        payback = round((gmv / FX_VND_PER_RMB) / cost_rmb, 2) if cost_rmb > 0 else 0.0

        if len(due) < 5:
            advice = "⏳ 样本不足（满7天的寄样<5人），继续观察"
        elif post_rate is not None and post_rate < 40:
            advice = "🚨 出片率<40%：收紧履约门槛 + 加强催片，暂缓加放样"
        elif len(posted) >= 5 and orders == 0:
            advice = "⚠️ 出片不出单：查价格/主图详情/视频拍法，先别加样"
        elif sk == "b_shop" and ad_cost >= 100_000 and ad_roi >= 3.0:
            advice = "✅ 投流ROI≥3：可加码放样 + 提预算"
        elif sk == "b_shop" and ad_cost >= 100_000 and ad_roi < 1.8:
            advice = "🛑 投流ROI<1.8：止损/换素材，暂停加样"
        elif orders > 0:
            advice = "👍 正向出单：维持当前放样节奏"
        else:
            advice = "👀 观察中"

        rows.append({
            "shop_key": sk,
            "shop_name": "B店" if sk == "b_shop" else "C店(0广告)",
            "sku": sku,
            "approved": n,
            "awaiting_ship": len(await_ship),
            "shipped": len(shipped),
            "due_7d": len(due),
            "posted": len(posted),
            "post_rate_pct": post_rate,
            "converting_creators": len(converting),
            "ghosted": len(ghosts),
            "orders": orders,
            "gmv_vnd": gmv,
            "ad_cost_vnd": ad_cost if sk == "b_shop" else 0,
            "ad_gmv_vnd": ad_gmv if sk == "b_shop" else 0,
            "ad_roi": ad_roi if sk == "b_shop" else 0.0,
            "sample_cost_rmb": cost_rmb,
            "payback_x": payback,
            "advice": advice,
        })
    rows.sort(key=lambda x: (x["shop_key"], -x["approved"]))
    return rows


def compute_week_cohorts(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group by approval ISO week so Boss sees whether each week's batch actually posts & sells."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in records:
        if r.get("outcome_code") == "CANCELLED":
            continue
        s = str(r.get("approved_at_vn") or "")[:10]
        try:
            d = datetime.strptime(s, "%Y-%m-%d").date()
            wk = f"{d.isocalendar()[0]}-W{d.isocalendar()[1]:02d}"
        except Exception:
            wk = "未知周"
        groups.setdefault((str(r.get("shop_key") or ""), wk), []).append(r)
    out = []
    for (sk, wk), arr in sorted(groups.items()):
        posted = sum(1 for x in arr if _to_int(x.get("posted_videos_count")) > 0 or str(x.get("sample_status") or "").upper() == "COMPLETED")
        out.append({
            "shop_key": sk, "week": wk, "approved": len(arr), "posted": posted,
            "post_rate_pct": round(posted * 100.0 / len(arr), 1) if arr else 0.0,
            "converting_creators": sum(1 for x in arr if _to_int(x.get("total_orders")) > 0),
            "orders": sum(_to_int(x.get("total_orders")) for x in arr),
            "gmv_vnd": sum(_to_int(x.get("total_gmv_vnd")) for x in arr),
            "ghosted": sum(1 for x in arr if x.get("outcome_code") == "GHOSTED_OVERDUE"),
        })
    return out


def build_weekly_review(refresh: bool = True) -> dict[str, Any]:
    import sample_outcome_tracker as sot

    if refresh:
        try:
            sot.refresh_outcomes(shop_scope="both", days=30, include_backfill=True)
        except Exception as exc:
            print(f"[WEEKLY] refresh_outcomes warn: {exc}", flush=True)
    ledger = sot.load_ledger()
    records = list((ledger.get("records") or {}).values())
    sku_rows = compute_sku_summary(records)
    week_rows = compute_week_cohorts(records)
    gb = load_ghost_blacklist()
    fl = _load_json(FOLLOWUP_LEDGER_PATH, {})
    rep = {
        "ok": True,
        "generated_at_vn": _now_vn(),
        "outcome_refreshed_at_vn": ledger.get("last_outcome_refresh_vn") or "",
        "sku_summary": sku_rows,
        "week_cohorts": week_rows,
        "score_bucket_summary": ledger.get("bucket_summary") or [],
        "v6_verdict_summary": ledger.get("vision_summary") or [],
        "ghost_count": {sk: len(v) for sk, v in (gb.get("shops") or {}).items()},
        "followup_last_run": fl.get("last_run") or {},
        "md_path": str(WEEKLY_MD),
        "xlsx_path": str(WEEKLY_XLSX),
    }
    _save_json(WEEKLY_JSON_PATH, rep)
    _export_weekly(rep)
    return rep


def _fmt_vnd(v: Any) -> str:
    return f"{_to_int(v):,}₫"


def _export_weekly(rep: dict[str, Any]) -> None:
    SHARED_DIR.mkdir(parents=True, exist_ok=True)
    L = [
        "# 📅 每周审样复盘（按 SKU · 以结果论）",
        "",
        f"> 生成：`{rep['generated_at_vn']}` ｜ 数据刷新：`{rep['outcome_refreshed_at_vn']}` ｜ 白嫖黑名单：B店 {rep['ghost_count'].get('b_shop', 0)} 人 / C店 {rep['ghost_count'].get('c_shop', 0)} 人 ｜ C店 0 广告触碰",
        "",
        "## 一、按 SKU 复盘（出片率 = 寄样满 7 天的人里已发视频的比例）",
        "| 店铺 | SKU | 放样 | 待发货 | 已发货 | 满7天 | 已出片 | 出片率 | 出单达人 | 总单 | GMV | B店投流ROI | 白嫖 | 样费回报 | 建议 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rep["sku_summary"]:
        pr = "--" if r["post_rate_pct"] is None else f"{r['post_rate_pct']}%"
        roi = f"{r['ad_roi']:.2f}" if r["shop_key"] == "b_shop" and r["ad_cost_vnd"] > 0 else "--"
        L.append(
            f"| {r['shop_name']} | {r['sku']} | {r['approved']} | {r['awaiting_ship']} | {r['shipped']} | {r['due_7d']} | {r['posted']} | {pr} | "
            f"{r['converting_creators']} | {r['orders']} | {_fmt_vnd(r['gmv_vnd'])} | {roi} | {r['ghosted']} | {r['payback_x']:.2f}x | {r['advice']} |"
        )
    L += ["", "## 二、按放样周次看（每周那批人后来发没发、卖没卖）",
          "| 店铺 | 放样周 | 放样 | 已出片 | 出片率 | 出单达人 | 总单 | GMV | 白嫖 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for w in rep["week_cohorts"]:
        L.append(f"| {'B店' if w['shop_key']=='b_shop' else 'C店'} | {w['week']} | {w['approved']} | {w['posted']} | {w['post_rate_pct']}% | {w['converting_creators']} | {w['orders']} | {_fmt_vnd(w['gmv_vnd'])} | {w['ghosted']} |")
    L += ["", "## 三、按审样 V6 结论看（验证打分标准）",
          "| V6 结论 | 放样 | 出片率 | 出单率 | 投流ROI | 总单 |", "|---|---:|---:|---:|---:|---:|"]
    for v in rep["v6_verdict_summary"]:
        L.append(f"| {v.get('group')} | {v.get('shipped_count')} | {v.get('post_rate_pct')}% | {v.get('convert_rate_pct')}% | {v.get('ad_roi')} | {v.get('total_orders')} |")
    fr = rep.get("followup_last_run") or {}
    if fr:
        L += ["", f"## 四、最近一次催片：{fr.get('ts_vn')} · 催片 {fr.get('nudged', 0)} 人 · 新拉黑 {fr.get('ghost_new_blacklisted', 0)} 人 · 审过超 2 天未发货 {fr.get('await_ship_over_2d', 0)} 人"]
    WEEKLY_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    try:
        import openpyxl  # type: ignore
        from openpyxl.styles import Font, PatternFill  # type: ignore

        wb = openpyxl.Workbook()
        fill = PatternFill("solid", fgColor="1E3A5F")
        font = Font(bold=True, color="FFFFFF")

        def _sheet(ws, header, rows):
            ws.append(header)
            for c in range(1, len(header) + 1):
                ws.cell(1, c).fill = fill
                ws.cell(1, c).font = font
            for r in rows:
                ws.append(r)
            ws.freeze_panes = "A2"
            for col in ws.columns:
                w = max(len(str(cell.value or "")) for cell in list(col)[:60])
                ws.column_dimensions[col[0].column_letter].width = min(48, max(10, w + 3))

        ws1 = wb.active
        ws1.title = "1_按SKU复盘"
        _sheet(ws1, ["店铺", "SKU", "放样", "待发货", "已发货", "满7天", "已出片", "出片率%", "出单达人", "总单", "GMV(₫)", "B店广告花费(₫)", "B店广告GMV(₫)", "B店投流ROI", "白嫖", "样费(¥)", "样费回报x", "建议"],
               [[r["shop_name"], r["sku"], r["approved"], r["awaiting_ship"], r["shipped"], r["due_7d"], r["posted"], r["post_rate_pct"], r["converting_creators"], r["orders"], r["gmv_vnd"], r["ad_cost_vnd"], r["ad_gmv_vnd"], r["ad_roi"], r["ghosted"], r["sample_cost_rmb"], r["payback_x"], r["advice"]] for r in rep["sku_summary"]])
        ws2 = wb.create_sheet("2_按放样周次")
        _sheet(ws2, ["店铺", "放样周", "放样", "已出片", "出片率%", "出单达人", "总单", "GMV(₫)", "白嫖"],
               [["B店" if w["shop_key"] == "b_shop" else "C店", w["week"], w["approved"], w["posted"], w["post_rate_pct"], w["converting_creators"], w["orders"], w["gmv_vnd"], w["ghosted"]] for w in rep["week_cohorts"]])
        ws3 = wb.create_sheet("3_按V6结论")
        _sheet(ws3, ["V6结论", "放样", "出片率%", "出单率%", "投流ROI", "总单"],
               [[v.get("group"), v.get("shipped_count"), v.get("post_rate_pct"), v.get("convert_rate_pct"), v.get("ad_roi"), v.get("total_orders")] for v in rep["v6_verdict_summary"]])
        gb = load_ghost_blacklist()
        ws4 = wb.create_sheet("4_白嫖黑名单")
        _sheet(ws4, ["店铺", "达人", "SKU", "未交片天数", "已催次数", "拉黑时间"],
               [["B店" if sk == "b_shop" else "C店", f"@{v.get('handle')}", v.get("sku"), v.get("days_no_video"), v.get("nudges_sent"), v.get("blacklisted_at_vn")] for sk, d in gb["shops"].items() for v in d.values()])
        wb.save(WEEKLY_XLSX)
    except Exception as exc:
        print(f"[WEEKLY] xlsx export warn: {exc}", flush=True)


def get_followup_panel() -> dict[str, Any]:
    """Lightweight payload for `:8788/sample-audit` 复盘 tab (no API calls)."""
    import sample_outcome_tracker as sot

    ledger = sot.load_ledger()
    records = list((ledger.get("records") or {}).values())
    fl = _load_json(FOLLOWUP_LEDGER_PATH, {"records": {}})
    plan = plan_followups(records, fl)
    gb = load_ghost_blacklist()
    return {
        "sku_summary": compute_sku_summary(records),
        "week_cohorts": compute_week_cohorts(records),
        "followup_last_run": fl.get("last_run") or {},
        "nudge_due": len(plan["nudge"]),
        "ghost_due": len(plan["ghost"]),
        "await_ship_over_2d": len(plan["await_ship"]),
        "await_ship_list": [{"shop": x["shop_key"], "handle": x["handle"], "sku": x["sku"], "days": x["days"]} for x in plan["await_ship"]][:60],
        "ghost_count": {sk: len(v) for sk, v in (gb.get("shops") or {}).items()},
        "ghost_list": [{"shop": sk, **v} for sk, d in gb["shops"].items() for v in d.values()][:80],
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="交片追踪 + 自动催片 + 白嫖黑名单 + 每周审样复盘")
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--weekly", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-refresh", action="store_true")
    ap.add_argument("--shop", choices=["b_shop", "c_shop", "both"], default="both")
    args = ap.parse_args()
    if args.daily:
        out = run_daily_followup(args.shop, dry_run=args.dry_run, refresh=not args.no_refresh)
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    if args.weekly:
        rep = build_weekly_review(refresh=not args.no_refresh)
        print(json.dumps({k: rep[k] for k in ("generated_at_vn", "outcome_refreshed_at_vn", "ghost_count", "md_path", "xlsx_path")}, ensure_ascii=False, indent=2), flush=True)
        print(WEEKLY_MD.read_text(encoding="utf-8"), flush=True)
