#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standalone Sample Intelligent Audit Engine V4 (`engine/sample_audit_v4.py`).

Boss Directive (2026-12-29 · Mode A Semi-Auto Rollout):
  - Per-sample cost is ~¥7.5 (goods + Binh Duong packing + VN shipping); prevent sample bleed while approving high-ROI MCN/KOC creators.
  - Solves desktop `tiktok.com` shoppable-video playback block permanently via TikTok Seller Affiliate official
    `marketplace/profile` (`profile_types=[1,2,3,5]`) -> caches signed playable MP4s & 4-frame visual strips locally for `:8788/sample-audit`.
  - 100-Point 5-Axis Rubric + L0 Hard Red-Flag Vetoes:
      ① Pure Short-Video Sales (`video_gmv`, units, `ec_video_gpm`, excluding livestream inflation): 30 pts
      ② Video Visual Quality & MCN DNA (`qualSc`, official MCN, real-shot vs screen-recording strip analysis): 30 pts
      ③ Fulfillment Credit & 30d Shoppable Output (`fulfillment_rate`, `fulSc`, `ec_video_publish_cnt_30d`): 20 pts
      ④ Requested SKU <-> Historical Product Category Fit (`video_products[]`): 10 pts
      ⑤ Viral Reach & MCN Matrix Boost: 10 pts
  - Mode A Hard Lock: `auto_approve_enabled=False` by default; real Seller Center Approve/Reject ONLY executes when
    Boss explicitly submits `confirmed_by_boss=True` from `:8788/sample-audit`.
  - L0 C-Shop Guard: Strictly ZERO Ad Account URLs touched (`assert_safe_url`).
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
WORKFLOWS_DIR = ROOT / "workflows"
if str(WORKFLOWS_DIR) not in sys.path:
    sys.path.insert(0, str(WORKFLOWS_DIR))

VN_TZ = timezone(timedelta(hours=7))
B_SHOP_ID = "7494953502464379278"
C_SHOP_ID = "7495154641057121753"

CONFIG_PATH = CFG / "sample_audit_v4_config.json"
SNAPSHOT_PATH = CFG / "sample_audit_v4_snapshot.json"
DECISIONS_LOG_PATH = CFG / "sample_audit_v4_decisions_log.json"
VISION_REVIEWS_PATH = CFG / "sample_audit_vision_reviews.json"
MEDIA_ROOT = CFG / "sample_audit_v4_media"
SHARED_VIDEO_CACHE_PATH = MEDIA_ROOT / "_shared_creator_videos.json"
USD_TO_VND = 25500.0

_LOCK = threading.Lock()
_SYNC_STATE: dict[str, Any] = {
    "running": False,
    "shop": "",
    "progress": 0,
    "total": 0,
    "message": "待命",
    "started_at_vn": "",
    "finished_at_vn": "",
    "last_error": "",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "version": "4.3.0",
    "mode": "mode_a_semi_auto_boss_confirm",
    "auto_approve_enabled": False,
    "green_threshold": 65,  # 兼容旧字段（默认同步 B 店绿灯线 65）
    "b_green_threshold": 65,  # B店 GMV Max 投流放大模式：V6能卖货 + 履约≥85% + ≥65分
    "b_strong_green_threshold": 60,  # B店 V6强实证(CAN_SELL_STRONG) 放宽到 ≥60分
    "b_min_fulfillment_pct": 85.0,
    "c_green_threshold": 70,  # C店 0广告纯自然流模式：V6能卖货 + 履约≥90% + 有自然流 + ≥70分
    "c_min_fulfillment_pct": 90.0,
    "c_require_organic_proof": True,
    "red_threshold": 58,  # 实证干晃包装最高57分，红灯线58精准隔离全部干晃/录屏废片
    "unit_sample_cost_rmb": 7.5,
    "daily_cap_per_shop": 15,
    "max_videos_per_creator": 2,
    "fulfillment_redline_pct": 70.0,
    "v6_audit_provider": "api_first",  # "api_first" (当前先用API·省8倍9帧+429自动转方案A兜底) | "agent_only" (方案A纯套餐0额外API费)
    "updated_at_vn": "",
}

# Category semantic dictionary mapping our active SKU titles -> matching Vietnamese product/category terms
SKU_CATEGORY_KEYWORDS: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (
        ("canxi", "tẩy kính", "nhà tắm", "mút đánh bóng", "魔力擦", "01b", "1739046218178463118", "1739317132773983705"),
        ("lau kính", "tẩy", "vệ sinh", "nhà tắm", "nhà bếp", "gia dụng", "dọn", "bồn", "vòi", "chùi", "rửa", "cọ", "khăn lau", "home", "家居"),
    ),
    (
        ("tẩy lông", "đá tẩy", "nano", "脱毛", "n8", "1739227277968115086", "1739316723105105369"),
        ("tẩy lông", "triệt lông", "body", "dưỡng thể", "skincare", "làm đẹp", "chăm sóc da", "sữa tắm", "kem", "mỹ phẩm", "beauty", "美妆"),
    ),
    (
        ("lược", "tạo phồng", "chân tóc", "魔力梳", "06", "1739046694427854222", "1739317249046185433"),
        ("lược", "tóc", "gội", "xả", "uốn", "máy sấy", "làm đẹp", "phụ kiện tóc", "kẹp tóc", "hair", "beauty", "美妆"),
    ),
    (
        ("mút", "da pu", "thoa kem", "body", "涂抹扑", "04", "1739046736000812430", "1739317419875796441"),
        ("kem body", "dưỡng thể", "thoa kem", "chống nắng", "nâng tone", "mút", "skincare", "son", "mỹ phẩm", "tắm trắng", "làm đẹp", "beauty", "美妆"),
    ),
    (
        ("cọ khe", "bàn chải", "ron gạch", "缝隙刷", "14", "1739046797641680270", "1739317084282324441"),
        ("cọ", "bàn chải", "vệ sinh", "dọn", "nhà bếp", "nhà tắm", "tẩy", "lau", "gia dụng", "home", "家居", "bếp"),
    ),
    (
        ("dao bào", "gọt vỏ", "chữ y", "削皮刀", "07", "1739412889486132622", "1739317285828134361"),
        ("bếp", "nấu ăn", "dao", "gọt", "bào", "rau củ", "trái cây", "đồ bếp", "gia dụng", "thực phẩm", "kitchen", "厨具", "家居"),
    ),
    (
        ("giá đỡ laptop", "laptop", "支架", "1738967337902704014"),
        ("laptop", "máy tính", "bàn làm việc", "phụ kiện", "công nghệ", "điện tử", "gia dụng", "3c", "家居", "手机"),
    ),
    (
        ("khăn", "rửa bát", "rửa chén", "洗碗布", "1738679748299097486"),
        ("khăn", "rửa chén", "rửa bát", "nhà bếp", "lau bếp", "vệ sinh", "gia dụng", "家居", "厨具"),
    ),
    (
        ("rửa mặt", "bọt biển", "洗脸扑", "1738967422904927630"),
        ("rửa mặt", "skincare", "mỹ phẩm", "làm đẹp", "sữa rửa mặt", "chăm sóc da", "beauty", "美妆"),
    ),
    (
        ("tỉa lông mày", "dao tỉa", "修眉刀", "1738703397814371726"),
        ("lông mày", "makeup", "trang điểm", "son", "mỹ phẩm", "làm đẹp", "beauty", "美妆"),
    ),
]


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
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(payload, encoding="utf-8")
    last_exc: Exception | None = None
    try:
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                return
            except PermissionError as exc:
                last_exc = exc
                time.sleep(0.08 * (attempt + 1))
            except OSError as exc:
                last_exc = exc
                time.sleep(0.08 * (attempt + 1))
        if last_exc is not None:
            raise last_exc
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except Exception:
                pass


def load_config() -> dict[str, Any]:
    raw = _load_json(CONFIG_PATH, {}) or {}
    cfg = dict(DEFAULT_CONFIG)
    cfg.update({k: v for k, v in raw.items() if k in DEFAULT_CONFIG})
    # Phase A hard safety lock: keep auto_approve_enabled strictly False unless Boss explicitly flips in future Phase B
    b_th = max(55, min(95, int(cfg.get("b_green_threshold") or DEFAULT_CONFIG["b_green_threshold"])))
    c_th = max(55, min(95, int(cfg.get("c_green_threshold") or DEFAULT_CONFIG["c_green_threshold"])))
    b_st = max(50, min(b_th, int(cfg.get("b_strong_green_threshold") or DEFAULT_CONFIG["b_strong_green_threshold"])))
    cfg["b_green_threshold"] = b_th
    cfg["b_strong_green_threshold"] = b_st
    cfg["c_green_threshold"] = c_th
    cfg["b_min_fulfillment_pct"] = max(70.0, min(100.0, float(cfg.get("b_min_fulfillment_pct") or 85.0)))
    cfg["c_min_fulfillment_pct"] = max(70.0, min(100.0, float(cfg.get("c_min_fulfillment_pct") or 90.0)))
    cfg["c_require_organic_proof"] = bool(cfg.get("c_require_organic_proof", True))
    cfg["green_threshold"] = max(55, min(95, int(cfg.get("green_threshold") or b_th)))
    cfg["red_threshold"] = max(30, min(min(b_th, c_th) - 2, int(cfg.get("red_threshold") or 58)))
    cfg["unit_sample_cost_rmb"] = float(cfg.get("unit_sample_cost_rmb") or 7.5)
    cfg["daily_cap_per_shop"] = max(1, min(100, int(cfg.get("daily_cap_per_shop") or 15)))
    prov = str(cfg.get("v6_audit_provider") or "api_first").strip().lower()
    cfg["v6_audit_provider"] = prov if prov in ("api_first", "agent_only") else "api_first"
    return cfg


