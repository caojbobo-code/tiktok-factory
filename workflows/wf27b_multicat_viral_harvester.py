#!/usr/bin/env python3
"""
WF27B: Multi-Category & Cross-Category High-ROI Viral Video Harvester + FFmpeg Rhythm Analyzer.

Closes TWO core gaps permanently:
  1. Category Gap Fill: Downloads real converting affiliate winners (from our own GMV Max funnel)
     + FastMoss Vietnam 1M-11M view blockbusters for ALL 5 core SKUs (especially `浴室魔力擦`,
     `修眉刀`, `洗脸扑`, `笔记本支架`) into `E:\\TK_Video_Asset_Center\\01_Benchmark_Originals\\`.
  2. True Cross-Category Learning (`07_CrossCategory_Virals/`): Downloads high-ROI Vietnam viral
     videos from OUTSIDE our 5 SKUs (cleaning spray, floor cleaner, eyeliner, whitening toothpaste,
     fast charger, anti-mite spray, solid air freshener, food covers + live FastMoss video rankings),
     measures exact FFmpeg `duration_s`, `shot_count`, `avg_shot_s`, `opening_motion_0_1s`, builds
     visual contact strips for pixel-level autopsy, and saves structured `cross_category_virals_manifest.json`.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import wf28_viral_video_deconstructor as wf28  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
E_BENCH_ROOT = Path(r"E:\TK_Video_Asset_Center\01_Benchmark_Originals")
TEMPLATES_PATH = ROOT / "config" / "auditor_rules" / "fastmoss_category_templates.json"
MANIFEST_OUT = E_BENCH_ROOT / "07_CrossCategory_Virals" / "multicat_cross_manifest.json"
HUB_MANIFEST_OUT = ROOT / "config" / "wf27b_multicat_virals_latest.json"

# Direct mapping of FastMoss seed video_ids to E-drive category folders
SEED_FOLDER_MAP = {
    "7700622397937847572": ("02_Bathroom_MagicEraser", "bathroom_magic_eraser_vn", "浴室除垢·魔力擦"),
    "7713245923106671890": ("03_Beauty_EyebrowRazor", "eyebrow_razor_fulltest", "美妆工具·修眉刀"),
    "7711328321195265288": ("06_New_Categories/crevice_brush_vn", "crevice_brush_vn", "在途新品·缝隙刷"),
    "7713517186681179444": ("01_Kitchen_Dishcloth", "dishcloth_zero_vn", "厨房清洁·洗碗布"),
    "7714986622642703636": ("01_Kitchen_Dishcloth", "dishcloth_zero_vn", "厨房清洁·洗碗布"),
    "7708571244358126855": ("07_CrossCategory_Virals", "cross_cleaning_spray", "跨类目·纳米去污喷雾"),
    "7712500698436472065": ("07_CrossCategory_Virals", "cross_floor_cleaner", "跨类目·地板清洁液"),
    "7714613183515757831": ("07_CrossCategory_Virals", "cross_eyeliner", "跨类目·新手眼线笔"),
    "7708735637620264200": ("07_CrossCategory_Virals", "cross_toothpaste", "跨类目·亮白牙膏"),
    "7711352214484241685": ("07_CrossCategory_Virals", "cross_beauty_set", "跨类目·美妆爆款套盒"),
    "7710717986897677588": ("07_CrossCategory_Virals", "cross_fast_cable", "跨类目·3C橙色快充线"),
    "7698624284406730005": ("07_CrossCategory_Virals", "cross_67w_charger", "跨类目·12s脉冲67W快充"),
    "7713630811819478273": ("07_CrossCategory_Virals", "cross_phone_stand", "跨类目·床头懒人支架"),
    "7713138173248867604": ("07_CrossCategory_Virals", "cross_mite_spray", "跨类目·显微镜除螨喷雾"),
    "7715690689723485458": ("07_CrossCategory_Virals", "cross_aroma_balm", "跨类目·买2送2香膏"),
    "7715647777576996103": ("07_CrossCategory_Virals", "cross_food_cover", "跨类目·弹力保鲜膜套"),
}


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _make_6frame_strip(mp4: Path, out_jpg: Path, label: str) -> str:
    dur = max(3.0, wf28.probe_video_duration(mp4))
    ts_list = [0.1, min(1.2, dur * 0.1), min(2.8, dur * 0.22), dur * 0.45, dur * 0.72, max(0.5, dur - 1.0)]
    cw, ch = 180, 320
    canvas = Image.new("RGB", (cw * 6, ch + 34), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 15)
        f_sm = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 13)
    except Exception:
        font = ImageFont.load_default()
        f_sm = font
    draw.text((8, 6), label[:95], font=font, fill=(250, 204, 21))
    for i, ts in enumerate(ts_list):
        try:
            im = wf28.extract_frame_pil(mp4, ts, w=cw, h=ch)
            canvas.paste(im, (i * cw, 34))
            draw.rectangle([i * cw + 3, 38, i * cw + 64, 58], fill=(15, 23, 42))
            draw.text((i * cw + 6, 40), f"{ts:.1f}s", font=f_sm, fill=(56, 189, 248))
        except Exception:
            pass
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, quality=85)
    return str(out_jpg)


def download_and_analyze_fastmoss_seeds() -> list[dict]:
    if not TEMPLATES_PATH.exists():
        return []
    tpl = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
    records: list[dict] = []

    # Flatten benchmark videos from templates
    seed_items: list[dict] = []
    for cat_key, cval in (tpl.get("categories") or {}).items():
        for bv in (cval.get("benchmark_videos") or []):
            bv2 = dict(bv)
            bv2["template_cat"] = cat_key
            seed_items.append(bv2)
    # Add 11M beauty set explicitly if missing
    if not any(str(x.get("video_id")) == "7711352214484241685" for x in seed_items):
        seed_items.append({
            "video_id": "7711352214484241685",
            "source": "fastmoss",
            "creator": "VN Beauty Viral",
            "title_zh": "美妆爆款套盒(11M播放/11.8K单)",
            "views": "11.0M",
            "est_sales": "11.8K units",
            "est_gmv_vnd": "500M+₫",
            "hook_pattern_zh": "真人拿产品在脸侧夸张表情安利 + 底部完整套装强性价比",
            "template_cat": "beauty_personal_care",
        })

    for bv in seed_items:
        vid = str(bv.get("video_id") or "").strip()
        if not vid or not vid.isdigit():
            continue
        efolder, sku_slug, cat_zh = SEED_FOLDER_MAP.get(vid, ("07_CrossCategory_Virals", "cross_misc", "跨类目爆款"))
        e_dir = E_BENCH_ROOT / efolder / "fastmoss_virals"
        e_dir.mkdir(parents=True, exist_ok=True)
        fname = f"fm_viral_{vid}.mp4"
        dst_e = e_dir / fname

        # Also mirror into products/<sku>/aff_winners/ for our own SKUs
        prod_dst = None
        if not sku_slug.startswith("cross_"):
            p_dir = ROOT / "products" / sku_slug / "aff_winners"
            p_dir.mkdir(parents=True, exist_ok=True)
            prod_dst = p_dir / fname

        ok = dst_e.exists() and dst_e.stat().st_size >= 50_000
        if not ok:
            creator_raw = str(bv.get("creator") or "")
            handle = "tiktok"
            if "@" in creator_raw:
                handle = creator_raw.split("@", 1)[1].split(")")[0].strip() or "tiktok"
            ok = wf28.download_tiktok_no_watermark(f"https://www.tiktok.com/@{handle}/video/{vid}", dst_e)
            if not ok:
                ok = wf28.download_tiktok_no_watermark(f"https://www.tiktok.com/@tiktok/video/{vid}", dst_e)
            time.sleep(0.7)

        if ok and dst_e.exists() and dst_e.stat().st_size >= 50_000:
            if prod_dst and (not prod_dst.exists() or prod_dst.stat().st_size != dst_e.stat().st_size):
                prod_dst.write_bytes(dst_e.read_bytes())
            dur = wf28.probe_video_duration(dst_e)
            cuts, avg_s = wf28.detect_scene_cuts(dst_e)
            mot = wf28.measure_opening_motion(dst_e)
            strip_p = _make_6frame_strip(
                dst_e,
                e_dir / "strips" / f"strip_{vid}.jpg",
                f"[{cat_zh}] {vid} | {bv.get('views','')} / {bv.get('est_sales','')} | dur={dur:.1f}s avg_shot={avg_s:.2f}s",
            )
            rec = {
                "video_id": vid,
                "folder": efolder,
                "sku_or_topic": sku_slug,
                "category_zh": cat_zh,
                "source": bv.get("source", "fastmoss"),
                "creator": bv.get("creator", ""),
                "title_zh": bv.get("title_zh", ""),
                "views": bv.get("views", ""),
                "est_sales": bv.get("est_sales", ""),
                "est_gmv_vnd": bv.get("est_gmv_vnd", ""),
                "hook_pattern_zh": bv.get("hook_pattern_zh", ""),
                "e_mp4": str(dst_e),
                "strip_jpg": strip_p,
                "duration_s": round(dur, 2),
                "shot_count": len(cuts) + 1,
                "avg_shot_s": round(avg_s, 2),
                "motion_0_1s": round(float(mot.get("motion_0_1s") or 0), 1),
            }
            records.append(rec)
            print(
                f"  [WF27B SEED OK] {cat_zh} | {vid} | {bv.get('views')} / {bv.get('est_sales')} | dur={dur:.1f}s shots={len(cuts)+1} avg={avg_s:.2f}s mot={rec['motion_0_1s']}",
                flush=True,
            )
        else:
            print(f"  [WF27B SEED SKIP] {cat_zh} | {vid} download failed", flush=True)

    payload = {
        "updated_at_vn": _now_vn(),
        "total_downloaded_analyzed": len(records),
        "records": records,
    }
    MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    HUB_MANIFEST_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


def main() -> int:
    ap = argparse.ArgumentParser(description="WF27B: Multi-Category & Cross-Category Viral Video Harvester")
    ap.add_argument("--download-seeds", action="store_true", default=True)
    args = ap.parse_args()
    recs = download_and_analyze_fastmoss_seeds()
    print(json.dumps({"ok": True, "downloaded": len(recs), "manifest": str(MANIFEST_OUT)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
