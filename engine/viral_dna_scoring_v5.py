#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
V5 Multi-Category Viral-Shooting DNA Scoring Engine (`engine/viral_dna_scoring_v5.py`).

Calibrated directly from WF32 Vietnam 10-Category 1,200+ Real Affiliate Top-GMV Creator Academy
(`config/vn_viral_academy_v5_rubric.json`):
  1. Maps any applied SKU / product title to its exact Vietnam e-commerce category benchmark (10 categories).
  2. Measures every applicant's downloaded shoppable MP4s with real FFmpeg shot-cuts + OpenCV
     (motion, brightness, sharpness, HSV human/hand presence, 9:16 native framing, screen-recording trap)
     + Audio loudness + optional RTX 4080 GPU Vietnamese ASR (`hook_0_3s_vi`, `speech_start_s`, price/CTA).
  3. Grades each video against THAT category's Top-35% real GMV winner envelope -> `0..50` Shooting DNA pts
     (matching Boss's directive: "短视频才是第一生产力，按各品类千条爆款拍摄规律打分，再审核通过/拒绝").
  4. Stores Multimodal Vision Agent visual critiques (`v5_visual_critique`, `v5_vision_agent_verdict`)
     on every audited applicant while strictly enforcing Mode A semi-auto safety (`auto_approve_enabled=False`).
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))

RUBRIC_PATH = ROOT / "config" / "vn_viral_academy_v5_rubric.json"
MEDIA_ROOT = ROOT / "config" / "sample_audit_v4_media"

_RUBRIC_CACHE: dict[str, Any] | None = None
_RUBRIC_MTIME: float = 0.0

DEFAULT_SKU_TO_CATEGORY_MAP: dict[str, str] = {
    "1739046218178463118": "01_居家日用_HomeSupplies",
    "1739317132773983705": "01_居家日用_HomeSupplies",
    "1739046797641680270": "01_居家日用_HomeSupplies",
    "1739317084282324441": "01_居家日用_HomeSupplies",
    "1738679748299097486": "01_居家日用_HomeSupplies",
    "1739227277968115086": "02_美妆个护_BeautyPersonalCare",
    "1739316723105105369": "02_美妆个护_BeautyPersonalCare",
    "1739046694427854222": "02_美妆个护_BeautyPersonalCare",
    "1739317249046185433": "02_美妆个护_BeautyPersonalCare",
    "1739046736000812430": "02_美妆个护_BeautyPersonalCare",
    "1739317419875796441": "02_美妆个护_BeautyPersonalCare",
    "1738967422904927630": "02_美妆个护_BeautyPersonalCare",
    "1738703397814371726": "02_美妆个护_BeautyPersonalCare",
    "1739412889486132622": "03_厨具餐厨_Kitchenware",
    "1739317285828134361": "03_厨具餐厨_Kitchenware",
    "1738967337902704014": "06_3C数码办公_TechOffice",
}

CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("02_美妆个护_BeautyPersonalCare", (
        "脱毛", "魔力梳", "颅顶", "梳子", "身体乳", "涂抹扑", "洗脸扑", "修眉", "美妆", "护肤", "粉扑",
        "tẩy lông", "triệt lông", "lược", "mút thoa", "dưỡng thể", "kem body", "rửa mặt", "lông mày", "son", "serum", "makeup", "beauty",
    )),
    ("01_居家日用_HomeSupplies", (
        "洗碗", "抹布", "魔力擦", "水垢", "浴室玻璃", "擦玻璃", "浴室", "缝隙刷", "清洁", "马桶", "扫把", "拖把",
        "rửa bát", "rửa chén", "cặn canxi", "vách kính", "nhà tắm", "cọ khe", "lau kính", "vệ sinh", "gia dụng", "home supplies",
    )),
    ("03_厨具餐厨_Kitchenware", (
        "削皮", "刨丝", "菜刀", "锅", "厨具", "厨房", "切菜", "绞肉", "保鲜",
        "dao bào", "gọt vỏ", "nạo rau", "nhà bếp", "nồi", "chảo", "kitchenware", "bếp",
    )),
    ("04_家用电器_HouseholdAppliances", (
        "吹风机", "吸尘器", "挂烫机", "加湿器", "小风扇", "电器", "榨汁", "豆浆机",
        "máy sấy", "máy hút bụi", "quạt", "máy xay", "nồi chiên", "appliances", "điện gia dụng",
    )),
    ("05_家装五金_HomeImprovement", (
        "置物架", "挂钩", "花洒", "水龙头", "胶带", "工具", "五金", "收纳架", "密封条",
        "kệ ", "móc treo", "vòi sen", "keo dán", "dụng cụ", "home improvement", "hardware",
    )),
    ("06_3C数码办公_TechOffice", (
        "笔记本", "支架", "数据线", "充电", "耳机", "手机壳", "键盘", "鼠标", "数码", "办公",
        "laptop", "giá đỡ", "sạc dự phòng", "tai nghe", "ốp lưng", "cáp sạc", "phụ kiện điện thoại", "electronics", "office",
    )),
    ("07_服饰女装_Womenswear", (
        "连衣裙", "T恤", "内衣", "裤子", "女装", "服饰", "睡衣",
        "áo ", "quần ", "váy ", "đầm ", "nội y", "womenswear", "thời trang",
    )),
    ("08_食品饮料_FoodBeverage", (
        "零食", "咖啡", "茶叶", "食品", "饮料", "坚果", "辣条",
        "đồ ăn vặt", "cà phê", "trà ", "bánh ", "kẹo ", "food", "beverage",
    )),
    ("09_母婴宠物_BabyPets", (
        "母婴", "宝宝", "尿不湿", "奶瓶", "猫砂", "狗粮", "宠物",
        "mẹ và bé", "cho bé", "tã bỉm", "thú cưng", "cho mèo", "cho chó", "baby", "pet",
    )),
    ("10_健康保健_Health", (
        "保健", "胶原蛋白", "维生素", "益生菌", "养生", "按摩",
        "collagen", "vitamin", "sức khỏe", "thực phẩm chức năng", "giảm cân", "health",
    )),
]


def load_v5_rubric() -> dict[str, Any]:
    global _RUBRIC_CACHE, _RUBRIC_MTIME
    if not RUBRIC_PATH.exists():
        return {}
    mt = RUBRIC_PATH.stat().st_mtime
    if _RUBRIC_CACHE is None or mt != _RUBRIC_MTIME:
        try:
            _RUBRIC_CACHE = json.loads(RUBRIC_PATH.read_text(encoding="utf-8"))
            _RUBRIC_MTIME = mt
        except Exception:
            return {}
    return _RUBRIC_CACHE or {}


def resolve_category_slug(product_id: str = "", product_title: str = "", creator_categories: list[str] | None = None) -> str:
    rub = load_v5_rubric()
    pid_map = dict(DEFAULT_SKU_TO_CATEGORY_MAP)
    pid_map.update(rub.get("sku_to_category_map") or {})
    pid = str(product_id or "").strip()
    if pid and pid in pid_map:
        return str(pid_map[pid])
    blob = f"{product_title or ''} {' '.join(creator_categories or [])}".lower()
    for slug, kws in CATEGORY_KEYWORDS:
        if any(k in blob for k in kws):
            return slug
    return "01_居家日用_HomeSupplies"


def get_category_benchmark(cat_slug: str) -> dict[str, Any] | None:
    rub = load_v5_rubric()
    cats = rub.get("categories") or {}
    return cats.get(cat_slug) or next(iter(cats.values()), None)