def save_config(patch: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        cfg = load_config()
        target_shop = str(patch.get("shop") or "").strip().lower()
        for k in (
            "green_threshold",
            "b_green_threshold",
            "b_strong_green_threshold",
            "b_min_fulfillment_pct",
            "c_green_threshold",
            "c_min_fulfillment_pct",
            "c_require_organic_proof",
            "red_threshold",
            "unit_sample_cost_rmb",
            "daily_cap_per_shop",
            "max_videos_per_creator",
            "v6_audit_provider",
        ):
            if k in patch and patch[k] is not None:
                cfg[k] = patch[k]
        # Per-shop slider sync: when UI sends `shop` + `green_threshold`, update that shop's dedicated tier threshold!
        if "green_threshold" in patch and patch["green_threshold"] is not None:
            if target_shop == "c_shop" and "c_green_threshold" not in patch:
                cfg["c_green_threshold"] = patch["green_threshold"]
            elif target_shop == "b_shop" and "b_green_threshold" not in patch:
                cfg["b_green_threshold"] = patch["green_threshold"]
        # Mode A safety: never allow auto_approve_enabled=True unless explicitly requested in Phase B
        if patch.get("mode") == "mode_a_semi_auto_boss_confirm":
            cfg["auto_approve_enabled"] = False
        prov = str(cfg.get("v6_audit_provider") or "api_first").strip().lower()
        cfg["v6_audit_provider"] = prov if prov in ("api_first", "agent_only") else "api_first"
        cfg["b_green_threshold"] = max(55, min(95, int(cfg.get("b_green_threshold") or 65)))
        cfg["b_strong_green_threshold"] = max(50, min(cfg["b_green_threshold"], int(cfg.get("b_strong_green_threshold") or 60)))
        cfg["c_green_threshold"] = max(55, min(95, int(cfg.get("c_green_threshold") or 70)))
        cfg["b_min_fulfillment_pct"] = max(70.0, min(100.0, float(cfg.get("b_min_fulfillment_pct") or 85.0)))
        cfg["c_min_fulfillment_pct"] = max(70.0, min(100.0, float(cfg.get("c_min_fulfillment_pct") or 90.0)))
        cfg["c_require_organic_proof"] = bool(cfg.get("c_require_organic_proof", True))
        cfg["green_threshold"] = cfg["b_green_threshold"]
        cfg["red_threshold"] = max(30, min(min(cfg["b_green_threshold"], cfg["c_green_threshold"]) - 2, int(cfg.get("red_threshold") or 58)))
        cfg["updated_at_vn"] = _now_vn()
        _save_json(CONFIG_PATH, cfg)
        # Re-score cached snapshots immediately with the updated thresholds!
        snap = _load_json(SNAPSHOT_PATH, {}) or {}
        if isinstance(snap.get("shops"), dict):
            for sid, srec in snap["shops"].items():
                if isinstance(srec, dict) and isinstance(srec.get("applicants"), list):
                    srec["applicants"] = [score_applicant_v4(a, cfg) for a in srec["applicants"]]
                    srec["applicants"].sort(key=lambda x: (-int(x["tier"] == "GREEN_PASS"), -int(x["tier"] == "YELLOW_REVIEW"), -x["total_score"]))
                    srec["summary"] = _summarize_applicants(srec["applicants"], cfg, sid)
            _save_json(SNAPSHOT_PATH, snap)
        return cfg


def _gv(p: dict[str, Any], key: str) -> Any:
    v = p.get(key)
    if isinstance(v, dict):
        if "value" in v:
            return v.get("value")
        # TikTok returns `{"is_authorized": true, "status": 0}` with NO `value` key when blank/unreported!
        if "is_authorized" in v or "status" in v:
            return None
    return v


def _to_int(val: Any, fallback: Any = 0) -> int:
    for cand in (val, fallback):
        if cand is None or isinstance(cand, (dict, list, bool)):
            continue
        if isinstance(cand, (int, float)):
            return int(round(float(cand)))
        s = str(cand).strip()
        if not s or s == "-":
            continue
        try:
            return int(round(float(s)))
        except Exception:
            dig = re.sub(r"[^\d]", "", s)
            if dig:
                return int(dig)
    return 0


def _parse_money_vnd(val: Any) -> int:
    if val is None:
        return 0
    if isinstance(val, dict):
        val = val.get("value") or val.get("minimal") or val.get("amount") or 0
    if isinstance(val, (int, float)):
        return int(round(float(val)))
    s = str(val).strip()
    if not s or "未" in s or s == "-":
        return 0
    try:
        return int(round(float(s)))
    except Exception:
        pass
    m = re.search(r"([\d.,]+)\s*(Tr|tr|M|m|K|k|万)", s)
    if m:
        num = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u in ("Tr", "tr", "M", "m"):
            return int(round(num * 1_000_000))
        if u in ("K", "k"):
            return int(round(num * 1_000))
        if u == "万":
            return int(round(num * 10_000))
    dig = re.sub(r"[^\d]", "", s)
    return int(dig) if dig else 0


def _parse_fulfillment_pct(raw_list_val: Any, raw_profile_val: Any = None) -> float | None:
    # From profile API: `sample_fulfillment_rate` is integer basis points like 9629 (=96.29%), 10000 (=100%), or None
    if raw_profile_val is not None:
        try:
            f = float(raw_profile_val)
            if f > 100.0:
                return round(f / 100.0, 2)
            if f > 0:
                return round(f, 2)
        except Exception:
            pass
    if raw_list_val is not None and "%" in str(raw_list_val):
        m = re.search(r"([\d.]+)", str(raw_list_val))
        if m:
            return round(float(m.group(1)), 2)
    return None


def analyze_strip_visual_dna(strip_path: Path) -> dict[str, Any]:
    """Deterministic zero-GPU visual analyzer on a 4-frame horizontal JPEG strip (`4x1`).
    Detects:
      1) TikTok Shop / Shopee flash-sale UI screen-recording spam (orange-red flash banner + white bottom card + low frame motion)
      2) Dark / chaotic low-effort bedroom unboxing (low brightness or static blurry frames)
      3) Clean real-shot / studio product demo DNA (good lighting, natural color, real inter-frame motion, 0 UI banner)
    """
    if not strip_path.exists():
        return {"ok": False, "visual_tag": "NO_MEDIA", "is_screen_recording": False, "is_dark_low_effort": False}
    try:
        im = Image.open(strip_path).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        h, w, _ = arr.shape
        if w < 160 or h < 60:
            return {"ok": False, "visual_tag": "TOO_SMALL", "is_screen_recording": False, "is_dark_low_effort": False}
        fw = w // 4
        frames = [arr[:, i * fw : (i + 1) * fw, :] for i in range(4)]

        # 1) Measure orange-red TikTok Shop flash-sale banner ratio in bottom 45% (typical #ee4d2d / #fe2c55 / #f54328)
        orange_ratios = []
        white_card_ratios = []
        brightness_vals = []
        for f in frames:
            r, g, b = f[:, :, 0], f[:, :, 1], f[:, :, 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            brightness_vals.append(float(np.mean(lum)))

            mid_bot = f[int(h * 0.45) : int(h * 0.85), :, :]
            mr, mg, mb = mid_bot[:, :, 0], mid_bot[:, :, 1], mid_bot[:, :, 2]
            orange_mask = (mr > 175) & (mg < 115) & (mb < 95) & ((mr - mg) > 70)
            orange_ratios.append(float(np.mean(orange_mask)))

            bot = f[int(h * 0.62) :, :, :]
            br, bg, bb = bot[:, :, 0], bot[:, :, 1], bot[:, :, 2]
            white_mask = (br > 205) & (bg > 200) & (bb > 200) & (np.abs(br - bg) < 25) & (np.abs(bg - bb) < 25)
            white_card_ratios.append(float(np.mean(white_mask)))

        # 2) Inter-frame visual motion across the 4 frames (static UI / slideshow has very low diff!)
        diffs = [float(np.mean(np.abs(frames[i + 1] - frames[i]))) for i in range(3)]
        top_diffs = [float(np.mean(np.abs(frames[i + 1][: int(h * 0.5), :, :] - frames[i][: int(h * 0.5), :, :]))) for i in range(3)]
        avg_diff = sum(diffs) / len(diffs)
        avg_top_diff = sum(top_diffs) / len(top_diffs)
        avg_orange = sum(orange_ratios) / len(orange_ratios)
        avg_white_bot = sum(white_card_ratios) / len(white_card_ratios)
        avg_bright = sum(brightness_vals) / len(brightness_vals)

        # Screen-recording TikTok Shop page signature:
        # Either strong orange flash-sale strip (>=4.5%) + white product card (>=14%) in bottom half,
        # OR persistent orange strip across >=3 of 4 frames (>=5%) + very low top-half motion (<22)!
        orange_frames = sum(1 for x in orange_ratios if x >= 0.035)
        is_screen_rec = bool(
            (avg_orange >= 0.04 and avg_white_bot >= 0.14)
            or (orange_frames >= 3 and avg_orange >= 0.045 and avg_top_diff < 26.0)
            or (avg_white_bot >= 0.38 and avg_diff < 14.0)
        )
        is_static_slideshow = bool((not is_screen_rec) and avg_diff < 9.5)
        is_dark_low_effort = bool((not is_screen_rec) and avg_bright < 78.0)

        if is_screen_rec:
            tag = "SCREEN_RECORD_UI"
            label = "疑似录屏秒杀/商品页(无实物)"
        elif is_static_slideshow:
            tag = "STATIC_SLIDESHOW"
            label = "静态图文/几乎无画面变化"
        elif is_dark_low_effort:
            tag = "DARK_LOW_EFFORT"
            label = "光线昏暗/敷衍开箱感强"
        elif avg_bright >= 95.0 and avg_diff >= 18.0:
            tag = "REAL_SHOT_CLEAN"
            label = "明亮清晰真手/实物动态实拍"
        else:
            tag = "REAL_SHOT_NORMAL"
            label = "普通居家实物拍摄"

        return {
            "ok": True,
            "visual_tag": tag,
            "visual_label": label,
            "is_screen_recording": is_screen_rec,
            "is_static_slideshow": is_static_slideshow,
            "is_dark_low_effort": is_dark_low_effort,
            "metrics": {
                "avg_brightness": round(avg_bright, 1),
                "avg_motion_diff": round(avg_diff, 1),
                "avg_top_diff": round(avg_top_diff, 1),
                "orange_banner_pct": round(avg_orange * 100, 2),
                "white_bottom_card_pct": round(avg_white_bot * 100, 2),
            },
        }
    except Exception as exc:
        return {"ok": False, "visual_tag": "ANALYZE_ERR", "error": str(exc)[:120], "is_screen_recording": False, "is_dark_low_effort": False}


def _match_category_fit(requested_text: str, video_products: list[str], creator_categories: list[str]) -> tuple[int, str]:
    req_low = (requested_text or "").lower()
    prod_blob = " | ".join(video_products).lower()
    cat_blob = " | ".join(creator_categories).lower()
    combined = prod_blob + " | " + cat_blob

    matched_bucket = None
    for req_kws, target_kws in SKU_CATEGORY_KEYWORDS:
        if any(rk in req_low for rk in req_kws):
            matched_bucket = target_kws
            break
    if not matched_bucket:
        return 6, "通用家居/美妆匹配"

    prod_hits = [k for k in matched_bucket if k in prod_blob]
    cat_hits = [k for k in matched_bucket if k in cat_blob]
    if prod_hits:
        return 10, f"历史带货商品精准命中（{', '.join(prod_hits[:3])}）"
    if cat_hits:
        return 7, f"达人主营类目相符（{', '.join(cat_hits[:2])}）"
    if any(k in combined for k in ("家居", "美妆", "厨具", "个护", "home", "beauty", "gia dụng", "làm đẹp")):
        return 5, "大类相近（泛家居/泛美妆）"
    return 2, "历史作品与申请品跨类目较大"


def score_applicant_v4(item: dict[str, Any], cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """V4.1 Rubric — Boss Directive (2026-12-29): '短视频质量拉到 50 分，短视频才是第一生产力；含录屏直接不通过！'
      ① 短视频质量 & MCN实拍基因 (`d1_video_quality`): 50 分 (第一生产力！含任意 1 条录屏直接 0 分 + L0 一票否决)
      ② 纯短视频带货转化 (`d2_video_sales`):          25 分 (只看纯 video_gmv + 件数 + ec_video_gpm，剔除直播虚高)
      ③ 履约信用 (`d3_fulfillment`):                   15 分 (<80% 照样 L0 一票否决)
      ④ 类目咬合 & 实拍流量 (`d4_fit_traffic`):        10 分 (录屏视频播放量绝不计入流量分!)
    """
    c = cfg or load_config()
    shop_k = str(item.get("shop_key") or "b_shop").strip().lower()
    is_c_shop = (shop_k == "c_shop")
    b_green_th = int(c.get("b_green_threshold") or c.get("green_threshold") or 65)
    b_strong_th = int(c.get("b_strong_green_threshold") or 60)
    b_min_ful = float(c.get("b_min_fulfillment_pct") or 85.0)
    c_green_th = int(c.get("c_green_threshold") or 70)
    c_min_ful = float(c.get("c_min_fulfillment_pct") or 90.0)
    c_req_organic = bool(c.get("c_require_organic_proof", True))
    red_th = int(c.get("red_threshold") or 58)

    total_gmv = int(item.get("total_gmv_vnd") or 0)
    video_gmv = int(item.get("video_gmv_vnd") or 0)
    live_gmv = int(item.get("live_gmv_vnd") or 0)
    if video_gmv == 0 and live_gmv == 0 and total_gmv > 0:
        video_gmv = int(total_gmv * 0.7)
    units = int(item.get("units_sold") or 0)
    ec_gpm = int(item.get("ec_video_gpm_vnd") or 0)
    ful_pct = item.get("fulfillment_rate_pct")
    if ful_pct is not None:
        ful_pct = float(ful_pct)
    sample_sc = int(item.get("sample_credit_total_score") or item.get("sample_score") or 0)
    qual_sc = int(item.get("sample_credit_content_quality_score") or 0)
    ful_sc = int(item.get("sample_credit_fulfillment_score") or 0)
    ec_pub_30d = int(item.get("ec_video_publish_cnt_30d") or 0)
    ec_med_vw = int(item.get("ec_video_med_view_cnt") or item.get("avg_views") or 0)
    mcn_name = str(item.get("mcn_name") or "").strip()
    videos = list(item.get("videos") or [])
    deep_audited = bool(item.get("deep_audited") or videos)

    # Inspect visual audit results + V5 Category Viral-DNA metrics across cached videos (ZERO credit for screen-recorded videos!)
    screen_rec_cnt = 0
    static_cnt = 0
    dark_cnt = 0
    real_clean_cnt = 0
    real_any_cnt = 0
    golden_dur_cnt = 0
    max_real_play = 0
    v5_dna_scores: list[int] = []
    v5_dna_scores: list[int] = []
    v5_best_tags: list[str] = []
    v6_audits: list[dict[str, Any]] = []
    promoted_products: list[str] = []
    for v in videos:
        for pn in (v.get("products") or []):
            if pn:
                promoted_products.append(str(pn))
        va = v.get("visual_audit") or {}
        v5d = v.get("v5_dna") or {}
        v6a = v.get("v6_audit") or {}
        dur_s = float(v.get("duration_s") or 0)
        v6_ok = isinstance(v6a, dict) and bool(v6a.get("ok"))
        v6_is_sr = bool((v6a.get("traps") or {}).get("is_screen_recording_or_slideshow")) if v6_ok else False
        if v6_ok:
            v6_audits.append(v6a)
        # V6 full-video semantic judgment supersedes legacy RGB orange+white color heuristic (fixes red sauce / pink foam false positives!)
        is_sr_vid = v6_is_sr if v6_ok else bool(va.get("is_screen_recording") or v5d.get("is_screen_recording"))
        if is_sr_vid:
            screen_rec_cnt += 1
            continue  # NEVER count screen-recording views or duration!
        if isinstance(v5d, dict) and v5d.get("v5_video_dna_50") is not None:
            sc50 = int(v5d.get("v5_video_dna_50") or 0)
            v5_dna_scores.append(sc50)
            if sc50 >= max(v5_dna_scores):
                v5_best_tags = list(v5d.get("tags") or [])
        max_real_play = max(max_real_play, int(v.get("play_cnt") or 0))
        if 12.0 <= dur_s <= 48.0:
            golden_dur_cnt += 1
        if va.get("is_static_slideshow"):
            static_cnt += 1
        elif va.get("is_dark_low_effort"):
            dark_cnt += 1
            real_any_cnt += 1
        elif va.get("visual_tag") == "REAL_SHOT_CLEAN":
            real_clean_cnt += 1
            real_any_cnt += 1
        elif va.get("ok"):
            real_any_cnt += 1

    # Aggregate V6 Full-Video Semantic Sellability across all audited videos for this creator
    _v6_rank = {"CAN_SELL_STRONG": 4, "CAN_SELL_OK": 3, "WEAK_BOX_WAVER": 2, "CANNOT_SELL_TRAP": 1}
    v6_audited = bool(v6_audits)
    v6_best_obj = max(
        v6_audits,
        key=lambda x: (_v6_rank.get(str(x.get("sellability_verdict") or ""), 0), int(x.get("v6_video_score_50") or 0)),
    ) if v6_audits else None
    v6_best_verdict = str((v6_best_obj or {}).get("sellability_verdict") or "")
    v6_has_selling_vid = any(str(x.get("sellability_verdict") or "") in ("CAN_SELL_STRONG", "CAN_SELL_OK") for x in v6_audits)
    v6_all_trap_vids = bool(v6_audits) and all(str(x.get("sellability_verdict") or "") == "CANNOT_SELL_TRAP" for x in v6_audits)
    v6_any_proof = any(bool((x.get("gates") or {}).get("physical_proof_action")) for x in v6_audits)
    v6_any_opened = any(bool((x.get("gates") or {}).get("opened_real_product")) for x in v6_audits)
    v6_any_ai_tts = any(bool((x.get("traps") or {}).get("is_ai_tts_voice")) for x in v6_audits)

    live_share_pct = round(100.0 * live_gmv / max(1, total_gmv), 1) if total_gmv > 0 else 0.0
    is_live_skewed = bool(total_gmv >= 5_000_000 and live_share_pct >= 65.0 and video_gmv < 10_000_000)

    # ---------------- AXIS 1: 短视频带货实证质量 (50 分 · 第一生产力 · V6全片语义主导!) ----------------
    d1_qual = 0
    if screen_rec_cnt >= 1:
        # Boss Iron Law: ZERO tolerance for screen-recording flash-sale posts!
        d1_qual = 0
    elif v6_audits:
        # V6 Full-Video Semantic Sellability Engine (watches 00:00->100% video + full audio track!)
        v6_scores = [int(x.get("v6_video_score_50") or 0) for x in v6_audits]
        v6_best_sc = max(v6_scores)
        v6_avg_sc = sum(v6_scores) / len(v6_scores)
        d1_qual = int(round(0.70 * v6_best_sc + 0.30 * v6_avg_sc))
        # Small MCN/studio tie-breaker (+2 max) ONLY for verified selling creators (NEVER inflates box-wavers!)
        if v6_has_selling_vid and (mcn_name or qual_sc >= 86 or ec_pub_30d >= 80):
            d1_qual = min(50, d1_qual + 2)
        # Ironclad creator-level caps: NEVER let a non-selling creator sneak into high d1!
        if v6_all_trap_vids:
            d1_qual = min(d1_qual, 8)
        elif not v6_has_selling_vid:
            d1_qual = min(d1_qual, v6_best_sc)
    elif videos:
        # Fallback before V6 full-video audit runs (V5 FFmpeg/CV + Whisper + legacy 4-frame review)
        if real_clean_cnt >= 2:
            d1_qual += 22
        elif real_clean_cnt == 1 and dark_cnt == 0 and static_cnt == 0:
            d1_qual += 19
        elif real_any_cnt >= 1 and dark_cnt == 0 and static_cnt == 0:
            d1_qual += 14
        elif dark_cnt >= 1:
            d1_qual += 4
        else:
            d1_qual += 6
        if qual_sc >= 86:
            d1_qual += 14
        elif qual_sc >= 80:
            d1_qual += 11
        elif qual_sc >= 74:
            d1_qual += 7
        elif qual_sc > 0:
            d1_qual += 3
        else:
            d1_qual += 6
        if mcn_name:
            d1_qual += 6
        elif ec_pub_30d >= 100:
            d1_qual += 6
        elif ec_pub_30d >= 40:
            d1_qual += 4
        elif ec_pub_30d >= 15:
            d1_qual += 2
        if ec_pub_30d >= 150:
            d1_qual += 4
        elif ec_pub_30d >= 50:
            d1_qual += 3
        elif ec_pub_30d >= 15:
            d1_qual += 2
        if golden_dur_cnt >= 1:
            d1_qual += 4
        if v5_dna_scores:
            v5_best = max(v5_dna_scores)
            d1_qual = int(round(0.70 * v5_best + 0.30 * d1_qual))
        va_verdict = str(item.get("v5_vision_agent_verdict") or "").upper()
        if va_verdict == "APPROVE_STRONG":
            d1_qual = min(50, d1_qual + 4)
        elif va_verdict == "REJECT_TRAP":
            d1_qual = min(d1_qual, 12)
    else:
        # Stage-1 pre-screen (before video download): conservative cap at 26/50 so uninspected creators stay YELLOW until watched!
        if sample_sc >= 82:
            d1_qual = 26
        elif sample_sc >= 75:
            d1_qual = 22
        elif sample_sc >= 68:
            d1_qual = 18
        else:
            d1_qual = 10
    d1_qual = min(50, d1_qual)

    # ---------------- AXIS 2: 纯短视频带货转化力 (25 分 · 严防直播虚高 · 不冤杀GMV未授权高单量KOC!) ----------------
    # When TikTok hides 30d GMV ('未授权', total_gmv=0) but units_sold is high (e.g. 266-789 units!),
    # score fairly from units_sold so high-volume KOCs are NEVER penalized for privacy settings!
    gmv_pts = 0
    if video_gmv >= 15_000_000:
        gmv_pts = 15
    elif video_gmv >= 10_000_000:
        gmv_pts = 13
    elif video_gmv >= 5_000_000:
        gmv_pts = 10
    elif video_gmv >= 2_000_000:
        gmv_pts = 7
    elif video_gmv > 0:
        gmv_pts = 4

    units_pts_equiv = 0
    if units >= 300:
        units_pts_equiv = 15
    elif units >= 150:
        units_pts_equiv = 13
    elif units >= 80:
        units_pts_equiv = 10
    elif units >= 40:
        units_pts_equiv = 8
    elif units >= 15:
        units_pts_equiv = 5
    elif units >= 1:
        units_pts_equiv = 2

    # If GMV is un-authorized (0) while units > 0, use unit-equivalent strength cleanly!
    core_sales_pts = max(gmv_pts, units_pts_equiv) if total_gmv == 0 else gmv_pts
    units_bonus = 5 if units >= 200 else (4 if units >= 100 else (3 if units >= 40 else (1 if units >= 10 else 0)))
    gpm_bonus = 5 if ec_gpm >= 180_000 else (4 if ec_gpm >= 100_000 else (2 if ec_gpm >= 40_000 else (2 if (total_gmv == 0 and units >= 100) else 0)))
    d2_sales = core_sales_pts + units_bonus + gpm_bonus
    if is_live_skewed:
        d2_sales = min(d2_sales, 14)
    d2_sales = min(25, d2_sales)

    # ---------------- AXIS 3: 履约信用 (15 分) ----------------
    ful_redline = float(c.get("fulfillment_redline_pct") or 70.0)
    d3_ful = 0
    if ful_pct is not None:
        if ful_pct >= 95.0:
            d3_ful = 15
        elif ful_pct >= 88.0:
            d3_ful = 13
        elif ful_pct >= 78.0:
            d3_ful = 10
        elif ful_pct >= ful_redline:
            d3_ful = 7
        else:
            d3_ful = 1
    else:
        if ful_sc >= 80:
            d3_ful = 12
        elif ful_sc >= 65 or sample_sc >= 80:
            d3_ful = 10
        else:
            d3_ful = 4

    # ---------------- AXIS 4: 类目咬合 & 纯实拍流量 (10 分) ----------------
    req_title = str(item.get("requested_product_title") or "") + " " + str(item.get("requested_product_id") or "")
    fit_raw, fit_reason = _match_category_fit(req_title, promoted_products, list(item.get("categories") or []))
    d4_fit = min(5, int(round(fit_raw / 2.0)))
    d4_trf = 0
    if max_real_play >= 10_000:
        d4_trf += 3
    elif max_real_play >= 1_000:
        d4_trf += 2
    elif max_real_play >= 300:
        d4_trf += 1
    elif not videos and ec_med_vw >= 100:
        d4_trf += 2
    if ec_med_vw >= 100:
        d4_trf += 2
    elif ec_med_vw >= 40:
        d4_trf += 1
    d4_comb = min(10, d4_fit + d4_trf)

    total_score = int(d1_qual + d2_sales + d3_ful + d4_comb)

    # ---------------- L0 HARD RED-FLAG VETO GATES (ONLY TRUE FREELOADERS & SCREEN-RECORDERS!) ----------------
    red_flags: list[str] = []
    warnings: list[str] = []

    if screen_rec_cnt >= 1:
        red_flags.append(f"命中录屏红线（检出 {screen_rec_cnt} 条秒杀/商品页录屏视频，按第一生产力铁律严禁放行！）")

    # Boss 2027-01-02: 寄样 14 天未交片的白嫖达人进黑名单 -> 永久红灯，不再放样
    try:
        import sample_followup_engine as _sfe
        _ghost = _sfe.is_ghost_creator(shop_k, str(item.get("handle") or ""))
    except Exception:
        _ghost = None
    if _ghost:
        red_flags.append(f"👻 白嫖黑名单：{_ghost.get('reason') or '历史寄样超14天未交片'}（{str(_ghost.get('blacklisted_at_vn') or '')[:10]} 拉黑），不再放样")

    if v6_audited:
        if v6_all_trap_vids:
            red_flags.append(
                f"🚫 V6全片审片一票否决：全部代表作均命中不能卖货硬伤（{(v6_best_obj or {}).get('one_line_verdict_zh') or '录屏/直播切片/无实物'}），严禁发样！"
            )
        elif not v6_has_selling_vid:
            miss_txt = str((v6_best_obj or {}).get("missing_proof_zh") or (v6_best_obj or {}).get("one_line_verdict_zh") or "无物理实证动作")
            ai_tag = " + 检出AI机械配音" if v6_any_ai_tts else ""
            warnings.append(
                f"⚠️ V6全片审片预警：仅干晃包装/缺物理实证{ai_tag}（{miss_txt}），已按1,209条铁律锁死低分，严禁进绿灯！"
            )
    elif str(item.get("v5_vision_agent_verdict") or "").upper() == "REJECT_TRAP":
        red_flags.append(f"🤖 视觉Agent复核拦截：{str(item.get('v5_visual_critique') or '画面质量/实拍基因不达标')[:90]}")

    if ful_pct is not None and ful_pct < ful_redline and video_gmv < 50_000_000:
        red_flags.append(f"重度低履约白嫖风险 ({ful_pct:.1f}% < {ful_redline:.0f}%)，拿样不交片率过高")
    elif ful_pct is not None and ful_pct < 80.0:
        warnings.append(f"履约率偏低 ({ful_pct:.1f}%)，建议结合右侧实拍质量酌情放行")

    if units == 0 and total_gmv == 0 and (sample_sc < 65 or (deep_audited and ec_pub_30d < 10)):
        red_flags.append(f"0 成交/0 GMV 空壳或敷衍号（样品分 {sample_sc} · 30天带货片 {ec_pub_30d} 条）")

    if dark_cnt >= 1 and units < 20 and not v6_has_selling_vid:
        red_flags.append("实拍画面昏暗敷衍（疑似低质开箱白嫖号）")

    if is_live_skewed:
        warnings.append(f"直播占比 {live_share_pct:.0f}%（短视频GMV仅 {video_gmv/1e6:.1f}M₫），建议确认会拍短视频再发样")

    if not videos and not red_flags:
        if deep_audited:
            warnings.append("已深度拉取核验：该达人近30天暂无公开带黄车短视频（建议核实是否纯直播或删片）")
        else:
            warnings.append("尚未拉取实拍视频（因建联高峰短时滑块暂停了 Stage 2，并非达人无视频 — 可点右侧【🎬 单独拉取此人视频】立即看片！）")

    # ---------------- FINAL TIER DECISION (B65 GMV-MAX / C70 ORGANIC STRATIFIED + V6 SELLABILITY LOCK!) ----------------
    # CRITICAL RULE 1: Un-watched creators (`videos == []`) with ZERO hard red flags NEVER get dumped into RED_BLOCK!
    # CRITICAL RULE 2: V6 non-selling creators (`not v6_has_selling_vid`) can NEVER unlock GREEN_PASS!
    # CRITICAL RULE 3 (Boss 2027-01-02 Stratified Rubric):
    #   - B-Shop (GMV Max amplifier): V6 selling + ful >= 85% (or unreported) + score >= 65 (CAN_SELL_STRONG >= 60)
    #   - C-Shop (L0 0-Ads pure organic): V6 selling + ful >= 90% (or unreported w/ >=20 units) + organic reach/sales + score >= 70
    if is_c_shop:
        eff_green_th = c_green_th
        ful_green_ok = (ful_pct is not None and ful_pct >= c_min_ful) or (ful_pct is None and units >= 20)
        organic_green_ok = (not c_req_organic) or (units > 0 or video_gmv > 0 or max_real_play >= 500 or ec_med_vw >= 500)
        tier_rule_applied = f"C店0广告分层(≥{c_green_th}分·履约≥{c_min_ful:.0f}%·需自然流)"
    else:
        eff_green_th = b_strong_th if (v6_audited and v6_best_verdict == "CAN_SELL_STRONG") else b_green_th
        ful_green_ok = (ful_pct is None) or (ful_pct >= b_min_ful)
        organic_green_ok = True
        tier_rule_applied = (
            f"B店投流分层(强实证≥{b_strong_th}分·履约≥{b_min_ful:.0f}%)"
            if (v6_audited and v6_best_verdict == "CAN_SELL_STRONG")
            else f"B店投流分层(≥{b_green_th}分·履约≥{b_min_ful:.0f}%)"
        )

    if videos and (not v6_audited or v6_has_selling_vid) and total_score >= eff_green_th and not red_flags and not is_live_skewed:
        if not ful_green_ok:
            warnings.append(
                f"总分已达标({total_score}≥{eff_green_th})但履约未达{'C店' if is_c_shop else 'B店'}绿灯线({c_min_ful if is_c_shop else b_min_ful:.0f}%)，归入黄灯复核"
            )
        elif not organic_green_ok:
            warnings.append("C店0广告纯自然流模式要求近30天有出单或实拍播放≥500，暂归入黄灯复核")

    if red_flags or (videos and total_score < red_th):
        tier = "RED_BLOCK"
        tier_label = "🔴 红灯卡住"
        if v6_audited and not v6_has_selling_vid and not red_flags:
            recommended_action = f"V6全片检出仅干晃包装/缺物理实证，难跑出投流 ROI；建议拒绝发样（省 ¥{c['unit_sample_cost_rmb']:.1f}）转公开高佣！"
        else:
            recommended_action = f"建议拒绝发样（省下 ¥{c['unit_sample_cost_rmb']:.1f}），改引导走公开高佣/买返样品"
    elif (
        total_score >= eff_green_th
        and videos
        and not is_live_skewed
        and ful_green_ok
        and organic_green_ok
        and (not v6_audited or v6_has_selling_vid)
    ):
        tier = "GREEN_PASS"
        tier_label = "🟢 绿灯放行"
        if is_c_shop:
            recommended_action = (
                "🔥 C店自然流优等生（V6强实证+高履约+自带自然流量），建议优先批样放大自然成交！"
                if v6_best_verdict == "CAN_SELL_STRONG"
                else "✅ C店自然流达标（V6能卖货+高履约+有出单/播放），建议纳入C店今日寄样预算！"
            )
        else:
            recommended_action = (
                "🔥 B店GMV Max黄金素材源（V6强实证+履约达标），建议优先批样，靠投流直接放大！"
                if v6_best_verdict == "CAN_SELL_STRONG"
                else "✅ B店达标实拍达人（V6能卖货+≥65分+履约达标），建议纳入今日预算稳定给GMV Max供血！"
            )
    else:
        tier = "YELLOW_REVIEW"
        tier_label = "🟡 待看片/复核" if not videos else ("🟡 干晃观察/复核" if (v6_audited and not v6_has_selling_vid) else "🟡 中间复核")
        recommended_action = (
            "数据过关的潜力达人（待 Stage 2 拉片验真后自动升绿灯；若急需扩视频池也可先按件数/履约酌情批样）"
            if not videos
            else (
                "历史带货体量尚可但V6全片审片未见强物理实证动作：请点开右侧9帧全片图核查后再决定是否放行！"
                if (v6_audited and not v6_has_selling_vid)
                else "实拍过关的腰部 KOC：若今日样品预算未满，可结合右侧实拍与履约酌情纳入放量池！"
            )
        )

    reasons: list[str] = []
    if v6_best_obj:
        reasons.append(
            f"🎯 V6全片语义审片【{v6_best_obj.get('verdict_label') or v6_best_verdict} · {d1_qual}/50分】：{v6_best_obj.get('one_line_verdict_zh') or ''}"
        )
        if v6_best_obj.get("proof_action_timestamp"):
            reasons.append(f"⏱️ 核心实证定位：{v6_best_obj.get('proof_action_timestamp')}")
    if mcn_name:
        reasons.append(f"🏢 官方归属 MCN：{mcn_name}")
    if v5_best_tags and not v6_best_obj:
        reasons.append(f"🎓 V5千条爆款对标({item.get('v5_category_slug') or '居家'})：{' · '.join(v5_best_tags[:4])}")
    reasons.append(
        f"🎬 短视频质量 {d1_qual}/50 分 · 30天发带货片 {ec_pub_30d} 条 · 官方内容分 {qual_sc or '--'} · 实拍检测：干净实拍 {real_clean_cnt} / 录屏 {screen_rec_cnt} / 昏暗 {dark_cnt}"
    )
    if video_gmv > 0 or total_gmv > 0:
        reasons.append(
            f"💰 纯短视频 GMV {video_gmv/1e6:.1f}M₫ / 总 {total_gmv/1e6:.1f}M₫ · 成交 {units} 件 · 千播 GPM {ec_gpm/1e3:.1f}K₫"
        )
    else:
        reasons.append(f"💰 30天短视频 GMV 未披露/0₫ · 成交 {units} 件 · 千播 GPM {ec_gpm/1e3:.1f}K₫")
    ful_txt = f"{ful_pct:.1f}%" if ful_pct is not None else f"暂无样品记录(履约信用分 {ful_sc or '--'})"
    reasons.append(f"🛡️ 履约：{ful_txt} · {fit_reason}")

    out = dict(item)
    out.update({
        "total_score": total_score,
        "tier": tier,
        "tier_label": tier_label,
        "tier_rule_applied": tier_rule_applied,
        "effective_green_threshold": eff_green_th,
        "recommended_action": recommended_action,
        "breakdown": {
            "d1_video_quality": d1_qual,
            "d2_video_sales": d2_sales,
            "d3_fulfillment": d3_ful,
            "d4_fit_traffic": d4_comb,
        },
        "v6_audited": v6_audited,
        "v6_best_verdict": v6_best_verdict,
        "v6_verdict_label": str((v6_best_obj or {}).get("verdict_label") or ""),
        "v6_verdict_pill_cls": str((v6_best_obj or {}).get("verdict_pill_cls") or ""),
        "v6_physical_proof": v6_any_proof,
        "v6_opened_product": v6_any_opened,
        "v6_ai_tts_detected": v6_any_ai_tts,
        "v6_one_line_verdict_zh": str((v6_best_obj or {}).get("one_line_verdict_zh") or ""),
        "v6_missing_proof_zh": str((v6_best_obj or {}).get("missing_proof_zh") or ""),
        "v6_proof_timestamp": str((v6_best_obj or {}).get("proof_action_timestamp") or ""),
        "live_share_pct": live_share_pct,
        "is_live_skewed": is_live_skewed,
        "red_flags": red_flags,
        "warnings": warnings,
        "reasons": reasons,
        "auto_approve_blocked": not bool(c.get("auto_approve_enabled", False)),
        "scored_at_vn": _now_vn(),
    })
    return out


def _summarize_applicants(apps: list[dict[str, Any]], cfg: dict[str, Any], shop_key: str) -> dict[str, Any]:
    unit_cost = float(cfg.get("unit_sample_cost_rmb") or 7.5)
    g_cnt = sum(1 for a in apps if a.get("tier") == "GREEN_PASS")
    y_cnt = sum(1 for a in apps if a.get("tier") == "YELLOW_REVIEW")
    r_cnt = sum(1 for a in apps if a.get("tier") == "RED_BLOCK")
    mcn_cnt = sum(1 for a in apps if (a.get("mcn_name") or "").strip())
    rec_trap_cnt = sum(1 for a in apps if any("录屏" in f for f in (a.get("red_flags") or [])))
    v6_audited_cnt = sum(1 for a in apps if a.get("v6_audited"))
    v6_strong_cnt = sum(1 for a in apps if a.get("v6_best_verdict") == "CAN_SELL_STRONG")
    v6_ok_cnt = sum(1 for a in apps if a.get("v6_best_verdict") == "CAN_SELL_OK")
    v6_weak_cnt = sum(1 for a in apps if a.get("v6_best_verdict") == "WEAK_BOX_WAVER")
    v6_trap_cnt = sum(1 for a in apps if a.get("v6_best_verdict") == "CANNOT_SELL_TRAP")

    dlog = _load_json(DECISIONS_LOG_PATH, []) or []
    today = _today_vn()
    today_approved = sum(
        len(e.get("approved_handles") or [])
        for e in dlog
        if isinstance(e, dict) and e.get("shop") == shop_key and str(e.get("ts_vn") or "").startswith(today)
    )
    today_rejected = sum(
        len(e.get("rejected_handles") or [])
        for e in dlog
        if isinstance(e, dict) and e.get("shop") == shop_key and str(e.get("ts_vn") or "").startswith(today)
    )
    return {
        "total_pending": len(apps),
        "green_count": g_cnt,
        "yellow_count": y_cnt,
        "red_count": r_cnt,
        "mcn_count": mcn_cnt,
        "screen_record_traps_caught": rec_trap_cnt,
        "v6_audited_creators": v6_audited_cnt,
        "v6_can_sell_strong": v6_strong_cnt,
        "v6_can_sell_ok": v6_ok_cnt,
        "v6_weak_box_waver": v6_weak_cnt,
        "v6_cannot_sell_trap": v6_trap_cnt,
        "est_green_cost_rmb": round(g_cnt * unit_cost, 1),
        "est_red_saved_rmb": round(r_cnt * unit_cost, 1),
        "today_approved_count": today_approved,
        "today_rejected_count": today_rejected,
        "daily_cap_per_shop": int(cfg.get("daily_cap_per_shop") or 15),
        "effective_green_threshold": int(cfg.get("c_green_threshold") or 70) if shop_key == "c_shop" else int(cfg.get("b_green_threshold") or 65),
        "tier_rule_label": (
            f"C店0广告分层(≥{int(cfg.get('c_green_threshold') or 70)}分·履约≥{float(cfg.get('c_min_fulfillment_pct') or 90):.0f}%·需自然流)"
            if shop_key == "c_shop"
            else f"B店投流分层(≥{int(cfg.get('b_green_threshold') or 65)}分/强实证≥{int(cfg.get('b_strong_green_threshold') or 60)}·履约≥{float(cfg.get('b_min_fulfillment_pct') or 85):.0f}%)"
        ),
    }


def _safe_slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(s or "").strip().lower()).strip("_")[:48] or "creator"


def _download_and_strip_video(play_url: str, shop_key: str, handle: str, vidx: int, duration_s: float) -> dict[str, Any]:
    """Download playable TikTok CDN MP4 locally & render a crisp 4x1 visual contact strip."""
    hdir = MEDIA_ROOT / shop_key / _safe_slug(handle)
    hdir.mkdir(parents=True, exist_ok=True)
    mp4_p = hdir / f"v{vidx}.mp4"
    strip_p = hdir / f"v{vidx}_strip.jpg"
    ff = imageio_ffmpeg.get_ffmpeg_exe()

    if not mp4_p.exists() or mp4_p.stat().st_size < 20_000:
        try:
            r = requests.get(play_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=25)
            if r.status_code == 200 and len(r.content) >= 20_000:
                tmp = mp4_p.with_suffix(".mp4.part")
                tmp.write_bytes(r.content)
                tmp.replace(mp4_p)
        except Exception:
            pass

    if mp4_p.exists() and mp4_p.stat().st_size >= 20_000 and not strip_p.exists():
        try:
            dur = max(4.0, float(duration_s or 15.0))
            fps_val = max(0.05, 4.0 / dur)
            subprocess.run(
                [ff, "-y", "-i", str(mp4_p), "-vf", f"fps={fps_val:.4f},scale=270:-1,tile=4x1", "-frames:v", "1", "-q:v", "3", str(strip_p)],
                capture_output=True,
                timeout=22,
            )
        except Exception:
            pass

    va = analyze_strip_visual_dna(strip_p) if strip_p.exists() else {"ok": False, "visual_tag": "NO_STRIP", "is_screen_recording": False, "is_dark_low_effort": False}
    rel_slug = _safe_slug(handle)
    return {
        "local_mp4_url": f"/api/sample_audit/media/{shop_key}/{rel_slug}/v{vidx}.mp4" if mp4_p.exists() else "",
        "local_strip_url": f"/api/sample_audit/media/{shop_key}/{rel_slug}/v{vidx}_strip.jpg" if strip_p.exists() else "",
        "visual_audit": va,
    }


def _load_shared_video_cache() -> dict[str, Any]:
    return _load_json(SHARED_VIDEO_CACHE_PATH, {}) or {}


def _save_shared_video_cache(cache: dict[str, Any]) -> None:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    _save_json(SHARED_VIDEO_CACHE_PATH, cache)


def _load_vision_reviews() -> dict[str, Any]:
    """Load durable Multimodal Vision Agent review ledger so no sync can ever wipe Vision reviews."""
    raw = _load_json(VISION_REVIEWS_PATH, {}) or {}
    return raw if isinstance(raw, dict) else {}


def _attach_saved_vision_review(rec: dict[str, Any], shop_key: str, vr_map: dict[str, Any] | None = None) -> dict[str, Any]:
    """Preserve or restore saved Vision Agent verdict + critique on an applicant record."""
    if not isinstance(rec, dict):
        return rec
    hk = str(rec.get("handle") or "").strip().lstrip("@").lower()
    if not hk:
        return rec
    vr = vr_map if isinstance(vr_map, dict) else _load_vision_reviews()
    hit = vr.get(f"{shop_key}:{hk}") or vr.get(hk)
    if isinstance(hit, dict) and hit.get("verdict"):
        rec["v5_vision_agent_verdict"] = str(hit.get("verdict") or "")
        crit = str(hit.get("critique_zh") or hit.get("reason_cn") or "").strip()
        if crit:
            rec["v5_visual_critique"] = crit
    return rec


def _resolve_shop_runtime(shop_key: str, *, prefer_clean_video_port: bool = False) -> tuple[str, int, bool]:
    """Return `(shop_id, cdp_port, is_c_shop)`.
    V4.3 Anti-Slider Rule: For video fetching (`prefer_clean_video_port=True`), prefer Chrome `9222` (ZERO outreach heat!)
    over hot `9223` (which runs 2,000+/day outreach waves) to cut slider triggers by ~4x!"""
    if shop_key == "c_shop":
        import gncn_affiliate_and_zalo_outreach as gncn
        try:
            port = gncn.detect_hubstudio_cdp_port()
            return C_SHOP_ID, int(port), True
        except Exception:
            if prefer_clean_video_port:
                # Public creator marketplace videos can be queried cleanly via 9222 without touching any C-shop ads!
                return B_SHOP_ID, 9222, False
            raise
    if prefer_clean_video_port or (CFG / ".cdp9223.lock").exists():
        return B_SHOP_ID, 9222, False
    return B_SHOP_ID, 9223, False


def _detect_stage2_page_blocker(cur_url: str, body_text: str, has_cap_flag: bool) -> str:
    """Classify Stage 2 browser landing state cleanly without ever conflating login expiry with CAPTCHA."""
    u = str(cur_url or "").lower()
    t = str(body_text or "")
    if "/account/login" in u or "/passport/" in u or ("/login" in u and "affiliate" not in u):
        return "session_logged_out"
    if has_cap_flag or ("请完成下列验证后继续" in t) or ("拖动滑块" in t) or ("verify to continue" in t.lower()):
        return "captcha"
    return "ok"


def _stage2_human_pace_sleep(idx_1based: int) -> float:
    """Human-paced Stage 2 delay (1.6-2.7s jitter + 4.5s breather every 15 creators) to avoid web sliders."""
    delay = random.uniform(1.6, 2.7)
    if idx_1based > 0 and idx_1based % 15 == 0:
        delay += random.uniform(3.8, 5.2)
    return round(delay, 2)


def _persist_shop_snapshot(
    shop_key: str,
    shop_id: str,
    total_api: int,
    audited: list[dict[str, Any]],
    cfg: dict[str, Any],
    stage2_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    audited_sorted = sorted(
        audited,
        key=lambda x: (-int(x["tier"] == "GREEN_PASS"), -int(x["tier"] == "YELLOW_REVIEW"), -int(x["total_score"])),
    )
    summary = _summarize_applicants(audited_sorted, cfg, shop_key)
    missing_vids_cnt = sum(
        1 for a in audited_sorted
        if (not a.get("deep_audited")) or (not (a.get("videos") or []) and not a.get("confirmed_zero_videos"))
    )
    with _LOCK:
        snap = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
        prev_s2 = ((snap.get("shops") or {}).get(shop_key) or {}).get("stage2_status") or {}
        s2_info = dict(prev_s2) if isinstance(prev_s2, dict) else {}
        if isinstance(stage2_meta, dict):
            s2_info.update(stage2_meta)
        s2_info["pending_video_count"] = missing_vids_cnt
        if missing_vids_cnt == 0:
            s2_info["status"] = "ok"
            s2_info["message"] = "全部待审达人视频已拉齐（官方 P0 API + Stage 2 正常）"
        elif not s2_info.get("status"):
            s2_info["status"] = "pending"
        s2_info["updated_at_vn"] = _now_vn()
        snap.setdefault("shops", {})[shop_key] = {
            "shop_key": shop_key,
            "shop_id": shop_id,
            "synced_at_vn": _now_vn(),
            "total_api_pending": total_api,
            "synced_count": len(audited_sorted),
            "summary": summary,
            "stage2_status": s2_info,
            "applicants": audited_sorted,
        }
        snap["updated_at_vn"] = _now_vn()
        _save_json(SNAPSHOT_PATH, snap)
    return summary


def _money_obj_to_vnd(obj: Any) -> int:
    """Convert Official API money dict `{"amount": "488.84", "currency": "USD"}` or VND string to integer VND."""
    if not isinstance(obj, dict):
        return _parse_money_vnd(obj)
    try:
        amt = float(str(obj.get("amount") or "0").replace(",", "").strip())
    except Exception:
        return 0
    if amt <= 0:
        return 0
    cur = str(obj.get("currency") or "VND").upper().strip()
    if cur == "USD":
        return int(round(amt * USD_TO_VND))
    return int(round(amt))


def _enrich_creator_via_official_202508(shop_key: str, creator_open_id: str) -> dict[str, Any] | None:
    """ZERO-CAPTCHA Official `GET /affiliate_seller/202508/marketplace_creators/{creator_open_id}` (~0.3s)."""
    if not creator_open_id:
        return None
    try:
        if shop_key == "c_shop":
            import c_shop_official_api as c_p0
            r = c_p0.call_p0_api("console_samples", f"/affiliate_seller/202508/marketplace_creators/{creator_open_id}", method="GET", include_shop_cipher=True)
        else:
            import b_shop_p0_official_api as b_p0
            r = b_p0.call_b_p0_api(f"/affiliate_seller/202508/marketplace_creators/{creator_open_id}", method="GET", include_shop_cipher=True)
        if not r.get("ok"):
            return None
        return (r.get("data") or {}).get("creator") or None
    except Exception:
        return None


def _sync_stage1_via_official_p0_api(
    shop_key: str,
    prev_by_handle: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    max_creators: int = 150,
) -> tuple[dict[str, dict[str, Any]], list[str], int] | None:
    """ZERO-CAPTCHA Stage 1 for BOTH B-shop & C-shop via Official P0 APIs (202508, ZERO Hubstudio/Ads!):
    1) Fetches ALL pending sample applications (`sample_applications/search`).
    2) Enriches every un-enriched applicant in 8 parallel threads via `GET /marketplace_creators/{creator_open_id}`
       (ZERO CAPTCHA! Gives real video_gmv, live_gmv, units_sold, video_gpm, ec_video_count, categories, bio!).
    3) Reuses shared cross-shop video cache so previously fetched videos appear in 0.00s!"""
    try:
        if shop_key == "c_shop":
            import c_shop_official_api as c_p0
            st = (c_p0.get_c_shop_api_status().get("p0_console_samples") or {})
            if not st.get("authorized"):
                return None
            res = c_p0.get_all_c_pending_sample_applications(max_pages=10)
            target_shop_id = C_SHOP_ID
        else:
            import b_shop_p0_official_api as b_p0
            st = b_p0.get_b_shop_p0_status()
            if not st.get("authorized"):
                return None
            res = b_p0.get_all_b_pending_sample_applications(max_pages=10)
            target_shop_id = B_SHOP_ID
        if not res.get("ok"):
            return None
        raw_apps = res.get("sample_applications") or []
        total_api = int(res.get("total_api_count") or len(raw_apps))
    except Exception:
        return None

    shared_cache = _load_shared_video_cache()
    vr_map = _load_vision_reviews()
    grouped: dict[str, list[dict[str, Any]]] = {}
    ordered_hks: list[str] = []
    for a in raw_apps:
        cr = a.get("creator") or {}
        handle = str(cr.get("username") or "").strip().lstrip("@")
        if not handle:
            continue
        hk = handle.lower()
        if hk not in grouped:
            if len(ordered_hks) >= max_creators:
                continue
            grouped[hk] = []
            ordered_hks.append(hk)
        grouped[hk].append(a)

    # 8-thread parallel ZERO-CAPTCHA Official Creator Detail enrichment for all un-enriched applicants!
    need_enrich: list[tuple[str, str]] = []
    for hk in ordered_hks:
        prev_rec = prev_by_handle.get(hk) or {}
        if prev_rec.get("official_profile_enriched") and (prev_rec.get("ec_video_publish_cnt_30d") or prev_rec.get("units_sold")):
            continue
        coid = str(((grouped[hk][0].get("creator") or {}).get("creator_open_id")) or "").strip()
        if coid:
            need_enrich.append((hk, coid))

    official_details: dict[str, dict[str, Any]] = {}
    if need_enrich:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futs = {pool.submit(_enrich_creator_via_official_202508, shop_key, coid): hk for hk, coid in need_enrich}
            for fut in concurrent.futures.as_completed(futs):
                hk = futs[fut]
                try:
                    det = fut.result()
                    if det:
                        official_details[hk] = det
                except Exception:
                    pass

    known_pids = {
        "1739046218178463118", "1739227277968115086", "1739046694427854222",
        "1739046736000812430", "1739046797641680270", "1739412889486132622",
        "1739317132773983705", "1739316723105105369", "1739317249046185433",
        "1739317419875796441", "1739317084282324441", "1739317285828134361",
    }

    stage1_map: dict[str, dict[str, Any]] = {}
    for hk in ordered_hks:
        items = grouped[hk]
        a0 = items[0]
        cr = a0.get("creator") or {}
        pr = a0.get("product") or {}
        det = official_details.get(hk) or {}
        sc_rec = shared_cache.get(hk) or {}
        handle = str(cr.get("username") or hk).strip().lstrip("@")
        prev_rec = prev_by_handle.get(hk) or {}
        cached_vids = list(prev_rec.get("videos") or sc_rec.get("videos") or [])
        has_prev_deep = bool((prev_rec.get("deep_audited") or sc_rec.get("videos")) and (cached_vids or prev_rec.get("profile_fetched")))

        lvl_raw = str(cr.get("creator_level") or "")
        m_lvl = re.search(r"(\d+)", lvl_raw)
        lvl_int = _to_int(det.get("creator_level"), int(m_lvl.group(1)) if m_lvl else _to_int(prev_rec.get("level"), 0))

        req_pid = str(pr.get("id") or "")
        req_title = str(pr.get("title") or "") or _guess_sku_name_from_pid(req_pid)
        gmv_amt = _money_obj_to_vnd(det.get("gmv")) or _parse_money_vnd((cr.get("gmv") or {}).get("amount")) or int(prev_rec.get("total_gmv_vnd") or 0)
        vid_gmv = _money_obj_to_vnd(det.get("video_gmv")) or int(prev_rec.get("video_gmv_vnd") or 0)
        live_gmv = int(prev_rec.get("live_gmv_vnd") or 0)
        # Compute live_gmv from content_gmv_distribution if Official 202508 returned it!
        for dist in (det.get("content_gmv_distribution") or []):
            if str(dist.get("content_type") or "").lower() == "live_gmv":
                try:
                    live_gmv = int(round(gmv_amt * float(dist.get("value") or 0)))
                except Exception:
                    pass
        if live_gmv == 0 and gmv_amt > vid_gmv and vid_gmv > 0:
            live_gmv = max(0, gmv_amt - vid_gmv)
        vid_gpm = _money_obj_to_vnd(det.get("video_gpm") or det.get("gpm")) or int(prev_rec.get("ec_video_gpm_vnd") or 0)
        units_s = _to_int(det.get("units_sold"), prev_rec.get("units_sold"))
        ec_pub = _to_int(det.get("ec_video_count"), prev_rec.get("ec_video_publish_cnt_30d"))
        med_vw = _to_int(det.get("avg_ec_video_play_count"), _to_int(cr.get("ec_video_view"), prev_rec.get("ec_video_med_view_cnt")))

        ful_raw = cr.get("fulfillment_percentage")
        ful_pct = _parse_fulfillment_pct(None, ful_raw)
        if ful_pct is None or (ful_pct == 0.0 and str(ful_raw or "").strip() in ("", "0")):
            ful_pct = prev_rec.get("fulfillment_rate_pct") if str(ful_raw or "").strip() in ("", "0") else ful_pct

        app_ids = [str(x.get("id") or "") for x in items if str(x.get("id") or "").strip()]
        base_rec = {
            "group_id": str(prev_rec.get("group_id") or (app_ids[0] if app_ids else "")),
            "application_ids": app_ids,
            "creator_open_id": str(cr.get("creator_open_id") or prev_rec.get("creator_open_id") or ""),
            "official_p0_api": True,
            "official_profile_enriched": bool(det or prev_rec.get("official_profile_enriched")),
            "shop_key": shop_key,
            "shop_id": target_shop_id,
            "handle": handle,
            "nickname": str(det.get("nickname") or cr.get("nickname") or prev_rec.get("nickname") or handle),
            "creator_oec_id": str(prev_rec.get("creator_oec_id") or sc_rec.get("creator_oec_id") or ""),
            "avatar_url": str((det.get("avatar") or {}).get("url") or cr.get("avatar_url") or prev_rec.get("avatar_url") or ""),
            "bio": str(det.get("bio_description") or prev_rec.get("bio") or "")[:160],
            "level": lvl_int,
            "followers": _to_int(det.get("follower_count"), _to_int(cr.get("follower_count"), prev_rec.get("followers"))),
            "mcn_name": str(prev_rec.get("mcn_name") or sc_rec.get("mcn_name") or ""),
            "categories": list(prev_rec.get("categories") or []),
            "requested_product_id": req_pid,
            "requested_product_title": _guess_sku_name_from_pid(req_pid) if req_pid in known_pids else req_title,
            "requested_product_img": str(pr.get("sku_image_url") or prev_rec.get("requested_product_img") or ""),
            "request_count": len(items),
            "total_gmv_vnd": gmv_amt,
            "video_gmv_vnd": vid_gmv,
            "live_gmv_vnd": live_gmv,
            "ec_video_gpm_vnd": vid_gpm,
            "units_sold": units_s,
            "fulfillment_rate_pct": ful_pct,
            "sample_credit_total_score": int(prev_rec.get("sample_credit_total_score") or sc_rec.get("sample_credit_total_score") or 0),
            "sample_credit_content_quality_score": int(prev_rec.get("sample_credit_content_quality_score") or sc_rec.get("sample_credit_content_quality_score") or 0),
            "sample_credit_sales_ability_score": int(prev_rec.get("sample_credit_sales_ability_score") or 0),
            "sample_credit_fulfillment_score": int(prev_rec.get("sample_credit_fulfillment_score") or 0),
            "ec_video_publish_cnt_30d": ec_pub,
            "video_publish_cnt_30d": ec_pub or int(prev_rec.get("video_publish_cnt_30d") or 0),
            "ec_video_med_view_cnt": med_vw,
            "videos": cached_vids,
            "deep_audited": has_prev_deep,
            "profile_fetched": bool(prev_rec.get("profile_fetched") or has_prev_deep),
            "confirmed_zero_videos": bool(prev_rec.get("confirmed_zero_videos")),
            "v5_category_slug": str(prev_rec.get("v5_category_slug") or ""),
            "v5_vision_agent_verdict": str(prev_rec.get("v5_vision_agent_verdict") or ""),
            "v5_visual_critique": str(prev_rec.get("v5_visual_critique") or ""),
        }
        _attach_saved_vision_review(base_rec, shop_key, vr_map)
        stage1_map[hk] = score_applicant_v4(base_rec, cfg)
    return stage1_map, ordered_hks, total_api


def _sync_stage1_via_b_official_p0_api(
    prev_by_handle: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    max_creators: int = 150,
) -> tuple[dict[str, dict[str, Any]], list[str], int] | None:
    return _sync_stage1_via_official_p0_api("b_shop", prev_by_handle, cfg, max_creators=max_creators)


def sync_pending_samples(
    shop_key: str = "b_shop",
    max_creators: int = 150,
    max_videos_per_creator: int = 2,
    download_videos: bool = True,
    max_deep_audit: int = 200,
    auto_v5_gpu_audit: bool = True,
) -> dict[str, Any]:
    """Three-Stage Full-Auto Sync (READ-ONLY · ZERO approve/reject clicks · ZERO manual button clicks!):
      Stage 1 (<3s, 0 CAPTCHA): Pull ALL pending sample applications via Official P0 API (202508),
              preserve cached videos & Vision Agent verdicts, persist immediately.
      Stage 2 (Auto Pull ALL Missing Videos): Automatically pull real EC videos for EVERY un-fetched
              applicant (priority: GREEN/YELLOW first, then RED — zero un-fetched cards left behind!),
              saving incrementally every 2 creators so the UI updates live.
      Stage 3 (Auto V5 GPU Audit & Re-Score): Immediately run FFmpeg/OpenCV + RTX 4080 GPU Vietnamese ASR
              + 10-Category V5 Viral-DNA Rubric on newly pulled videos, persist final scores & re-sort!"""
    from playwright.sync_api import sync_playwright
    from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, has_captcha
    import gncn_affiliate_and_zalo_outreach as gncn

    cfg = load_config()
    shop_id = C_SHOP_ID if shop_key == "c_shop" else B_SHOP_ID
    is_c = (shop_key == "c_shop")

    # Load previous snapshot so previously downloaded videos & 107-field profiles are reused instantaneously!
    prev_snap = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
    prev_by_handle = {
        str(a.get("handle") or "").lower(): a
        for a in (((prev_snap.get("shops") or {}).get(shop_key) or {}).get("applicants") or [])
        if a.get("handle")
    }

    _SYNC_STATE.update({
        "running": True,
        "shop": shop_key,
        "progress": 0,
        "total": 0,
        "message": f"Stage 1：正在极速通过官方 P0 API 拉取 {shop_key} 全部待审样品名单...",
        "started_at_vn": _now_vn(),
        "last_error": "",
    })

    try:
        # ZERO-CAPTCHA Official P0 API Fast Path for BOTH B-shop & C-shop (works even when Hubstudio is CLOSED!)
        api_stage1_map: dict[str, dict[str, Any]] | None = None
        api_ordered_handles: list[str] = []
        api_total_count: int = 0
        if shop_key in ("b_shop", "c_shop"):
            api_s1 = _sync_stage1_via_official_p0_api(shop_key, prev_by_handle, cfg, max_creators=max_creators)
            if api_s1 is not None:
                api_stage1_map, api_ordered_handles, api_total_count = api_s1
                api_sum = _persist_shop_snapshot(shop_key, shop_id, api_total_count, list(api_stage1_map.values()), cfg)
                print(
                    f"[STAGE 1 OFFICIAL P0 API] 0-CAPTCHA pulled ALL {len(api_stage1_map)} unique creators ({api_total_count} pending apps) for {shop_key}! "
                    f"(🟢{api_sum['green_count']} 🟡{api_sum['yellow_count']} 🔴{api_sum['red_count']})",
                    flush=True,
                )
                if max_deep_audit <= 0:
                    _SYNC_STATE.update({
                        "running": False,
                        "finished_at_vn": _now_vn(),
                        "message": f"官方 P0 API 秒级同步完成！0滑块拉回 {shop_key} 全部 {len(api_stage1_map)} 位（{api_total_count} 条待审：🟢{api_sum['green_count']} / 🟡{api_sum['yellow_count']} / 🔴{api_sum['red_count']}）",
                    })
                    return {
                        "ok": True,
                        "via": "OFFICIAL_TIKTOK_SHOP_P0_API_202508",
                        "shop_key": shop_key,
                        "total_api": api_total_count,
                        "summary": api_sum,
                        "synced_count": len(api_stage1_map),
                    }
                for hk, rec in api_stage1_map.items():
                    prev_by_handle[hk] = rec

        # Only resolve CDP browser port when entering browser Stage 2 (prefer CLEAN 9222 with ZERO outreach heat!)
        try:
            browser_shop_id, cdp_port, is_c = _resolve_shop_runtime(shop_key, prefer_clean_video_port=True)
        except Exception as _cdp_exc:
            if shop_key in ("b_shop", "c_shop") and prev_by_handle:
                s_now = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
                s_rec = (s_now.get("shops") or {}).get(shop_key) or {}
                _SYNC_STATE.update({
                    "running": False,
                    "finished_at_vn": _now_vn(),
                    "message": f"官方 P0 API 已零滑块拉回 {shop_key} 全部 {s_rec.get('synced_count', 0)} 位待审（浏览器未开，跳过 Stage 2 深度看片）",
                })
                return {
                    "ok": True,
                    "via": "OFFICIAL_TIKTOK_SHOP_P0_API_202508_NO_BROWSER",
                    "shop_key": shop_key,
                    "total_api": s_rec.get("total_api_pending", 0),
                    "summary": s_rec.get("summary") or {},
                    "synced_count": s_rec.get("synced_count", 0),
                }
            raise _cdp_exc

        sample_url = f"https://seller-vn.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={browser_shop_id}"
        aff_home_url = f"https://affiliate.tiktok.com/affiliate/assets/quota/overview?shop_region=VN&shop_id={browser_shop_id}"
        if is_c:
            gncn.assert_safe_url(sample_url)
            gncn.assert_safe_url(aff_home_url)

        lock_ctx = acquire_cdp_lock("SAMPLE_AUDIT_V4_SYNC", wait_timeout_s=180, port=cdp_port)
        with lock_ctx:
            if not is_c:
                ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
            with sync_playwright() as pw:
                br = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
                ctx = br.contexts[0]
                pg = ctx.new_page()
                try:
                    # V4.3 LIGHTNING SKIP: When Official P0 API ALREADY delivered 100% of Stage 1,
                    # skip slow `seller-vn.tiktok.com/affiliate/sample/sample-request` completely and jump straight to Stage 2!
                    if api_stage1_map is not None:
                        stage1_map = api_stage1_map
                        ordered_handles = api_ordered_handles
                        total_api = api_total_count
                    else:
                        group_reqs: list[tuple[str, dict]] = []
                        group_resps: list[dict] = []

                        def on_resp(resp):
                            if "affiliate/sample/group/list" in resp.url and resp.request.method == "POST" and resp.status == 200:
                                try:
                                    group_reqs.append((resp.url, json.loads(resp.request.post_data or "{}")))
                                    group_resps.append(resp.json())
                                except Exception:
                                    pass

                        pg.on("response", on_resp)
                        pg.goto(sample_url, wait_until="domcontentloaded", timeout=45000)
                        if is_c:
                            gncn.assert_safe_url(pg.url)
                        t0 = time.time()
                        while time.time() - t0 < 18.0:
                            if group_resps:
                                pg.wait_for_timeout(1200)
                                break
                            pg.wait_for_timeout(400)

                        if has_captcha(pg):
                            raise RuntimeError("样品页触发滑块验证，已安全停手（0 绕过）")

                        if not group_resps:
                            direct_res = pg.evaluate(
                                """async (sid) => {
                                    const u = `/api/v1/affiliate/sample/group/list?locale=zh-CN&language=zh-CN&oec_seller_id=${sid}&shop_region=VN&aid=4068&app_name=i18n_ecom_shop`;
                                    const body = {tab: 10, cur_page: 1, page_size: 50, search_params: [{search_key: 1, search_type: 2, value: ""}], order_params: [{order_key: 1, order_type: 2}]};
                                    const r = await fetch(u, {method:'POST', credentials:'include', headers:{'content-type':'application/json'}, body: JSON.stringify(body)});
                                    return {url: location.origin + u, body, json: await r.json()};
                                }""",
                                browser_shop_id,
                            )
                            if direct_res and isinstance(direct_res.get("json"), dict) and direct_res["json"].get("agg_info") is not None:
                                group_reqs.append((direct_res["url"], direct_res["body"]))
                                group_resps.append(direct_res["json"])

                        if not group_resps:
                            raise RuntimeError("未捕获到待审样品列表接口，请确认浏览器已登录该店铺后台")

                        all_groups: list[dict[str, Any]] = []
                        seen_gids: set[str] = set()

                        def _ingest(arr):
                            for g in (arr or []):
                                ag = g.get("apply_group") or {}
                                gid = str(ag.get("group_id") or "")
                                if gid and gid not in seen_gids:
                                    seen_gids.add(gid)
                                    all_groups.append(g)

                        _ingest(group_resps[0].get("agg_info"))
                        total_api = _to_int(group_resps[0].get("total_count"), len(all_groups))
                        has_more = bool(group_resps[0].get("has_more"))
                        g_url, g_base = group_reqs[0]
                        cur_pg = 2
                        while (has_more or len(all_groups) < total_api) and len(all_groups) < max_creators and cur_pg <= 12:
                            q_body = json.loads(json.dumps(g_base))
                            q_body["cur_page"] = cur_pg
                            q_body["page_size"] = 50
                            rj = pg.evaluate(
                                """async ([u, body]) => {
                                    const r = await fetch(u, {method:'POST', credentials:'include', headers:{'content-type':'application/json'}, body: JSON.stringify(body)});
                                    return await r.json();
                                }""",
                                [g_url, q_body],
                            )
                            before_n = len(all_groups)
                            _ingest((rj or {}).get("agg_info"))
                            if len(all_groups) == before_n:
                                break
                            has_more = bool((rj or {}).get("has_more"))
                            cur_pg += 1

                        targets = all_groups[:max_creators]
                        stage1_map = {}
                        ordered_handles = []
                        for g in targets:
                            ag = g.get("apply_group") or {}
                            ci = ag.get("creator_info") or {}
                            handle = str(ci.get("name") or "").strip().lstrip("@")
                            if not handle:
                                continue
                            hk = handle.lower()
                            req_prods = ag.get("product_infos") or ag.get("apply_infos") or g.get("apply_infos") or []
                            req_title, req_pid, req_img = "", "", ""
                            if isinstance(req_prods, list) and req_prods:
                                p0 = req_prods[0] or {}
                                req_title = str(p0.get("product_name") or p0.get("title") or p0.get("name") or "")
                                req_pid = str(p0.get("product_id") or "")
                                req_img = str(p0.get("product_img") or p0.get("image") or "")
                            if not req_img and isinstance(ag.get("sku_images"), list) and ag["sku_images"]:
                                im0 = ag["sku_images"][0]
                                req_img = str(im0.get("url") if isinstance(im0, dict) else im0)
                            if not req_pid:
                                m_pid = re.search(r"173\d{16}", json.dumps(g, ensure_ascii=False))
                                if m_pid:
                                    req_pid = m_pid.group(0)

                            known_oid = ""
                            for _ck in ("creator_oec_id", "creator_oecuid", "oec_id", "creator_id", "group_id"):
                                _cv = str(ci.get(_ck) or ag.get(_ck) or "").strip()
                                if len(_cv) >= 15 and _cv.isdigit():
                                    known_oid = _cv
                                    break

                            prev_rec = prev_by_handle.get(hk) or {}
                            has_prev_deep = bool(prev_rec.get("deep_audited") and (prev_rec.get("videos") or prev_rec.get("profile_fetched")))

                            base_rec = {
                                "group_id": str(ag.get("group_id") or ""),
                                "application_ids": list(prev_rec.get("application_ids") or []),
                                "official_p0_api": bool(prev_rec.get("official_p0_api")),
                                "shop_key": shop_key,
                                "shop_id": shop_id,
                                "handle": handle,
                                "nickname": str(ci.get("nick_name") or prev_rec.get("nickname") or handle),
                                "creator_oec_id": known_oid or str(prev_rec.get("creator_oec_id") or ""),
                                "avatar_url": str(ci.get("avatar_url") or prev_rec.get("avatar_url") or ""),
                                "bio": str(prev_rec.get("bio") or ""),
                                "level": _to_int(ci.get("ecom_level"), prev_rec.get("level")),
                                "followers": _to_int(ci.get("follower_num"), prev_rec.get("followers")),
                                "mcn_name": str(prev_rec.get("mcn_name") or ""),
                                "categories": list(prev_rec.get("categories") or ([str(ci.get("category_name"))] if ci.get("category_name") else [])),
                                "requested_product_id": req_pid,
                                "requested_product_title": req_title or _guess_sku_name_from_pid(req_pid),
                                "requested_product_img": req_img,
                                "request_count": _to_int(ag.get("apply_cnt"), 1) or 1,
                                "total_gmv_vnd": _parse_money_vnd(ci.get("gmv")) or int(prev_rec.get("total_gmv_vnd") or 0),
                                "video_gmv_vnd": int(prev_rec.get("video_gmv_vnd") or 0),
                                "live_gmv_vnd": int(prev_rec.get("live_gmv_vnd") or 0),
                                "ec_video_gpm_vnd": int(prev_rec.get("ec_video_gpm_vnd") or 0),
                                "units_sold": _to_int(ci.get("item_sold"), prev_rec.get("units_sold")),
                                "fulfillment_rate_pct": _parse_fulfillment_pct(ci.get("fulfillment_rate"), prev_rec.get("fulfillment_rate_pct")),
                                "sample_credit_total_score": _to_int(ci.get("credit_score_overall"), prev_rec.get("sample_credit_total_score")),
                                "sample_credit_content_quality_score": int(prev_rec.get("sample_credit_content_quality_score") or 0),
                                "sample_credit_sales_ability_score": int(prev_rec.get("sample_credit_sales_ability_score") or 0),
                                "sample_credit_fulfillment_score": int(prev_rec.get("sample_credit_fulfillment_score") or 0),
                                "ec_video_publish_cnt_30d": int(prev_rec.get("ec_video_publish_cnt_30d") or 0),
                                "video_publish_cnt_30d": int(prev_rec.get("video_publish_cnt_30d") or 0),
                                "ec_video_med_view_cnt": _to_int(ci.get("content_video_views"), prev_rec.get("ec_video_med_view_cnt")),
                                "videos": list(prev_rec.get("videos") or []),
                                "deep_audited": has_prev_deep,
                                "profile_fetched": bool(prev_rec.get("profile_fetched") or has_prev_deep),
                            }
                            scored1 = score_applicant_v4(base_rec, cfg)
                            stage1_map[hk] = scored1
                            ordered_handles.append(hk)

                        s1_summary = _persist_shop_snapshot(shop_key, shop_id, total_api, list(stage1_map.values()), cfg)
                        print(
                            f"[STAGE 1 COMPLETE] ALL {len(stage1_map)}/{total_api} pending rows persisted! "
                            f"(🟢{s1_summary['green_count']} 🟡{s1_summary['yellow_count']} 🔴{s1_summary['red_count']})",
                            flush=True,
                        )

                    # ---------------- STAGE 2: V5 FULL-AUTO ZERO-SLIDER VIDEO PULL (ALL UN-FETCHED CREATORS!) ----------------
                    # Boss directive (2026-12-30): NEVER leave un-fetched cards requiring manual button clicks!
                    # Pull ALL applicants that haven't been deep-audited yet (priority: GREEN/YELLOW first, then RED).
                    deep_queue = [
                        hk for hk in ordered_handles
                        if (not stage1_map[hk].get("deep_audited"))
                        or (not (stage1_map[hk].get("videos") or []) and not stage1_map[hk].get("confirmed_zero_videos"))
                    ]
                    deep_queue.sort(
                        key=lambda hk: (
                            int(stage1_map[hk].get("tier") != "RED_BLOCK"),
                            int(bool(stage1_map[hk].get("creator_oec_id"))),
                            int(stage1_map[hk].get("total_score") or 0),
                            int(stage1_map[hk].get("video_gmv_vnd") or stage1_map[hk].get("total_gmv_vnd") or 0),
                            int(stage1_map[hk].get("units_sold") or 0),
                        ),
                        reverse=True,
                    )
                    deep_queue = deep_queue[:max_deep_audit]
                    _SYNC_STATE.update({
                        "total": len(deep_queue),
                        "progress": 0,
                        "message": f"Stage 1 已同步全部 {len(stage1_map)} 位！Stage 2 正全自动补拉全部 {len(deep_queue)} 位缺失视频...",
                    })

                    captcha_hit_during_s2 = False
                    stage2_stop_reason = "ok"
                    stage2_stop_msg = ""
                    if deep_queue:
                        pg.goto(aff_home_url, wait_until="domcontentloaded", timeout=35000)
                        pg.wait_for_timeout(2400)
                        if is_c:
                            gncn.assert_safe_url(pg.url)

                        land_body = ""
                        try:
                            land_body = (pg.inner_text("body") or "")[:600]
                        except Exception:
                            pass
                        blocker = _detect_stage2_page_blocker(pg.url, land_body, has_captcha(pg))
                        if blocker == "session_logged_out":
                            stage2_stop_reason = "session_logged_out"
                            stage2_stop_msg = f"Chrome {cdp_port} 达人联盟页面未登录（已跳至登录页），非 API 限制；请在 Chrome {cdp_port} 重新登录后点一键同步补拉剩余 {len(deep_queue)} 位视频！"
                            print(f"  [SESSION LOGGED OUT] Stage 2 Chrome {cdp_port} redirected to login ({pg.url[:90]}), preserving {len(stage1_map)} Stage 1 creators.", flush=True)
                        elif blocker == "captcha":
                            captcha_hit_during_s2 = True
                            stage2_stop_reason = "captcha_stopped"
                            stage2_stop_msg = f"Chrome {cdp_port} 联盟网页短时触发滑块（官方 P0 API 正常，0 绕过停手）；稍等几分钟或轻划一下后点一键同步即可续拉剩余 {len(deep_queue)} 位视频！"
                            print(f"  [CAPTCHA STOP] Stage 2 landing page on Chrome {cdp_port} hit slider, preserving all {len(stage1_map)} Stage 1 creators.", flush=True)

                        deep_done = 0
                        vr_map_s2 = _load_vision_reviews()
                        for idx, hk in enumerate(deep_queue, 1):
                            if stage2_stop_reason != "ok":
                                break
                            cur = stage1_map[hk]
                            handle = cur["handle"]
                            oid = str(cur.get("creator_oec_id") or "").strip()
                            _SYNC_STATE["progress"] = idx
                            _SYNC_STATE["message"] = f"Stage 2 慢稳防滑块拉片 ({idx}/{len(deep_queue)}) @{handle}..."

                            # Instant 0.00s cross-shop cache check before any browser API call!
                            sc_live = _load_shared_video_cache()
                            if hk in sc_live and (sc_live[hk].get("videos") or []):
                                cur["videos"] = list(sc_live[hk]["videos"])
                                cur["creator_oec_id"] = cur.get("creator_oec_id") or str(sc_live[hk].get("creator_oec_id") or "")
                                cur["mcn_name"] = cur.get("mcn_name") or str(sc_live[hk].get("mcn_name") or "")
                                cur["deep_audited"] = True
                                cur["profile_fetched"] = True
                                _attach_saved_vision_review(cur, shop_key, vr_map_s2)
                                stage1_map[hk] = score_applicant_v4(cur, cfg)
                                deep_done += 1
                                continue

                            prof_res = None
                            for _try in range(2):
                                try:
                                    prof_res = pg.evaluate(
                                """async (p) => {
                                    const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${p.shop_id}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                                    const hasCap = () => {
                                        const t = (document.body && document.body.innerText) || '';
                                        return t.includes('请完成下列验证后继续') || t.includes('拖动滑块');
                                    };
                                    const isLoginPage = () => {
                                        const u = String(location.href || '').toLowerCase();
                                        return u.includes('/account/login') || u.includes('/passport/');
                                    };
                                    async function postFast(path, body) {
                                        if (isLoginPage()) return {session_logged_out: true};
                                        if (hasCap()) return {captcha: true};
                                        const ctl = new AbortController();
                                        let done = false;
                                        const fp = (async () => {
                                            try {
                                                const r = await fetch(path + '?' + q, {
                                                    method: 'POST', credentials: 'include',
                                                    headers: {'content-type': 'application/json'},
                                                    body: JSON.stringify(body), signal: ctl.signal
                                                });
                                                if (r.status === 401 || r.status === 403) return {session_logged_out: true, http_status: r.status};
                                                const txt = await r.text();
                                                if (txt && txt.trim().startsWith('<')) return {session_logged_out: true, html_resp: true};
                                                return JSON.parse(txt || '{}');
                                            } catch (e) { return {err: String(e)}; }
                                        })();
                                        const wp = new Promise((resolve) => {
                                            const st = Date.now();
                                            const iv = setInterval(() => {
                                                if (done) { clearInterval(iv); return; }
                                                if (isLoginPage()) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({session_logged_out: true}); return; }
                                                if (hasCap()) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({captcha: true}); return; }
                                                if (Date.now() - st >= 10000) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({timeout: true}); }
                                            }, 350);
                                        });
                                        try { return await Promise.race([fp, wp]); } finally { done = true; }
                                    }
                                    const merged = {};
                                    let targetOid = p.oid || '';
                                    // V4.3.1 TRUE 1-CALL ENGINE: `marketplace/find` with `size: 20, query_type: 1` returns ALL 68 fields + `creator_oecuid` + `top_video_data` (playable MP4 URLs + video_products!) in 1 SINGLE CALL!
                                    if (!targetOid && p.handle) {
                                        const sr = await postFast('/api/v1/oec/affiliate/creator/marketplace/find', {
                                            query: p.handle, query_type: 1, pagination: {size: 20, page: 0}
                                        });
                                        if (sr && sr.session_logged_out) return {session_logged_out: true, profile: merged};
                                        if (sr && sr.captcha) return {captcha: true, profile: merged};
                                        const lst = (sr && sr.creator_profile_list) || [];
                                        const hit = lst.find(x => String((x.handle && x.handle.value) || '').toLowerCase() === p.handle.toLowerCase()) || lst[0];
                                        if (hit) {
                                            if (hit.creator_oecuid && hit.creator_oecuid.value) targetOid = String(hit.creator_oecuid.value);
                                            for (const [k, v] of Object.entries(hit)) merged[k] = v;
                                        }
                                    }
                                    const alreadyHasVids = Boolean(
                                        (merged.ec_top_video_data && Array.isArray(merged.ec_top_video_data.value) && merged.ec_top_video_data.value.length) ||
                                        (merged.top_video_data && Array.isArray(merged.top_video_data.value) && merged.top_video_data.value.length)
                                    );
                                    if (!alreadyHasVids) {
                                        if (!targetOid) return {ok: false, no_oid: true, profile: merged};
                                        // Only call `marketplace/profile` with 1 single `[5]` when videos were not already returned by `find`!
                                        const ptList = p.videos_only ? [[5]] : [[1], [2], [3], [5]];
                                        for (const pt of ptList) {
                                            const r = await postFast('/api/v1/oec/affiliate/creator/marketplace/profile', {
                                                creator_oec_id: targetOid, profile_types: pt
                                            });
                                            if (r && r.session_logged_out) return {session_logged_out: true, profile: merged};
                                            if (r && r.captcha) return {captcha: true, profile: merged};
                                            const cp = (r && r.creator_profile) || {};
                                            for (const [k, v] of Object.entries(cp)) merged[k] = v;
                                        }
                                    }
                                    return {ok: true, resolved_oid: targetOid, one_call_hit: alreadyHasVids, profile: merged};
                                }""",
                                {"shop_id": browser_shop_id, "oid": oid, "handle": hk, "videos_only": bool(cur.get("official_profile_enriched"))},
                                    )
                                except Exception as _eval_exc:
                                    # RSI self-heal: recover cleanly if TikTok SPA triggers a mid-loop navigation redirect!
                                    if "Execution context was destroyed" in str(_eval_exc) or "navigation" in str(_eval_exc).lower():
                                        try:
                                            pg.goto(aff_home_url, wait_until="domcontentloaded", timeout=30000)
                                            pg.wait_for_timeout(1800)
                                            if is_c:
                                                gncn.assert_safe_url(pg.url)
                                        except Exception:
                                            pass
                                        prof_res = None
                                        continue
                                    raise
                                if isinstance(prof_res, dict) and (prof_res.get("session_logged_out") or prof_res.get("captcha") or prof_res.get("profile")):
                                    break
                                time.sleep(1.2)

                            if isinstance(prof_res, dict) and prof_res.get("session_logged_out"):
                                stage2_stop_reason = "session_logged_out"
                                rem_n = max(0, len(deep_queue) - deep_done)
                                stage2_stop_msg = f"Chrome {cdp_port} 达人联盟登录态失效（非 API 限制），已安全停手；重新登录 Chrome {cdp_port} 后点一键同步补拉剩余 {rem_n} 位视频！"
                                print(f"  [SESSION LOGGED OUT] Stage 2 @{handle} Chrome {cdp_port} auth expired, kept {deep_done} videos.", flush=True)
                                break
                            if isinstance(prof_res, dict) and prof_res.get("captcha"):
                                captcha_hit_during_s2 = True
                                stage2_stop_reason = "captcha_stopped"
                                rem_n = max(0, len(deep_queue) - deep_done)
                                stage2_stop_msg = f"Chrome {cdp_port} 网页拉片至 @{handle} 时触发短时滑块（官方 P0 API 正常，0 绕过停手），已保存 {deep_done} 位；稍等几分钟或轻划后点一键同步续拉剩余 {rem_n} 位！"
                                print(f"  [CAPTCHA STOP] Stage 2 @{handle} 触发滑块，保留全部 {len(stage1_map)} 位及已深挖 {deep_done} 位视频", flush=True)
                                break
                            if isinstance(prof_res, dict) and prof_res.get("resolved_oid"):
                                cur["creator_oec_id"] = str(prof_res["resolved_oid"])

                            p_obj = (prof_res.get("profile") or {}) if isinstance(prof_res, dict) else {}
                            if not p_obj:
                                # Cleanly confirmed 0 public marketplace videos (not captcha!) -> mark deep_audited so card doesn't stay stuck on manual button!
                                cur["deep_audited"] = True
                                cur["profile_fetched"] = True
                                cur["confirmed_zero_videos"] = True
                                _attach_saved_vision_review(cur, shop_key, vr_map_s2)
                                stage1_map[hk] = score_applicant_v4(cur, cfg)
                                deep_done += 1
                                if deep_done % 2 == 0:
                                    _persist_shop_snapshot(shop_key, shop_id, total_api, list(stage1_map.values()), cfg)
                                time.sleep(_stage2_human_pace_sleep(idx))
                                continue

                            cur = _apply_profile_to_applicant(
                                cur, p_obj, shop_key,
                                max_videos_per_creator=max_videos_per_creator,
                                download_videos=download_videos,
                            )
                            if not (cur.get("videos") or []):
                                cur["confirmed_zero_videos"] = True
                            _attach_saved_vision_review(cur, shop_key, vr_map_s2)
                            stage1_map[hk] = score_applicant_v4(cur, cfg)
                            # Persist to shared cross-shop video cache so C-shop & future runs get instant 0-call hits!
                            if cur.get("videos"):
                                sc = _load_shared_video_cache()
                                sc[hk] = {
                                    "creator_oec_id": cur.get("creator_oec_id", ""),
                                    "videos": cur.get("videos", []),
                                    "mcn_name": cur.get("mcn_name", ""),
                                    "sample_credit_total_score": cur.get("sample_credit_total_score", 0),
                                    "sample_credit_content_quality_score": cur.get("sample_credit_content_quality_score", 0),
                                    "updated_at_vn": _now_vn(),
                                }
                                _save_shared_video_cache(sc)
                            deep_done += 1
                            sc = stage1_map[hk]
                            print(
                                f"  [S2 {idx:02d}/{len(deep_queue):02d}] @{handle:18s} | {sc['tier_label']} {sc['total_score']:2d}分 | "
                                f"vGMV={sc['video_gmv_vnd']//1_000_000}M/{sc['total_gmv_vnd']//1_000_000}M | vids={len(sc['videos'])} | MCN={sc['mcn_name'] or '-'}",
                                flush=True,
                            )
                            if deep_done % 2 == 0:
                                _persist_shop_snapshot(shop_key, shop_id, total_api, list(stage1_map.values()), cfg)
                            time.sleep(_stage2_human_pace_sleep(idx))

                    final_summary = _persist_shop_snapshot(
                        shop_key, shop_id, total_api, list(stage1_map.values()), cfg,
                        stage2_meta={
                            "status": stage2_stop_reason,
                            "port": cdp_port,
                            "message": stage2_stop_msg or "Stage 2 慢稳拉片正常完成",
                        },
                    )
                finally:
                    try:
                        pg.close()
                    except Exception:
                        pass

        # ---------------- STAGE 3: AUTO V5 GPU TELEMETRY + V6 FULL-VIDEO SEMANTIC SELLABILITY AUDIT ----------------
        # Run OUTSIDE CDP lock so browser is freed immediately while Stage 3A (4080 GPU) + Stage 3B (V6 Gemini full-video) audit every MP4!
        v5_audited_vids = 0
        if auto_v5_gpu_audit:
            try:
                _SYNC_STATE.update({
                    "message": "Stage 3A：缺失视频已拉取完毕！正提取全片音画基础指标与越语口播...",
                    "progress": 0,
                    "total": len(stage1_map),
                })
                import viral_dna_scoring_v5 as v5_mod
                def _v5_prog(done_i: int, tot_n: int, handle_i: str) -> None:
                    _SYNC_STATE["progress"] = done_i
                    _SYNC_STATE["total"] = tot_n
                    _SYNC_STATE["message"] = f"Stage 3A 基础音画体检 ({done_i}/{tot_n}) @{handle_i}..."
                v5_res = v5_mod.enrich_and_rescore_shop_v5(shop_key, run_gpu_asr=True, run_v6_semantic=False, progress_cb=_v5_prog)
                if isinstance(v5_res, dict) and v5_res.get("ok"):
                    final_summary = v5_res.get("summary") or final_summary
                    v5_audited_vids = int(v5_res.get("audited_videos") or 0)
            except Exception as _v5_exc:
                print(f"[STAGE 3A V5 WARN] {_v5_exc}", flush=True)
            try:
                v6_prov = str(cfg.get("v6_audit_provider") or "api_first")
                _SYNC_STATE.update({
                    "message": (
                        "Stage 3B [方案A·0API费]：正本地生成 9 帧全片图 + 4080 越语全稿并加入套餐自动审片队列..."
                        if v6_prov == "agent_only"
                        else "Stage 3B [优先API·省8倍模式]：正跑 V6 全片语义审片（遇 429 自动转方案A套餐队列兜底）..."
                    ),
                    "progress": 0,
                    "total": max(1, v5_audited_vids),
                })
                import sample_video_semantic_v6 as v6_mod
                def _v6_prog(done_i: int, tot_n: int, handle_i: str) -> None:
                    _SYNC_STATE["progress"] = done_i
                    _SYNC_STATE["total"] = tot_n
                    _SYNC_STATE["message"] = f"Stage 3B V6全片语义审片 ({done_i}/{tot_n}) @{handle_i}..."
                v6_res = v6_mod.enrich_and_rescore_shop_v6(shop_key, max_workers=6, provider=v6_prov, progress_cb=_v6_prog)
                if isinstance(v6_res, dict) and v6_res.get("ok"):
                    final_summary = v6_res.get("summary") or final_summary
            except Exception as _v6_exc:
                print(f"[STAGE 3B V6 WARN] {_v6_exc}", flush=True)

        cap_note = "（中途遇短时滑块已安全熔断，可稍后再点补齐剩余）" if captcha_hit_during_s2 else ""
        _SYNC_STATE.update({
            "running": False,
            "finished_at_vn": _now_vn(),
            "message": f"全部完成！已自动同步+补拉视频+V6全片审片 {len(stage1_map)}/{total_api} 位（🟢{final_summary['green_count']} / 🟡{final_summary['yellow_count']} / 🔴{final_summary['red_count']}）{cap_note}",
        })
        return {
            "ok": True,
            "shop_key": shop_key,
            "total_api": total_api,
            "summary": final_summary,
            "synced_count": len(stage1_map),
            "v5_audited_videos": v5_audited_vids,
            "captcha_stopped": captcha_hit_during_s2,
        }
    except Exception as exc:
        _SYNC_STATE.update({"running": False, "last_error": str(exc)[:240], "message": f"同步失败：{str(exc)[:140]}"})
        return {"ok": False, "error": str(exc)[:240]}


def _apply_profile_to_applicant(
    cur: dict[str, Any],
    p_obj: dict[str, Any],
    shop_key: str,
    max_videos_per_creator: int = 2,
    download_videos: bool = True,
) -> dict[str, Any]:
    """Merge official `marketplace/profile` 107 fields + download playable MP4s & 4-frame strips."""
    handle = str(cur.get("handle") or "")
    raw_vids = _gv(p_obj, "ec_top_video_data") or _gv(p_obj, "top_video_data") or []
    if not isinstance(raw_vids, list):
        raw_vids = []
    chosen_vids = raw_vids[: max(1, int(max_videos_per_creator))]
    media_results: dict[int, dict[str, Any]] = {}
    if download_videos and chosen_vids:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(chosen_vids))) as dl_pool:
            dl_futs = {}
            for vi_idx, v in enumerate(chosen_vids):
                vo = v.get("video") or {}
                play_url = ""
                for vinf in (vo.get("video_infos") or []):
                    u = vinf.get("main_url") or vinf.get("backup_url") or ""
                    if u:
                        play_url = u
                        break
                if play_url:
                    dl_futs[dl_pool.submit(_download_and_strip_video, play_url, shop_key, handle, vi_idx, float(vo.get("duration") or 0))] = vi_idx
            for fut in concurrent.futures.as_completed(dl_futs):
                vi_idx = dl_futs[fut]
                try:
                    media_results[vi_idx] = fut.result()
                except Exception:
                    pass

    vid_entries: list[dict[str, Any]] = []
    for vi_idx, v in enumerate(chosen_vids):
        vo = v.get("video") or {}
        dur_s = float(vo.get("duration") or 0)
        prods = [str(pr.get("name") or "")[:65] for pr in (v.get("video_products") or []) if pr.get("name")]
        media_info = media_results.get(
            vi_idx,
            {"local_mp4_url": "", "local_strip_url": "", "visual_audit": {"ok": False, "visual_tag": "SKIPPED", "is_screen_recording": False, "is_dark_low_effort": False}},
        )
        vid_entries.append({
            "item_id": str(v.get("item_id") or ""),
            "title": str(v.get("name") or "")[:95],
            "duration_s": round(dur_s, 1),
            "play_cnt": _to_int(v.get("play_cnt"), 0),
            "like_cnt": _to_int(v.get("like_cnt"), 0),
            "comment_cnt": _to_int(v.get("comment_cnt"), 0),
            "products": prods,
            "cover_url": str(vo.get("post_url") or ""),
            "local_mp4_url": media_info["local_mp4_url"],
            "local_strip_url": media_info["local_strip_url"],
            "visual_audit": media_info["visual_audit"],
        })

    cats_raw = _gv(p_obj, "category") or []
    cats = [str(x.get("name") if isinstance(x, dict) else x) for x in (cats_raw if isinstance(cats_raw, list) else []) if x]
    av_obj = _gv(p_obj, "avatar") or {}
    av_url = str(av_obj["thumb_url_list"][0]) if isinstance(av_obj, dict) and av_obj.get("thumb_url_list") else cur.get("avatar_url", "")

    out = dict(cur)
    out.update({
        "nickname": str(_gv(p_obj, "nickname") or cur.get("nickname") or handle),
        "avatar_url": av_url,
        "bio": str(_gv(p_obj, "bio") or cur.get("bio") or "")[:160],
        "followers": _to_int(_gv(p_obj, "follower_cnt"), cur.get("followers")),
        "mcn_name": str(_gv(p_obj, "bounded_partner_name_offline") or _gv(p_obj, "creator_bind_mcn_name") or cur.get("mcn_name") or "").strip(),
        "categories": cats or list(cur.get("categories") or []),
        "total_gmv_vnd": _parse_money_vnd(_gv(p_obj, "med_gmv_revenue")) or int(cur.get("total_gmv_vnd") or 0),
        "video_gmv_vnd": _parse_money_vnd(_gv(p_obj, "video_gmv")) or int(cur.get("video_gmv_vnd") or 0),
        "live_gmv_vnd": _parse_money_vnd(_gv(p_obj, "live_gmv")) or int(cur.get("live_gmv_vnd") or 0),
        "ec_video_gpm_vnd": _parse_money_vnd(_gv(p_obj, "ec_video_gpm")) or int(cur.get("ec_video_gpm_vnd") or 0),
        "units_sold": _to_int(_gv(p_obj, "units_sold"), cur.get("units_sold")),
        "fulfillment_rate_pct": _parse_fulfillment_pct(None, _gv(p_obj, "sample_fulfillment_rate")) or cur.get("fulfillment_rate_pct"),
        "sample_credit_total_score": _to_int(_gv(p_obj, "sample_credit_total_score"), cur.get("sample_credit_total_score")),
        "sample_credit_content_quality_score": _to_int(_gv(p_obj, "sample_credit_content_quality_score"), cur.get("sample_credit_content_quality_score")),
        "sample_credit_sales_ability_score": _to_int(_gv(p_obj, "sample_credit_sales_ability_score"), cur.get("sample_credit_sales_ability_score")),
        "sample_credit_fulfillment_score": _to_int(_gv(p_obj, "sample_credit_fulfillment_score"), cur.get("sample_credit_fulfillment_score")),
        "ec_video_publish_cnt_30d": _to_int(_gv(p_obj, "ec_video_publish_cnt_30d"), cur.get("ec_video_publish_cnt_30d")),
        "video_publish_cnt_30d": _to_int(_gv(p_obj, "video_publish_cnt_30d"), cur.get("video_publish_cnt_30d")),
        "ec_video_med_view_cnt": _to_int(_gv(p_obj, "ec_video_med_view_cnt"), cur.get("ec_video_med_view_cnt")),
        "videos": vid_entries or list(cur.get("videos") or []),
        "deep_audited": True,
        "profile_fetched": True,
    })
    return out


def deep_audit_one_creator(shop_key: str, handle: str, max_videos: int = 2) -> dict[str, Any]:
    """On-demand single-creator video fetch (<5s, uses `creator_oec_id` directly — 0 `search/creator`, 0 CAPTCHA bypass)."""
    hk = str(handle or "").strip().lstrip("@").lower()
    if not hk:
        return {"ok": False, "error": "缺少达人 handle"}

    cfg = load_config()
    snap = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
    srec = (snap.get("shops") or {}).get(shop_key) or {}
    apps = list(srec.get("applicants") or [])
    target_idx = next((i for i, a in enumerate(apps) if str(a.get("handle") or "").lower() == hk), -1)
    if target_idx < 0:
        return {"ok": False, "error": f"当前待审池中未找到 @{hk}"}
    cur = dict(apps[target_idx])
    sc_cache = _load_shared_video_cache()
    if hk in sc_cache and (sc_cache[hk].get("videos") or []):
        # Instant 0.00s cross-shop cache hit!
        cur["videos"] = list(sc_cache[hk]["videos"])
        cur["creator_oec_id"] = cur.get("creator_oec_id") or str(sc_cache[hk].get("creator_oec_id") or "")
        cur["mcn_name"] = cur.get("mcn_name") or str(sc_cache[hk].get("mcn_name") or "")
        cur["deep_audited"] = True
        cur["profile_fetched"] = True
        scored = score_applicant_v4(cur, cfg)
        apps[target_idx] = scored
        summary = _persist_shop_snapshot(shop_key, str(srec.get("shop_id") or (C_SHOP_ID if shop_key == "c_shop" else B_SHOP_ID)), int(srec.get("total_api_pending") or len(apps)), apps, cfg)
        return {"ok": True, "cached": True, "applicant": scored, "summary": summary, "videos_found": len(scored.get("videos") or [])}

    oid = str(cur.get("creator_oec_id") or (sc_cache.get(hk) or {}).get("creator_oec_id") or "").strip()

    from playwright.sync_api import sync_playwright
    from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, has_captcha
    import gncn_affiliate_and_zalo_outreach as gncn

    shop_id, cdp_port, is_c = _resolve_shop_runtime(shop_key, prefer_clean_video_port=True)
    # Step A (0 CAPTCHA): Enrich financial/short-video DNA via Official 202508 API first!
    if cur.get("creator_open_id") and not cur.get("official_profile_enriched"):
        det = _enrich_creator_via_official_202508(shop_key, str(cur["creator_open_id"]))
        if det:
            gmv_amt = _money_obj_to_vnd(det.get("gmv")) or int(cur.get("total_gmv_vnd") or 0)
            vid_gmv = _money_obj_to_vnd(det.get("video_gmv")) or int(cur.get("video_gmv_vnd") or 0)
            cur.update({
                "total_gmv_vnd": gmv_amt,
                "video_gmv_vnd": vid_gmv,
                "ec_video_gpm_vnd": _money_obj_to_vnd(det.get("video_gpm") or det.get("gpm")) or int(cur.get("ec_video_gpm_vnd") or 0),
                "units_sold": _to_int(det.get("units_sold"), cur.get("units_sold")),
                "ec_video_publish_cnt_30d": _to_int(det.get("ec_video_count"), cur.get("ec_video_publish_cnt_30d")),
                "ec_video_med_view_cnt": _to_int(det.get("avg_ec_video_play_count"), cur.get("ec_video_med_view_cnt")),
                "official_profile_enriched": True,
            })

    aff_home_url = f"https://affiliate.tiktok.com/affiliate/assets/quota/overview?shop_region=VN&shop_id={shop_id}"
    if is_c:
        gncn.assert_safe_url(aff_home_url)

    with acquire_cdp_lock("SAMPLE_AUDIT_V4_ONE", wait_timeout_s=45, port=cdp_port):
        if not is_c:
            ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as pw:
            br = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            pg = ctx.new_page()
            try:
                pg.goto(aff_home_url, wait_until="domcontentloaded", timeout=35000)
                pg.wait_for_timeout(1800)
                if is_c:
                    gncn.assert_safe_url(pg.url)
                if has_captcha(pg):
                    return {"ok": False, "captcha": True, "error": "浏览器当前弹出滑块验证，已安全停手（0 绕过）；请在对应浏览器轻划一下或稍等几分钟再点单独拉片！"}
                prof_res = pg.evaluate(
                    """async (p) => {
                        const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${p.shop_id}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                        const hasCap = () => {
                            const t = (document.body && document.body.innerText) || '';
                            return t.includes('请完成下列验证后继续') || t.includes('拖动滑块');
                        };
                        async function postFast(path, body) {
                            if (hasCap()) return {captcha: true};
                            const ctl = new AbortController();
                            let done = false;
                            const fp = (async () => {
                                try {
                                    const r = await fetch(path + '?' + q, {
                                        method: 'POST', credentials: 'include',
                                        headers: {'content-type': 'application/json'},
                                        body: JSON.stringify(body), signal: ctl.signal
                                    });
                                    return await r.json();
                                } catch (e) { return {err: String(e)}; }
                            })();
                            const wp = new Promise((resolve) => {
                                const st = Date.now();
                                const iv = setInterval(() => {
                                    if (done) { clearInterval(iv); return; }
                                    if (hasCap()) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({captcha: true}); return; }
                                    if (Date.now() - st >= 9000) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({timeout: true}); }
                                }, 350);
                            });
                            try { return await Promise.race([fp, wp]); } finally { done = true; }
                        }
                        const merged = {};
                        let targetOid = p.oid || '';
                        // V4.3.1 TRUE 1-CALL ENGINE: `marketplace/find` (`size: 20, query_type: 1`) returns ALL 68 fields + playable MP4 `top_video_data` in 1 SINGLE CALL!
                        if (!targetOid && p.handle) {
                            const sr = await postFast('/api/v1/oec/affiliate/creator/marketplace/find', {
                                query: p.handle, query_type: 1, pagination: {size: 20, page: 0}
                            });
                            if (sr && sr.captcha) return {captcha: true, profile: merged};
                            const lst = (sr && sr.creator_profile_list) || [];
                            const hit = lst.find(x => String((x.handle && x.handle.value) || '').toLowerCase() === p.handle.toLowerCase()) || lst[0];
                            if (hit) {
                                if (hit.creator_oecuid && hit.creator_oecuid.value) targetOid = String(hit.creator_oecuid.value);
                                for (const [k, v] of Object.entries(hit)) merged[k] = v;
                            }
                        }
                        const alreadyHasVids = Boolean(
                            (merged.ec_top_video_data && Array.isArray(merged.ec_top_video_data.value) && merged.ec_top_video_data.value.length) ||
                            (merged.top_video_data && Array.isArray(merged.top_video_data.value) && merged.top_video_data.value.length)
                        );
                        if (!alreadyHasVids) {
                            if (!targetOid) return {ok: false, no_oid: true, profile: merged};
                            const ptList = p.videos_only ? [[5]] : [[1], [2], [3], [5]];
                            for (const pt of ptList) {
                                const r = await postFast('/api/v1/oec/affiliate/creator/marketplace/profile', {
                                    creator_oec_id: targetOid, profile_types: pt
                                });
                                if (r && r.captcha) return {captcha: true, profile: merged};
                                const cp = (r && r.creator_profile) || {};
                                for (const [k, v] of Object.entries(cp)) merged[k] = v;
                            }
                        }
                        return {ok: true, resolved_oid: targetOid, one_call_hit: alreadyHasVids, profile: merged};
                    }""",
                    {"shop_id": shop_id, "oid": oid, "handle": hk, "videos_only": bool(cur.get("official_profile_enriched"))},
                )
            finally:
                try:
                    pg.close()
                except Exception:
                    pass

    if isinstance(prof_res, dict) and prof_res.get("captcha"):
        return {"ok": False, "captcha": True, "error": "拉取视频时触发短时滑块验证，已安全停手（0 绕过）；请在浏览器轻划验证后重试！"}
    if isinstance(prof_res, dict) and prof_res.get("resolved_oid"):
        cur["creator_oec_id"] = str(prof_res["resolved_oid"])
    p_obj = (prof_res.get("profile") or {}) if isinstance(prof_res, dict) else {}
    if not p_obj:
        return {"ok": False, "error": "暂未返回达人档案（可能触发了短时限流，请稍后再试）"}

    enriched = _apply_profile_to_applicant(cur, p_obj, shop_key, max_videos_per_creator=max_videos, download_videos=True)
    if enriched.get("videos"):
        try:
            import sample_video_semantic_v6 as v6_mod
            enriched = v6_mod.audit_applicant_videos_v6(enriched, shop_key)
        except Exception as _v6_one_exc:
            print(f"[DEEP_ONE V6 WARN] @{hk}: {_v6_one_exc}", flush=True)
        sc_cache[hk] = {
            "creator_oec_id": enriched.get("creator_oec_id", ""),
            "videos": enriched.get("videos", []),
            "mcn_name": enriched.get("mcn_name", ""),
            "sample_credit_total_score": enriched.get("sample_credit_total_score", 0),
            "sample_credit_content_quality_score": enriched.get("sample_credit_content_quality_score", 0),
            "updated_at_vn": _now_vn(),
        }
        _save_shared_video_cache(sc_cache)
    scored = score_applicant_v4(enriched, cfg)
    apps[target_idx] = scored
    summary = _persist_shop_snapshot(shop_key, shop_id, int(srec.get("total_api_pending") or len(apps)), apps, cfg)
    return {"ok": True, "applicant": scored, "summary": summary, "videos_found": len(scored.get("videos") or [])}


def _guess_sku_name_from_pid(pid: str) -> str:
    m = {
        "1739046218178463118": "#01B 浴室玻璃水垢魔力擦",
        "1739317132773983705": "#01B 浴室玻璃水垢魔力擦 (C店)",
        "1739227277968115086": "#N8 纳米玻璃脱毛器",
        "1739316723105105369": "#N8 纳米玻璃脱毛器 (C店)",
        "1739046694427854222": "#06 透灰高颅顶魔力梳",
        "1739317249046185433": "#06 透灰高颅顶魔力梳 (C店)",
        "1739046736000812430": "#04 PU身体乳涂抹扑",
        "1739317419875796441": "#04 PU身体乳涂抹扑 (C店)",
        "1739046797641680270": "#14 合金硬毛缝隙刷",
        "1739317084282324441": "#14 合金硬毛缝隙刷 (C店)",
        "1739412889486132622": "#07 不锈钢Y字削皮刀",
        "1739317285828134361": "#07 不锈钢Y字削皮刀 (C店)",
        "1738967337902704014": "7mm迷你笔记本支架",
        "1738679748299097486": "银丝洗碗布",
        "1738967422904927630": "椭圆带手带洗脸扑",
        "1738703397814371726": "双头修眉刀",
    }
    return m.get(str(pid or ""), f"商品 {pid}" if pid else "待确认申请商品")


def start_async_sync(
    shop_key: str = "b_shop",
    max_creators: int = 150,
    max_videos_per_creator: int = 2,
    max_deep_audit: int = 200,
    auto_v5_gpu_audit: bool = True,
) -> dict[str, Any]:
    if _SYNC_STATE.get("running"):
        return {"ok": False, "error": "已有同步任务正在运行，请稍候", "sync_state": dict(_SYNC_STATE)}
    t = threading.Thread(
        target=sync_pending_samples,
        kwargs={
            "shop_key": shop_key,
            "max_creators": max_creators,
            "max_videos_per_creator": max_videos_per_creator,
            "download_videos": True,
            "max_deep_audit": max_deep_audit,
            "auto_v5_gpu_audit": auto_v5_gpu_audit,
        },
        daemon=True,
    )
    t.start()
    return {"ok": True, "started": True, "shop_key": shop_key}


def get_dashboard_state(shop_key: str = "b_shop") -> dict[str, Any]:
    cfg = load_config()
    snap = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
    srec = (snap.get("shops") or {}).get(shop_key) or {
        "shop_key": shop_key,
        "shop_id": C_SHOP_ID if shop_key == "c_shop" else B_SHOP_ID,
        "synced_at_vn": "",
        "total_api_pending": 0,
        "synced_count": 0,
        "summary": _summarize_applicants([], cfg, shop_key),
        "applicants": [],
    }
    dlog = _load_json(DECISIONS_LOG_PATH, []) or []
    recent_decisions = [e for e in dlog if isinstance(e, dict) and e.get("shop") == shop_key][-15:]
    try:
        import sample_video_semantic_v6 as v6_mod
        pending_q = v6_mod.get_pending_agent_queue_summary(shop_key)
    except Exception:
        pending_q = {"b_shop_pending": 0, "c_shop_pending": 0, "total_pending": 0, "shop_pending": 0, "updated_at_vn": ""}
    return {
        "ok": True,
        "shop_key": shop_key,
        "shop_name": "Góc Nhà Của Nàng (C店·0广告)" if shop_key == "c_shop" else "Kim Cát Tâm Điện (B店)",
        "ads_touched": False,
        "config": cfg,
        "v6_plan_a_queue": pending_q,
        "sync_state": dict(_SYNC_STATE),
        "data": srec,
        "recent_decisions": list(reversed(recent_decisions)),
    }


def execute_boss_batch_decisions(
    shop_key: str,
    approve_handles: list[str],
    reject_handles: list[str],
    *,
    confirmed_by_boss: bool = False,
) -> dict[str, Any]:
    """Execute Boss-confirmed batch Approve / Reject on TikTok Seller Center Sample Request page
    with mandatory post-reload server verification! NEVER runs without `confirmed_by_boss=True`."""
    if not confirmed_by_boss:
        raise PermissionError("模式 A 安全锁：必须由老板在独立样品审核台勾选并确认 (confirmed_by_boss=True) 才允许执行批样/拒样！")

    app_set = {str(h).strip().lstrip("@").lower() for h in (approve_handles or []) if str(h).strip()}
    rej_set = {str(h).strip().lstrip("@").lower() for h in (reject_handles or []) if str(h).strip()} - app_set
    if not app_set and not rej_set:
        return {"ok": False, "error": "未勾选任何待处理达人"}

    from playwright.sync_api import sync_playwright
    from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, has_captcha
    import gncn_affiliate_and_zalo_outreach as gncn

    cfg = load_config()

    # ---------------- ZERO-CAPTCHA OFFICIAL P0 API EXECUTE PATH (B-SHOP & C-SHOP · `202507` INSTANT <1s!) ----------------
    if shop_key in ("b_shop", "c_shop"):
        try:
            t_exec0 = time.time()
            if shop_key == "c_shop":
                import c_shop_official_api as _api_mod
                _is_auth = bool((_api_mod.get_c_shop_api_status().get("p0_console_samples") or {}).get("authorized"))
                _fetch_all = _api_mod.get_all_c_pending_sample_applications
                _fast_count = _api_mod.get_c_pending_sample_count_fast
                _review_one = _api_mod.review_c_sample_application
            else:
                import b_shop_p0_official_api as _api_mod
                _is_auth = bool(_api_mod.get_b_shop_p0_status().get("authorized"))
                _fetch_all = _api_mod.get_all_b_pending_sample_applications
                _fast_count = _api_mod.get_b_pending_sample_count_fast
                _review_one = _api_mod.review_b_sample_application

            if _is_auth:
                snap_cur = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
                srec_cur = (snap_cur.get("shops") or {}).get(shop_key) or {}
                cur_apps = list(srec_cur.get("applicants") or [])
                by_hk = {str(a.get("handle") or "").lower(): a for a in cur_apps if a.get("handle")}
                if any(not (by_hk.get(h) or {}).get("application_ids") for h in (app_set | rej_set)):
                    fresh_res = _fetch_all(max_pages=10)
                    if fresh_res.get("ok"):
                        for item in (fresh_res.get("sample_applications") or []):
                            u = str(((item.get("creator") or {}).get("username")) or "").strip().lstrip("@").lower()
                            aid = str(item.get("id") or "").strip()
                            if u and aid:
                                by_hk.setdefault(u, {"handle": u, "application_ids": []}).setdefault("application_ids", [])
                                if aid not in by_hk[u]["application_ids"]:
                                    by_hk[u]["application_ids"].append(aid)

                # Batch-safe: act instantly on every handle that HAS an application_id via Official API;
                # handles missing an id are reported as skipped (never drags a 190-person batch into the slow browser path!)
                skipped_no_id = sorted(h for h in (app_set | rej_set) if not (by_hk.get(h) or {}).get("application_ids"))
                if skipped_no_id and len(skipped_no_id) < len(app_set | rej_set):
                    app_set = app_set - set(skipped_no_id)
                    rej_set = rej_set - set(skipped_no_id)
                if all((by_hk.get(h) or {}).get("application_ids") for h in (app_set | rej_set)):
                    before_pending = int(srec_cur.get("total_api_pending") or len(cur_apps))
                    approved_done_api: list[str] = []
                    rejected_done_api: list[str] = []
                    api_errors: list[str] = []

                    # Parallel batch review via Official `202507` API (~0.5s single / ~1.0s batch!)
                    tasks: list[tuple[str, str, str]] = []
                    for h in sorted(app_set):
                        for aid in list((by_hk.get(h) or {}).get("application_ids") or []):
                            tasks.append((h, aid, "APPROVE"))
                    for h in sorted(rej_set):
                        for aid in list((by_hk.get(h) or {}).get("application_ids") or []):
                            tasks.append((h, aid, "REJECT"))

                    ok_by_handle: dict[tuple[str, str], bool] = {}
                    acted_app_cnt = 0
                    with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, max(1, len(tasks)))) as ex_pool:
                        futs = {
                            ex_pool.submit(_review_one, aid, act, confirmed_by_boss=True): (h, aid, act)
                            for (h, aid, act) in tasks
                        }
                        for fut in concurrent.futures.as_completed(futs):
                            h, aid, act = futs[fut]
                            try:
                                rr = fut.result()
                            except Exception as _re:
                                rr = {"ok": False, "message": str(_re)}
                            if rr.get("ok"):
                                ok_by_handle[(h, act)] = True
                                acted_app_cnt += 1
                            else:
                                api_errors.append(f"@{h}({aid}): {rr.get('message') or rr.get('code')}")

                    approved_done_api = [h for h in sorted(app_set) if ok_by_handle.get((h, "APPROVE"))]
                    rejected_done_api = [h for h in sorted(rej_set) if ok_by_handle.get((h, "REJECT"))]

                    # TikTok's 202507 `code == 0` IS the authoritative commit confirmation!
                    # Avoid blocking 3s on TikTok's ES eventual-consistency index (which previously returned stale `92 -> 92`!);
                    # immediately decrement accurately AND reconcile live ES total_count quietly 4s later in background!
                    after_pending = max(0, before_pending - acted_app_cnt)

                    def _bg_reconcile_es_count(_sk=shop_key, _fn=_fast_count):
                        try:
                            live_cnt = _fn()
                            if live_cnt is not None:
                                with _LOCK:
                                    sn = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
                                    sr = (sn.get("shops") or {}).get(_sk)
                                    if isinstance(sr, dict):
                                        sr["total_api_pending"] = int(live_cnt)
                                        _save_json(SNAPSHOT_PATH, sn)
                        except Exception:
                            pass

                    if acted_app_cnt > 0:
                        threading.Timer(4.0, _bg_reconcile_es_count).start()

                    elapsed_ms = int(round((time.time() - t_exec0) * 1000))
                    unit_cost = float(cfg.get("unit_sample_cost_rmb") or 7.5)
                    entry = {
                        "ts_vn": _now_vn(),
                        "shop": shop_key,
                        "via": "OFFICIAL_TIKTOK_SHOP_P0_API_202507",
                        "elapsed_ms": elapsed_ms,
                        "confirmed_by_boss": True,
                        "approved_handles": approved_done_api,
                        "rejected_handles": rejected_done_api,
                        "before_pending": before_pending,
                        "after_pending": after_pending,
                        "spent_rmb": round(len(approved_done_api) * unit_cost, 1),
                        "saved_rmb": round(len(rejected_done_api) * unit_cost, 1),
                        "api_errors": api_errors[:5],
                        "skipped_no_application_id": skipped_no_id[:50],
                    }
                    with _LOCK:
                        dlog = _load_json(DECISIONS_LOG_PATH, []) or []
                        dlog.append(entry)
                        _save_json(DECISIONS_LOG_PATH, dlog[-300:])
                        acted = set(approved_done_api) | set(rejected_done_api)
                        if acted:
                            snap2 = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
                            srec2 = (snap2.get("shops") or {}).get(shop_key)
                            if isinstance(srec2, dict) and isinstance(srec2.get("applicants"), list):
                                srec2["applicants"] = [a for a in srec2["applicants"] if str(a.get("handle") or "").lower() not in acted]
                                srec2["synced_count"] = len(srec2["applicants"])
                                srec2["total_api_pending"] = int(after_pending)
                                srec2["summary"] = _summarize_applicants(srec2["applicants"], cfg, shop_key)
                                _save_json(SNAPSHOT_PATH, snap2)
                    # Auto-enroll all Boss-approved creators into V5 Sample-to-Ads ROI Outcome Cohort Ledger!
                    if approved_done_api:
                        try:
                            import sample_outcome_tracker as _sot
                            _approved_recs = [by_hk.get(h) or {"handle": h} for h in approved_done_api]
                            _sot.enroll_approved_creators(
                                shop_key,
                                _approved_recs,
                                unit_sample_cost_rmb=unit_cost,
                                approved_at_vn=entry["ts_vn"],
                                source_tag="BOSS_AUDIT_UI_V5",
                            )
                        except Exception as _enr_exc:
                            print(f"[SAMPLE_OUTCOME_ENROLL WARN] {_enr_exc}", flush=True)
                    if not approved_done_api and not rejected_done_api and api_errors:
                        return {"ok": False, "error": "官方 API 审核返回异常：" + " | ".join(api_errors[:3]), **entry}
                    return {"ok": True, **entry}
        except Exception as _api_exc:
            print(f"[SAMPLE_AUDIT_V4] Official {shop_key} P0 execute fallback to browser: {_api_exc}", flush=True)

    shop_id, cdp_port, is_c = _resolve_shop_runtime(shop_key)
    sample_url = f"https://seller-vn.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={shop_id}"
    if is_c:
        gncn.assert_safe_url(sample_url)

    approved_done: list[str] = []
    rejected_done: list[str] = []

    with acquire_cdp_lock("SAMPLE_AUDIT_V4_EXECUTE", wait_timeout_s=180, port=cdp_port):
        if not is_c:
            ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as pw:
            br = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            pg = ctx.new_page()
            pg.set_viewport_size({"width": 1600, "height": 1000})
            try:
                pg.goto(sample_url, wait_until="domcontentloaded", timeout=45000)
                if is_c:
                    gncn.assert_safe_url(pg.url)
                pg.wait_for_timeout(4500)
                if has_captcha(pg):
                    return {"ok": False, "error": "样品页触发滑块，已零绕过停止执行"}

                def _read_pending_count() -> int | None:
                    txt = pg.inner_text("body")
                    m = re.search(r"(?:待审核|To Review|Chờ duyệt)\s*(\d+)", txt, re.I)
                    return int(m.group(1)) if m else None

                before_pending = _read_pending_count()

                def _select_and_act(targets: set[str], action_kind: str) -> list[str]:
                    if not targets:
                        return []
                    # Tick matching visible row checkboxes by Y-alignment with creator handles
                    matched = pg.evaluate(
                        """(tlist) => {
                            const tset = new Set(tlist);
                            const hYs = [];
                            for (const el of document.querySelectorAll('span, div, a, p')) {
                                if (el.children.length > 0) continue;
                                const t = (el.innerText || '').trim().toLowerCase();
                                if (!t || !tset.has(t)) continue;
                                const r = el.getBoundingClientRect();
                                if (r.width > 5 && r.height > 5 && r.x > 160 && r.x < 720) {
                                    hYs.push({handle: t, y: r.y + window.scrollY + r.height / 2});
                                }
                            }
                            const cbs = Array.from(document.querySelectorAll('input[type="checkbox"]'));
                            const picked = [];
                            const seen = new Set();
                            for (let i = 0; i < cbs.length; i++) {
                                const cb = cbs[i];
                                const r = cb.getBoundingClientRect();
                                const cy = r.y + window.scrollY + r.height / 2;
                                if (cb.disabled || r.x > 340 || cy < 250) continue;
                                let bestH = '', bestDy = 9999;
                                for (const hy of hYs) {
                                    const dy = Math.abs(hy.y - cy);
                                    if (dy < 55 && dy < bestDy) { bestDy = dy; bestH = hy.handle; }
                                }
                                if (bestH && !seen.has(bestH)) {
                                    seen.add(bestH);
                                    picked.push({idx: i, handle: bestH, checked: !!cb.checked});
                                }
                            }
                            return picked;
                        }""",
                        list(targets),
                    )
                    if not matched:
                        return []
                    for m in matched:
                        if not m["checked"]:
                            pg.evaluate(
                                """(idx) => {
                                    const cb = document.querySelectorAll('input[type="checkbox"]')[idx];
                                    if (!cb) return;
                                    const t = cb.closest('label') || cb.parentElement || cb;
                                    t.scrollIntoView({block: 'center'});
                                    t.click();
                                }""",
                                m["idx"],
                            )
                            pg.wait_for_timeout(120)
                    pg.wait_for_timeout(600)
                    aliases = (
                        ["同意", "批准", "approve", "approve all", "phê duyệt", "duyệt", "chấp nhận"]
                        if action_kind == "approve"
                        else ["拒绝", "reject", "reject all", "từ chối"]
                    )
                    clicked = pg.evaluate(
                        """(aliases) => {
                            const aset = new Set(aliases.map(x => x.toLowerCase()));
                            const cands = [];
                            for (const el of document.querySelectorAll('button, [role="button"]')) {
                                const t = (el.innerText || '').trim().toLowerCase();
                                if (aset.has(t) && !el.disabled) {
                                    const r = el.getBoundingClientRect();
                                    if (r.width > 20 && r.height > 18 && r.y > 300) {
                                        cands.push({el, y: r.y});
                                    }
                                }
                            }
                            cands.sort((a, b) => b.y - a.y);
                            if (cands.length) { cands[0].el.click(); return true; }
                            return false;
                        }""",
                        aliases,
                    )
                    if not clicked:
                        return []
                    pg.wait_for_timeout(1000)
                    # Confirm dialog if TikTok pops a secondary confirmation modal (e.g. Reject reason or Confirm)
                    pg.evaluate(
                        """(kind) => {
                            const dlgs = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
                            const dlg = dlgs[dlgs.length - 1];
                            if (!dlg) return;
                            if (kind === 'reject') {
                                const rad = dlg.querySelector('input[type="radio"], .arco-radio');
                                if (rad) rad.click();
                            }
                            const okLabels = ['确认', '确定', '提交', '同意', '拒绝', 'confirm', 'submit', 'ok', 'xác nhận'];
                            for (const b of dlg.querySelectorAll('button')) {
                                const t = (b.innerText || '').trim().toLowerCase();
                                if (okLabels.includes(t) && !b.disabled) { b.click(); break; }
                            }
                        }""",
                        action_kind,
                    )
                    pg.wait_for_timeout(2000)
                    return [m["handle"] for m in matched]

                approved_done = _select_and_act(app_set, "approve")
                if approved_done and rej_set:
                    pg.reload(wait_until="domcontentloaded", timeout=35000)
                    pg.wait_for_timeout(3500)
                rejected_done = _select_and_act(rej_set, "reject")

                # Mandatory reload verification!
                pg.reload(wait_until="domcontentloaded", timeout=35000)
                pg.wait_for_timeout(3500)
                after_pending = _read_pending_count()
            finally:
                try:
                    pg.close()
                except Exception:
                    pass

    unit_cost = float(cfg.get("unit_sample_cost_rmb") or 7.5)
    entry = {
        "ts_vn": _now_vn(),
        "shop": shop_key,
        "confirmed_by_boss": True,
        "approved_handles": approved_done,
        "rejected_handles": rejected_done,
        "before_pending": before_pending,
        "after_pending": after_pending,
        "spent_rmb": round(len(approved_done) * unit_cost, 1),
        "saved_rmb": round(len(rejected_done) * unit_cost, 1),
    }
    approved_snap_recs: list[dict[str, Any]] = []
    with _LOCK:
        dlog = _load_json(DECISIONS_LOG_PATH, []) or []
        dlog.append(entry)
        _save_json(DECISIONS_LOG_PATH, dlog[-300:])
        # Remove acted handles from current snapshot so UI updates cleanly right away!
        acted = set(approved_done) | set(rejected_done)
        snap = _load_json(SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
        srec = (snap.get("shops") or {}).get(shop_key)
        if isinstance(srec, dict) and isinstance(srec.get("applicants"), list):
            for a in srec["applicants"]:
                if str(a.get("handle") or "").lower() in set(approved_done):
                    approved_snap_recs.append(a)
            srec["applicants"] = [a for a in srec["applicants"] if str(a.get("handle") or "").lower() not in acted]
            srec["summary"] = _summarize_applicants(srec["applicants"], cfg, shop_key)
            _save_json(SNAPSHOT_PATH, snap)

    if approved_done:
        try:
            import sample_outcome_tracker as _sot
            _by_h = {str(a.get("handle") or "").lower(): a for a in approved_snap_recs}
            _sot.enroll_approved_creators(
                shop_key,
                [_by_h.get(h, {"handle": h}) for h in approved_done],
                unit_sample_cost_rmb=unit_cost,
                approved_at_vn=entry["ts_vn"],
                source_tag="BOSS_AUDIT_BROWSER_V5",
            )
        except Exception as _enr_exc:
            print(f"[SAMPLE_OUTCOME_ENROLL WARN] {_enr_exc}", flush=True)

    return {"ok": True, **entry}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Sample Intelligent Audit V4 CLI")
    ap.add_argument("--sync", action="store_true")
    ap.add_argument("--shop", choices=["b_shop", "c_shop"], default="b_shop")
    ap.add_argument("--max-creators", type=int, default=150)
    ap.add_argument("--max-videos", type=int, default=2)
    ap.add_argument("--max-deep-audit", type=int, default=45)
    args = ap.parse_args()
    if args.sync:
        print(json.dumps(sync_pending_samples(args.shop, max_creators=args.max_creators, max_videos_per_creator=args.max_videos, max_deep_audit=args.max_deep_audit), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(get_dashboard_state(args.shop), ensure_ascii=False, indent=2)[:2000])
