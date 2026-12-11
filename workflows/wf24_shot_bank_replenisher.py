#!/usr/bin/env python3
"""WF24: Overnight Fresh Multi-Angle Shot-Bank Auto-Replenisher.

Directly solves Boss's observation: "AI视频缺少镜头，反复调用太多次了".
For each active SKU whose `shot_bank/` is thin (especially `01_hook_pain`,
`03_proof_result`, `05_ending_packshot`), automatically harvests fresh,
diverse real-shot videos from Vietnam Meta Ad Library (direct HD MP4) and
YouTube Shorts VN (zero CAPTCHA), slices each into 4-5 non-overlapping 9:16
high-motion B-roll & hook clips (rejecting blank/static cuts via brightness +
motion delta QC), and injects them directly into `products/<sku>/shot_bank/`.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

import imageio_ffmpeg
import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT_DIR / "products"
WF_DIR = ROOT_DIR / "workflows"
if str(WF_DIR) not in sys.path:
    sys.path.insert(0, str(WF_DIR))

import wf21_cross_platform_voc_radar as wf21  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

SKU_SEARCH_PROFILES: dict[str, dict] = {
    "eyebrow_razor_fulltest": {
        "name_zh": "淡紫双头修眉刀",
        "keywords": ["dao cạo lông mày", "tỉa lông mày tại nhà", "cạo chân mày"],
        "min_hooks_target": 20,
    },
    "oval_face_sponge_vn": {
        "name_zh": "椭圆带手带洗脸扑",
        "keywords": ["mút rửa mặt", "bọt biển rửa mặt", "rửa mặt sạch sâu"],
        "min_hooks_target": 20,
    },
    "laptop_stand_mini_vn": {
        "name_zh": "7mm迷你笔记本支架",
        "keywords": ["giá đỡ laptop mini", "đế tản nhiệt laptop", "kê laptop gập gọn"],
        "min_hooks_target": 20,
    },
    "dishcloth_zero_vn": {
        "name_zh": "银丝洗碗布",
        "keywords": ["khăn lưới bạc rửa bát", "khăn lau bếp không dính dầu", "cọ nồi cháy khét"],
        "min_hooks_target": 25,
    },
    # === 15-Day Pre-Arrival Incoming HCMC/Binh Duong Hero SKUs ===
    "bathroom_magic_eraser_vn": {
        "name_zh": "浴室玻璃水垢魔力擦 (金刚砂三层块)",
        "keywords": ["miếng bọt biển tẩy cặn canxi", "tẩy cặn canxi kính nhà tắm", "cọ kính nhà tắm sạch bong"],
        "min_hooks_target": 20,
    },
    "volume_magic_comb_vn": {
        "name_zh": "烟熏透灰分层高颅顶魔力梳",
        "keywords": ["lược tạo phồng chân tóc", "lược chải tóc gỡ rối", "lược tạo kiểu tóc phồng"],
        "min_hooks_target": 20,
    },
    "pu_lotion_applicator_vn": {
        "name_zh": "卡通笑脸PU防水涂抹扑",
        "keywords": ["miếng bôi kem chống nắng", "mút tán kem body", "dụng cụ thoa kem dưỡng thể"],
        "min_hooks_target": 20,
    },
    "peeler_stainless_y_vn": {
        "name_zh": "加厚一体不锈钢Y字宽口削皮刀 (12.7x5.3cm)",
        "keywords": ["dao bào rau củ inox", "dao gọt vỏ hoa quả inox", "nạo rau củ siêu bén"],
        "min_hooks_target": 20,
    },
    "crevice_brush_vn": {
        "name_zh": "纯黑金属夹条斜角硬毛缝隙清洁刷 (23cm)",
        "keywords": ["bàn chải cọ khe hở", "cọ khe cửa sổ nhà tắm", "bàn chải chà ron gạch"],
        "min_hooks_target": 20,
    },
    "eyelash_curler_wide_vn": {
        "name_zh": "广角无边框太阳花睫毛夹",
        "keywords": ["kẹp mi không viền", "bấm mi cong tự nhiên", "kẹp mi góc rộng"],
        "min_hooks_target": 20,
    },
    "concealer_brush_vn": {
        "name_zh": "双头海绵遮瑕刷+4替换头",
        "keywords": ["cọ che khuyết điểm 2 đầu", "cọ mút tán kem che khuyết điểm", "che quầng thâm mắt"],
        "min_hooks_target": 20,
    },
}

SLOTS = [
    "01_hook_pain",
    "02_action_demo",
    "03_proof_result",
    "04_product_closeup",
    "05_ending_packshot",
]


def _probe_duration(mp4: Path) -> float:
    try:
        res = subprocess.run(
            [FFMPEG, "-i", str(mp4)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=_NOWIN,
        )
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    return 0.0


def _frame_stats(mp4: Path, t_sec: float) -> tuple[float, float, np.ndarray | None]:
    tmp_jpg = mp4.with_suffix(f".qc_{int(t_sec*100)}.jpg")
    try:
        subprocess.run(
            [
                FFMPEG, "-y", "-ss", f"{t_sec:.2f}", "-i", str(mp4),
                "-frames:v", "1", "-vf", "scale=180:-2", "-q:v", "5", str(tmp_jpg),
            ],
            capture_output=True,
            timeout=12,
            creationflags=_NOWIN,
        )
        if not tmp_jpg.exists():
            return 0.0, 0.0, None
        arr = np.asarray(Image.open(tmp_jpg).convert("L"), dtype=np.float32)
        return float(arr.mean()), float(arr.std()), arr
    except Exception:
        return 0.0, 0.0, None
    finally:
        tmp_jpg.unlink(missing_ok=True)


def _passes_visual_qc(clip_mp4: Path) -> tuple[bool, float]:
    """Reject blank/black/white/static/letterboxed/heavy-caption-card cuts before injecting into shot_bank."""
    if not clip_mp4.exists() or clip_mp4.stat().st_size < 45_000:
        return False, 0.0
    m1, s1, a1 = _frame_stats(clip_mp4, 0.25)
    m2, s2, a2 = _frame_stats(clip_mp4, 1.45)
    if a1 is None or a2 is None:
        return False, 0.0
    if m1 < 32 or m1 > 225 or s1 < 28 or s2 < 26:
        return False, 0.0
    # Reject solid top/bottom letterbox bars or static giant ad banners (top/bottom 14% near-uniform black/white)
    h = a1.shape[0]
    band = max(10, int(h * 0.14))
    top_std, bot_std = float(a1[:band, :].std()), float(a1[-band:, :].std())
    top_mean, bot_mean = float(a1[:band, :].mean()), float(a1[-band:, :].mean())
    if (top_std < 8.0 and (top_mean < 22 or top_mean > 238)) and (bot_std < 8.0 and (bot_mean < 22 or bot_mean > 238)):
        return False, 0.0
    # Reject flat graphic slide / giant white card covering bottom 25% of frame
    bot25 = a1[int(h * 0.75):, :]
    if float(bot25.mean()) > 232 and float(bot25.std()) < 22:
        return False, 0.0
    if a1.shape != a2.shape:
        return True, 10.0
    motion = float(np.abs(a2 - a1).mean())
    if motion < 4.8:
        return False, motion
    # Reject clips with heavy static watermark/caption banner occupying >45% of top/bottom with zero pixel change
    diff_top = float(np.abs(a2[:band, :] - a1[:band, :]).mean())
    diff_mid = float(np.abs(a2[band:-band, :] - a1[band:-band, :]).mean())
    if diff_mid < 4.0 and diff_top < 1.5:
        return False, motion
    return True, round(motion, 2)


def _vlm_screen_raw_source(raw_mp4: Path, sku_dir: Path, name_zh: str) -> tuple[bool, str]:
    """Screen 3 keyframes of a scraped source video with Gemini Vision BEFORE slicing into shot_bank.
    Rejects off-topic ads (e.g. sugarcane machine / tea packing / unrelated product) and phone/Zalo watermarks.
    """
    try:
        dur = _probe_duration(raw_mp4)
        if dur < 7.5:
            return False, "duration<7.5s"
        cfg_p = ROOT_DIR / "config" / "ai_vision.json"
        if not cfg_p.exists():
            return True, "no_ai_vision_cfg"
        cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
        import importlib.util as _ilu
        _sp = _ilu.spec_from_file_location("wf24_slicer", ROOT_DIR / "engine" / "01d_ai_smart_slicer.py")
        _sm = _ilu.module_from_spec(_sp)
        _sp.loader.exec_module(_sm)

        thumbs: list[Image.Image] = []
        for frac in (0.15, 0.48, 0.78):
            t = max(0.3, min(dur - 0.5, dur * frac))
            tmp = raw_mp4.with_suffix(f".vlm_{int(frac*100)}.jpg")
            subprocess.run(
                [FFMPEG, "-y", "-ss", f"{t:.2f}", "-i", str(raw_mp4), "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", str(tmp)],
                capture_output=True, timeout=15, creationflags=_NOWIN,
            )
            if tmp.exists():
                thumbs.append(Image.open(tmp).convert("RGB"))
                tmp.unlink(missing_ok=True)
        if not thumbs:
            return False, "no_frames"
        cw = sum(im.width for im in thumbs)
        ch = max(im.height for im in thumbs)
        sheet = Image.new("RGB", (cw, ch))
        x = 0
        for im in thumbs:
            sheet.paste(im, (x, 0))
            x += im.width

        imgs = []
        id_png = sku_dir / "product_identity.png"
        if id_png.exists():
            imgs.append(_sm.img_to_b64(Image.open(id_png).convert("RGB"), 320, 80))
        imgs.append(_sm.img_to_b64(sheet, 960, 80))
        prompt = (
            f"Target SKU: {name_zh} ({sku_dir.name}). "
            f"{'Image 1 is our target product; Image 2' if id_png.exists() else 'Image 1'} shows 3 keyframes from a scraped Vietnam video ad.\n"
            "Strictly judge KEEP or REJECT:\n"
            "- REJECT if off-topic/unrelated product (food, drinks, clothing, unrelated machines/tools, chemical spray bottle when target is sponge/cloth), "
            "OR contains visible phone number / Zalo hotline / big third-party shop logo watermark / heavy burned-in full-screen ad banners.\n"
            "- KEEP ONLY if genuinely demonstrating the target product category or exact cleaning/use pain-point with clean usable footage.\n"
            'Reply ONLY JSON: {"verdict":"KEEP or REJECT","reason_zh":"15字内原因"}'
        )
        res, _ = _sm._call_vlm_json(prompt, imgs, cfg)
        v = str((res or {}).get("verdict") or "KEEP").upper()
        return (v == "KEEP"), str((res or {}).get("reason_zh") or "")
    except Exception as exc:
        return True, f"vlm_skip:{exc}"


def _slice_video_into_bank(raw_mp4: Path, sku_dir: Path, tag: str) -> int:
    """Slice one fresh source video into up to 5 non-overlapping 9:16 30fps clips across all 5 shot slots."""
    dur = _probe_duration(raw_mp4)
    if dur < 7.5:
        return 0

    seg_len = 3.6 if dur >= 19.0 else max(2.6, (dur - 0.8) / 5.0)
    # 5 evenly spaced non-overlapping windows spanning intro -> demo -> proof -> closeup -> packshot
    starts = [
        0.35,
        max(seg_len + 0.5, dur * 0.22),
        max(seg_len * 2 + 0.6, dur * 0.44),
        max(seg_len * 3 + 0.7, dur * 0.66),
        max(0.5, dur - seg_len - 0.35),
    ]
    added = 0
    for slot, ss in zip(SLOTS, starts):
        if ss + 2.0 > dur:
            continue
        out_dir = sku_dir / "shot_bank" / slot
        out_dir.mkdir(parents=True, exist_ok=True)
        out_mp4 = out_dir / f"wf24_{tag}_{slot[:2]}.mp4"
        if out_mp4.exists():
            continue
        cmd = [
            FFMPEG, "-y", "-ss", f"{ss:.2f}", "-t", f"{seg_len:.2f}", "-i", str(raw_mp4),
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(out_mp4),
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=45, creationflags=_NOWIN)
            ok, mot = _passes_visual_qc(out_mp4)
            if ok:
                added += 1
            else:
                out_mp4.unlink(missing_ok=True)
        except Exception:
            out_mp4.unlink(missing_ok=True)
    return added


def _download_raw(stream_url: str, source_url: str, dest: Path) -> bool:
    tmp = dest.with_suffix(".tmp")
    if stream_url:
        try:
            req = urllib.request.Request(stream_url, headers={"User-Agent": _UA, "Referer": "https://www.facebook.com/"})
            with urllib.request.urlopen(req, timeout=40) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            if tmp.exists() and tmp.stat().st_size >= 80_000:
                tmp.replace(dest)
                return True
        except Exception:
            pass
        tmp.unlink(missing_ok=True)

    if source_url:
        try:
            ff_dir = wf21._get_ffmpeg_dir()
            cmd = wf21._get_ytdlp_cmd() + [
                "-f", "bv*[ext=mp4][height<=1080]+ba[ext=m4a]/b[ext=mp4]/b",
                "--merge-output-format", "mp4", "--no-playlist", "--no-warnings",
                "-o", str(dest),
            ]
            if ff_dir:
                cmd += ["--ffmpeg-location", ff_dir]
            cmd.append(source_url)
            subprocess.run(cmd, capture_output=True, timeout=75, creationflags=_NOWIN)
            return dest.exists() and dest.stat().st_size >= 80_000
        except Exception:
            return False
    return False


def replenish_sku(sku: str, max_new_videos: int = 5) -> dict:
    prof = SKU_SEARCH_PROFILES.get(sku)
    if not prof:
        return {"ok": False, "error": f"Unknown SKU {sku}"}
    sku_dir = PRODUCTS_DIR / sku
    raw_dir = sku_dir / "raw_videos_wf24"
    raw_dir.mkdir(parents=True, exist_ok=True)
    ledger_p = sku_dir / "wf24_harvest_ledger.json"
    try:
        ledger = json.loads(ledger_p.read_text(encoding="utf-8"))
    except Exception:
        ledger = {"harvested_ids": []}
    seen = set(ledger.get("harvested_ids") or [])

    # Harvest fresh candidates from Meta Ad Library VN (direct HD MP4) + YouTube Shorts VN
    kw_rows = [{"id": idx + 1, "keyword": kw} for idx, kw in enumerate(prof["keywords"][:2])]
    meta_map = wf21.scan_meta_ad_library_vn_batch(kw_rows, max_ads_per_kw=8)
    cands: list[dict] = []
    for lst in meta_map.values():
        cands.extend(lst)
    for kw in prof["keywords"][:2]:
        cands.extend(wf21.scan_youtube_shorts_vn(0, kw, max_vids=5))

    # Deduplicate and skip already-harvested
    fresh = []
    local_seen = set()
    for c in cands:
        eid = f"{c['platform']}_{c['external_id']}"
        if eid in seen or eid in local_seen:
            continue
        local_seen.add(eid)
        fresh.append((eid, c))

    vids_done = 0
    clips_added = 0
    for eid, c in fresh:
        if vids_done >= max_new_videos:
            break
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", eid)[:34]
        raw_mp4 = raw_dir / f"{safe_id}.mp4"
        ok = raw_mp4.exists() or _download_raw(c.get("video_stream_url") or "", c.get("source_url") or "", raw_mp4)
        if not ok:
            continue
        vlm_ok, vlm_reason = _vlm_screen_raw_source(raw_mp4, sku_dir, prof["name_zh"])
        if not vlm_ok:
            seen.add(eid)
            print(f"[WF24][{sku}] REJECTED off-topic/watermark source {safe_id}: {vlm_reason}", flush=True)
            raw_mp4.unlink(missing_ok=True)
            continue
        n_add = _slice_video_into_bank(raw_mp4, sku_dir, safe_id)
        seen.add(eid)
        if n_add > 0:
            vids_done += 1
            clips_added += n_add
            print(f"[WF24][{sku}] +{n_add} fresh clips from {safe_id}", flush=True)
        # Clean up raw source after slicing to keep D: drive lean
        raw_mp4.unlink(missing_ok=True)

    ledger["harvested_ids"] = sorted(seen)
    ledger["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ledger_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

    counts_after = {
        s: len(list((sku_dir / "shot_bank" / s).glob("*.mp4"))) if (sku_dir / "shot_bank" / s).exists() else 0
        for s in SLOTS
    }
    return {"ok": True, "sku": sku, "videos_sliced": vids_done, "clips_added": clips_added, "bank_after": counts_after}


def main():
    ap = argparse.ArgumentParser(description="WF24 Fresh Multi-Angle Shot-Bank Auto-Replenisher")
    ap.add_argument(
        "--skus",
        default="bathroom_magic_eraser_vn,eyebrow_razor_fulltest,oval_face_sponge_vn,laptop_stand_mini_vn,dishcloth_zero_vn",
    )
    ap.add_argument("--max-videos", type=int, default=4, help="Max new source videos per SKU")
    args = ap.parse_args()

    out = []
    for sku in [s.strip() for s in args.skus.split(",") if s.strip()]:
        out.append(replenish_sku(sku, max_new_videos=args.max_videos))
    print(json.dumps({"ok": True, "results": out}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