def score_video_v5_dna(metrics: dict[str, Any], cat_slug: str, qual_sc: int = 0) -> dict[str, Any]:
    """Score a single creator video on 0..50 V5 Shooting DNA scale calibrated against `cat_slug`'s real 100+ Top-GMV winners.
    Returns exact sub-axis breakdown + human-readable tags for UI & Excel."""
    bm = get_category_benchmark(cat_slug)
    is_sr = bool(metrics.get("is_screen_recording"))
    if is_sr:
        return {
            "v5_video_dna_50": 0,
            "v5_video_dna_100": 0.0,
            "category_slug": cat_slug,
            "is_screen_recording": True,
            "sub_scores": {"rhythm_12": 0, "motion_hook_10": 0, "clarity_hand_12": 0, "voice_cta_10": 0, "native_qual_6": 0},
            "tags": ["🚨 L0红线：检出电商商品页录屏/静态图文(0分一票否决)"],
        }

    dur = float(metrics.get("duration_s") or 0)
    ashot = float(metrics.get("avg_shot_s") or 0)
    mot03 = float(metrics.get("opening_motion_0_3s") or 0)
    bright = float(metrics.get("avg_brightness") or 0)
    sharp = float(metrics.get("sharpness_laplacian") or 0)
    skin = float(metrics.get("skin_hand_ratio_pct") or 0)
    is_916 = int(metrics.get("is_9_16_native") or 1)
    lbox = int(metrics.get("has_letterbox") or 0)
    has_vo = int(metrics.get("has_voiceover") or 0)
    sp_start = float(metrics.get("speech_start_s") if metrics.get("speech_start_s") is not None else -1.0)
    has_cta = int(metrics.get("has_cta_close") or 0)
    has_hook = int(metrics.get("has_pain_hook") or 0) or int(metrics.get("has_price_hook") or 0)

    if not bm:
        bm = {
            "duration_s": {"p25": 18.0, "median": 32.0, "p75": 54.0},
            "avg_shot_s": {"p25": 2.4, "median": 4.2, "p75": 8.5},
            "opening_motion_0_3s": {"p25": 8.0, "median": 15.0, "p75": 24.0},
            "brightness": {"p25": 85.0, "median": 115.0, "p75": 155.0},
            "sharpness": {"p25": 80.0, "median": 180.0, "p75": 400.0},
            "skin_hand_ratio_pct": {"p25": 6.0, "median": 14.0, "p75": 28.0},
            "voiceover_rate_pct": 75.0,
        }

    tags: list[str] = []

    # 1) Rhythm & Duration Match (0..12)
    rhythm = 0.0
    d_lo = max(9.0, bm["duration_s"]["p25"] * 0.72)
    d_hi = max(55.0, bm["duration_s"]["p75"] * 1.35)
    if d_lo <= dur <= d_hi:
        rhythm += 6.0
        tags.append(f"时长{dur:.0f}s命中类目黄金带 ✅")
    elif 8.0 <= dur <= 105.0:
        rhythm += 4.0
    else:
        rhythm += 1.5
        tags.append(f"时长{dur:.0f}s偏离类目基准")

    a_lo = max(1.8, bm["avg_shot_s"]["p25"] * 0.75)
    if ashot >= a_lo:
        rhythm += 6.0
        tags.append(f"均镜{ashot:.1f}s稳态实拍 ✅")
    elif ashot >= 1.4:
        rhythm += 3.5
    else:
        rhythm += 1.0
        tags.append(f"均镜{ashot:.1f}s偏碎切")

    # 2) Opening 0-3s Motion & Hook (0..10)
    mh = 0.0
    m_p25 = max(5.0, bm["opening_motion_0_3s"]["p25"])
    if mot03 >= m_p25:
        mh += 6.5
        tags.append(f"0-3s动势{mot03:.1f}抓人 ✅")
    elif mot03 >= 4.0:
        mh += 4.0
    else:
        mh += 1.0
        tags.append("前3秒画面偏静态")
    if has_hook:
        mh += 3.5
        tags.append("含越语痛点/价格钩子 ✅")
    elif has_vo and 0 <= sp_start <= 2.0:
        mh += 2.5
    elif mot03 >= bm["opening_motion_0_3s"]["median"]:
        mh += 2.0

    # 3) Real Human/Hand Demo + Brightness + Sharpness (0..12)
    ch = 0.0
    sk_p25 = max(3.5, bm["skin_hand_ratio_pct"]["p25"] * 0.65)
    if skin >= sk_p25:
        ch += 5.0
        tags.append(f"真人/手部出镜{skin:.0f}% ✅")
    elif skin >= 2.0:
        ch += 3.0
    else:
        ch += 1.0

    if 72.0 <= bright <= 205.0:
        ch += 3.5
    elif 55.0 <= bright <= 225.0:
        ch += 2.0
    else:
        ch += 0.5
        tags.append(f"亮度{bright:.0f}偏暗/过曝")

    sh_p25 = max(40.0, bm["sharpness"]["p25"] * 0.55)
    if sharp >= sh_p25:
        ch += 3.5
    elif sharp >= 22.0:
        ch += 2.0
    else:
        ch += 0.5
        tags.append("画面略模糊")

    # 4) Vietnamese Voiceover & CTA (0..10)
    vc = 0.0
    if has_vo:
        vc += 5.0
        if 0.0 <= sp_start <= 2.0:
            vc += 2.5
            tags.append(f"{sp_start:.1f}s极速开讲 ✅")
        elif sp_start <= 4.5:
            vc += 1.5
        if has_cta:
            vc += 2.5
            tags.append("含购物车CTA收口 ✅")
    else:
        # Pure ASMR/visual categories still get partial credit if dynamic & crisp
        if mot03 >= m_p25 and sharp >= sh_p25:
            vc += 5.0
            tags.append("纯实拍视觉演示(无口播)")
        else:
            vc += 2.0

    # 5) 9:16 Native Framing + Official Content Quality (0..6)
    nq = 0.0
    if is_916 and not lbox:
        nq += 3.0
    elif is_916:
        nq += 1.5
    if qual_sc >= 85:
        nq += 3.0
    elif qual_sc >= 78:
        nq += 2.2
    elif qual_sc >= 70:
        nq += 1.4
    else:
        nq += 1.5  # Neutral when TikTok hides qual_sc

    total_50 = int(round(min(50.0, max(0.0, rhythm + mh + ch + vc + nq))))
    return {
        "v5_video_dna_50": total_50,
        "v5_video_dna_100": round(total_50 * 2.0, 1),
        "category_slug": cat_slug,
        "is_screen_recording": False,
        "sub_scores": {
            "rhythm_12": round(rhythm, 1),
            "motion_hook_10": round(mh, 1),
            "clarity_hand_12": round(ch, 1),
            "voice_cta_10": round(vc, 1),
            "native_qual_6": round(nq, 1),
        },
        "tags": tags[:6],
    }


def _url_to_local_mp4(local_mp4_url: str) -> Path | None:
    if not local_mp4_url:
        return None
    m = re.search(r"/api/sample_audit/media/(.+)$", local_mp4_url)
    if not m:
        return None
    p = MEDIA_ROOT / m.group(1).replace("/", "\\")
    return p if p.exists() and p.stat().st_size > 20_000 else None


def _build_auto_v5_critique(a: dict[str, Any], cat_slug: str) -> str:
    """Build a crisp Chinese auto-audit critique from FFmpeg + RTX 4080 GPU VN ASR metrics when no manual Vision Agent critique exists."""
    vids = list(a.get("videos") or [])
    if not vids:
        return "已核验：近30天暂无公开带黄车短视频，暂按纯带货数据与履约率保守打分。"
    best = None
    best_sc = -1
    for v in vids:
        sc = int(((v.get("v5_dna") or {}).get("v5_video_dna_50")) or 0)
        if sc > best_sc:
            best_sc = sc
            best = v
    if not best:
        return ""
    m = best.get("v5_metrics") or {}
    va = best.get("visual_audit") or {}
    cat_short = "_".join(str(cat_slug or "").split("_")[:2]) or "居家日用"
    if va.get("is_screen_recording") or m.get("is_screen_recording"):
        return f"🚨 V5 GPU自动审片拦截({cat_short})：检出录屏/静态图文字幕陷阱（动势{float(m.get('opening_motion_0_3s') or 0):.1f}），坚决拒样！"
    dur = float(m.get("duration_s") or best.get("duration_s") or 0)
    ashot = float(m.get("avg_shot_s") or 0)
    mot = float(m.get("opening_motion_0_3s") or 0)
    skin = float(m.get("skin_hand_ratio_pct") or 0)
    has_vo = bool(m.get("has_voiceover"))
    sp_st = float(m.get("speech_start_s") or -1)
    vo_txt = f"越语口播({sp_st:.1f}s开讲)" if has_vo and sp_st >= 0 else ("越语口播" if has_vo else "无口播纯画面")
    tags = list(((best.get("v5_dna") or {}).get("tags")) or [])[:3]
    tag_s = ("；" + "、".join(tags)) if tags else ""
    return (
        f"🎓 V5 GPU实拍体检({cat_short} · {best_sc}/50分)："
        f"时长{dur:.0f}s·均镜{ashot:.1f}s·0-3s动势{mot:.1f}·真人手部{skin:.0f}%·{vo_txt}{tag_s}"
    )


def enrich_and_rescore_shop_v5(
    shop_key: str,
    *,
    run_gpu_asr: bool = True,
    run_v6_semantic: bool = True,
    progress_cb: Any = None,
) -> dict[str, Any]:
    """Run full WF32 FFmpeg/OpenCV + RTX 4080 GPU VN ASR V5 Shooting DNA audit across ALL
    downloaded applicant videos in `sample_audit_v4_snapshot.json` for `shop_key` and persist scores."""
    import sample_audit_v4 as sa
    import wf32_vn_viral_academy_10cat as wf32

    snap = sa._load_json(sa.SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
    srec = (snap.get("shops") or {}).get(shop_key)
    if not isinstance(srec, dict):
        return {"ok": False, "error": f"No snapshot for {shop_key}"}
    apps = list(srec.get("applicants") or [])
    if not apps:
        return {"ok": True, "shop_key": shop_key, "updated": 0}

    # Only spin up Whisper GPU model if at least 1 MP4 still needs ASR (0.00s overhead when all cached!)
    need_asr = False
    if run_gpu_asr:
        for a in apps:
            for v in (a.get("videos") or []):
                if _url_to_local_mp4(str(v.get("local_mp4_url") or "")) and not (v.get("v5_metrics") or {}).get("asr_v5_done"):
                    need_asr = True
                    break
            if need_asr:
                break

    asr_model = None
    if need_asr:
        try:
            wf32._bootstrap_cuda_dlls()
            from faster_whisper import WhisperModel
            import ctranslate2
            use_cuda = ctranslate2.get_cuda_device_count() > 0
            asr_model = WhisperModel("small", device="cuda" if use_cuda else "cpu", compute_type="float16" if use_cuda else "int8")
        except Exception as e:
            print(f"[V5_RESCORE] ASR unavailable, continuing with FFmpeg+CV: {e}", flush=True)

    cfg = sa.load_config()
    vr_map = sa._load_vision_reviews()
    audited_vids = 0
    updated_apps = []

    for idx_a, a in enumerate(apps, 1):
        if callable(progress_cb):
            try:
                progress_cb(idx_a, len(apps), str(a.get("handle") or ""))
            except Exception:
                pass
        cat_slug = resolve_category_slug(
            a.get("requested_product_id", ""),
            a.get("requested_product_title", ""),
            list(a.get("categories") or []),
        )
        a["v5_category_slug"] = cat_slug
        vids = list(a.get("videos") or [])
        for vi, v in enumerate(vids):
            mp4_p = _url_to_local_mp4(str(v.get("local_mp4_url") or ""))
            if not mp4_p:
                continue
            va = dict(v.get("visual_audit") or {})
            v5m = dict(v.get("v5_metrics") or {})
            if not v5m.get("analyzed_v5"):
                loc = wf32._analyze_one_video_local((f"{shop_key}_{a.get('handle')}_v{vi}", cat_slug, str(mp4_p), float(v.get("duration_s") or 0)))
                if loc.get("ok"):
                    v5m.update({
                        "analyzed_v5": True,
                        "duration_s": loc["duration_s"],
                        "shot_count": loc["shot_count"],
                        "avg_shot_s": loc["avg_shot_s"],
                        "first_cut_s": loc["first_cut_s"],
                        "opening_motion_0_3s": loc["opening_motion_0_3s"],
                        "avg_brightness": loc["avg_brightness"],
                        "sharpness_laplacian": loc["sharpness_laplacian"],
                        "skin_hand_ratio_pct": loc["skin_hand_ratio_pct"],
                        "is_9_16_native": loc["is_9_16_native"],
                        "has_letterbox": loc["has_letterbox"],
                        "audio_mean_db": loc["audio_mean_db"],
                        "is_screen_recording": bool(va.get("is_screen_recording") or loc["is_screen_recording"]),
                    })
                    if loc["is_screen_recording"]:
                        va["is_screen_recording"] = True
                        va["visual_tag"] = "SCREEN_RECORD_UI"
                        va["visual_label"] = loc["screen_rec_reason"] or "疑似录屏/静态图文(无实物)"

            if asr_model is not None and not v5m.get("asr_v5_done") and float(v5m.get("audio_mean_db") or -20.0) > -55.0:
                try:
                    segs, _ = asr_model.transcribe(str(mp4_p), language="vi", beam_size=1, vad_filter=True)
                    seg_list = list(segs)
                    sp_start, words = -1.0, 0
                    h_parts, all_parts = [], []
                    for sg in seg_list:
                        t = (sg.text or "").strip()
                        if not t:
                            continue
                        if sp_start < 0:
                            sp_start = round(float(sg.start), 2)
                        words += len(t.split())
                        if float(sg.start) <= 3.6:
                            h_parts.append(t)
                        all_parts.append(t)
                    full_t = " ".join(all_parts)[:2000]
                    hk_t = " ".join(h_parts)[:180]
                    v5m.update({
                        "asr_v5_done": True,
                        "has_voiceover": 1 if words >= 4 else 0,
                        "speech_start_s": sp_start,
                        "hook_0_3s_vi": hk_t,
                        "full_transcript_vi": full_t,
                        "has_price_hook": 1 if wf32.VI_PRICE_RE.search(full_t) else 0,
                        "has_cta_close": 1 if wf32.VI_CTA_RE.search(full_t) else 0,
                        "has_pain_hook": 1 if wf32.VI_PAIN_HOOK_RE.search(hk_t or full_t[:160]) else 0,
                    })
                except Exception:
                    v5m["asr_v5_done"] = True

            dna = score_video_v5_dna(v5m, cat_slug, qual_sc=int(a.get("sample_credit_content_quality_score") or 0))
            v["visual_audit"] = va
            v["v5_metrics"] = v5m
            v["v5_dna"] = dna
            audited_vids += 1

        a["videos"] = vids
        # Restore durable Vision Agent review if exists; otherwise auto-generate V5 GPU critique so every card has clear reasoning!
        sa._attach_saved_vision_review(a, shop_key, vr_map)
        if not a.get("v5_vision_agent_verdict") and vids:
            a["v5_visual_critique"] = _build_auto_v5_critique(a, cat_slug)
        updated_apps.append(sa.score_applicant_v4(a, cfg))

    summary = sa._persist_shop_snapshot(
        shop_key,
        str(srec.get("shop_id") or ""),
        int(srec.get("total_api_pending") or len(updated_apps)),
        updated_apps,
        cfg,
    )
    # Persist V5 GPU metrics & DNA into shared video cache so future syncs skip already-analyzed MP4s in 0.00s!
    try:
        sc = sa._load_shared_video_cache()
        dirty = False
        for a in updated_apps:
            hk = str(a.get("handle") or "").strip().lower()
            vids = a.get("videos") or []
            if hk and vids:
                rec = dict(sc.get(hk) or {})
                rec.update({
                    "creator_oec_id": a.get("creator_oec_id") or rec.get("creator_oec_id", ""),
                    "videos": vids,
                    "mcn_name": a.get("mcn_name") or rec.get("mcn_name", ""),
                    "updated_at_vn": sa._now_vn(),
                })
                sc[hk] = rec
                dirty = True
        if dirty:
            sa._save_shared_video_cache(sc)
    except Exception:
        pass
    out = {"ok": True, "shop_key": shop_key, "applicants": len(updated_apps), "audited_videos": audited_vids, "summary": summary}
    if run_v6_semantic:
        try:
            import sample_video_semantic_v6 as v6_mod
            v6_res = v6_mod.enrich_and_rescore_shop_v6(shop_key, max_workers=6)
            if isinstance(v6_res, dict) and v6_res.get("ok"):
                out["v6_semantic"] = v6_res
                out["summary"] = v6_res.get("summary") or summary
        except Exception as _v6e:
            out["v6_semantic_warn"] = str(_v6e)[:160]
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Re-score B/C shop pending sample applicants with V5 Viral-DNA Rubric")
    ap.add_argument("--shop", choices=["b_shop", "c_shop", "both"], default="both")
    ap.add_argument("--no-asr", action="store_true")
    args = ap.parse_args()
    targets = ["b_shop", "c_shop"] if args.shop == "both" else [args.shop]
    for sk in targets:
        print(json.dumps(enrich_and_rescore_shop_v5(sk, run_gpu_asr=(not args.no_asr)), ensure_ascii=False, indent=2), flush=True)
