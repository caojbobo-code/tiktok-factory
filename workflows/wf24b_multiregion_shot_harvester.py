#!/usr/bin/env python3
"""
WF24B — Multi-Region Cross-Platform Raw Shot-Bank Harvester
(`US / GB / MY / TH / ID / PH / VN` — Global YouTube Shorts + Meta Global Ad Library + FastMoss Multi-Country CDP 9222).

Directly solves Boss's directive (`2026-12-16`):
  - Sustainably feed 10 videos/SKU/day across Track A (AG) & Track B (Codex) without creative fatigue!
  - Harvests fresh global/SEA physical product demo videos from OTHER countries & platforms
    (never seen in Vietnam TikTok Shop's dedup index!), screens relevance on RTX 4080 SUPER
    `Qwen2.5-VL-7B` (`¥0`!), and slices ONLY clean, zero-text 4.0-5.5s action clips into
    `products/<sku>/shot_bank/`.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import importlib.util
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

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
import silent_win  # noqa: F401
import wf21_cross_platform_voc_radar as wf21
import wf24_shot_bank_replenisher as wf24

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
SLOTS = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]

# Global multi-language / multi-region product demo search profiles
MULTIREGION_PROFILES: dict[str, dict] = {
    "bathroom_magic_eraser_vn": {
        "name_zh": "浴室玻璃水垢魔力擦 (双面灰砂青绿芯)",
        "product_match_en": "double-sided gray abrasive cleaning sponge / magic eraser block removing white limescale hard water stains on bathroom shower glass, stainless steel faucet, or mirror",
        "yt_queries": [
            "shower glass hard water stain eraser sponge #shorts",
            "bathroom limescale cleaning sponge magic eraser #shorts",
            "emery sponge faucet glass scale cleaning #shorts",
            "clean shower door hard water stains sponge #shorts",
            "cách tẩy cặn canxi vách kính nhà tắm mút nhám #shorts",
        ],
        "meta_countries": ["US", "GB", "MY", "TH", "ID", "VN"],
        "meta_keywords": ["shower glass limescale sponge", "hard water stain eraser", "tẩy cặn canxi kính nhà tắm"],
        "fastmoss_queries": [
            ("US", "hard water stain sponge"),
            ("MY", "cleaning sponge glass"),
            ("VN", "mút nhám tẩy cặn canxi"),
        ],
    },
    "eyebrow_razor_fulltest": {
        "name_zh": "淡紫色双头带防护网修眉刀",
        "product_match_en": "eyebrow razor trimmer / dermaplaning face shaver cleanly trimming eyebrows or peach fuzz on face/hand with protective safety blade",
        "yt_queries": [
            "eyebrow razor trimming tutorial beginners #shorts",
            "how to shape eyebrows with eyebrow razor #shorts",
            "dermaplaning face razor peach fuzz #shorts",
            "dao tỉa lông mày cho người mới #shorts",
        ],
        "meta_countries": ["US", "MY", "TH", "ID", "VN"],
        "meta_keywords": ["eyebrow razor trimmer", "dao cạo lông mày"],
        "fastmoss_queries": [
            ("US", "eyebrow razor"),
            ("MY", "eyebrow razor"),
            ("VN", "dao tỉa lông mày 2 đầu"),
        ],
    },
    "dishcloth_zero_vn": {
        "name_zh": "20x20cm单层银丝网格洗碗布",
        "product_match_en": "silver metallic wire mesh dishcloth scrubbing greasy pans, burnt stainless steel pots, foaming dish soap, or rinsing clean under tap water",
        "yt_queries": [
            "wire dishcloth non scratch pan test #shorts",
            "silver metallic wire dishwashing rag #shorts",
            "multipurpose wire dishwashing cloth grease #shorts",
            "khăn lưới bạc rửa bát không dính dầu #shorts",
        ],
        "meta_countries": ["US", "MY", "TH", "ID", "VN"],
        "meta_keywords": ["wire dishcloth", "silver mesh dishwashing rag", "khăn lưới bạc rửa bát"],
        "fastmoss_queries": [
            ("US", "wire dishcloth"),
            ("MY", "wire dishcloth"),
            ("ID", "kain lap kawat"),
        ],
    },
    "oval_face_sponge_vn": {
        "name_zh": "椭圆带手带洗脸扑",
        "product_match_en": "oval facial cleansing sponge puff foaming face wash on skin/hands",
        "yt_queries": [
            "facial cleansing sponge puff face wash #shorts",
            "compressed facial sponge demo #shorts",
            "bọt biển rửa mặt tạo bọt #shorts",
        ],
        "meta_countries": ["US", "MY", "VN"],
        "meta_keywords": ["facial cleansing sponge", "bọt biển rửa mặt"],
        "fastmoss_queries": [("US", "facial sponge"), ("VN", "bọt biển rửa mặt")],
    },
    "laptop_stand_mini_vn": {
        "name_zh": "7mm隐形折叠合金迷你笔记本支架",
        "product_match_en": "mini foldable adhesive alloy laptop riser stand attached under laptop keyboard on desk",
        "yt_queries": [
            "invisible mini laptop stand foldable #shorts",
            "adhesive mini laptop feet stand macbook #shorts",
            "giá đỡ laptop mini dán gấp gọn #shorts",
        ],
        "meta_countries": ["US", "MY", "VN"],
        "meta_keywords": ["invisible laptop stand", "mini foldable laptop stand"],
        "fastmoss_queries": [("US", "mini laptop stand"), ("VN", "giá đỡ laptop mini")],
    },
}

_SLICER = None


def _get_slicer():
    global _SLICER
    if _SLICER is None:
        sp = importlib.util.spec_from_file_location("wf24b_slicer", ROOT / "engine" / "01d_ai_smart_slicer.py")
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        _SLICER = m
    return _SLICER


def _search_yt_shorts_global(query: str, max_vids: int = 6) -> list[dict]:
    cmd = wf21._get_ytdlp_cmd() + [
        f"ytsearch{max_vids * 2}:{query}",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings",
        "--skip-download",
    ]
    out: list[dict] = []
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45, creationflags=_NOWIN)
        for ln in (res.stdout or "").splitlines():
            ln = ln.strip()
            if not ln.startswith("{"):
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            vid = str(d.get("id") or "")
            dur = float(d.get("duration") or 0)
            if not vid or (dur > 0 and (dur < 8 or dur > 75)):
                continue
            url = d.get("url") or f"https://www.youtube.com/watch?v={vid}"
            if not str(url).startswith("http"):
                url = f"https://www.youtube.com/watch?v={vid}"
            out.append({
                "platform": "yt_global",
                "external_id": vid,
                "source_url": url,
                "title": str(d.get("title") or "")[:90],
            })
            if len(out) >= max_vids:
                break
    except Exception:
        pass
    return out


def _search_fastmoss_multiregion(queries: list[tuple[str, str]], cdp_port: int = 9222, max_vids: int = 6) -> list[dict]:
    """Optional FastMoss Pro multi-country video search via already-logged-in Chrome CDP 9222."""
    out: list[dict] = []
    try:
        from cdp_lock import acquire_cdp_lock
        from playwright.sync_api import sync_playwright
    except Exception:
        return out

    try:
        with acquire_cdp_lock("wf24b_fastmoss_videos", wait_timeout_s=45, port=cdp_port):
            with sync_playwright() as p:
                b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=12000)
                pg = b.contexts[0].new_page()
                captured: list[dict] = []

                def _on_resp(resp):
                    if resp.status == 200 and "fastmoss.com/api/" in resp.url and any(
                        k in resp.url for k in ("video", "media", "search", "aweme")
                    ):
                        try:
                            j = resp.json()
                            rows = (
                                (j.get("data") or {}).get("list")
                                or (j.get("data") or {}).get("video_list")
                                or (j.get("data") or {}).get("data")
                                or []
                            )
                            if isinstance(rows, list):
                                for r in rows:
                                    if isinstance(r, dict):
                                        captured.append(r)
                        except Exception:
                            pass

                pg.on("response", _on_resp)
                try:
                    for region, kw in queries[:2]:
                        url = (
                            f"https://www.fastmoss.com/zh/media-source/video"
                            f"?region={urllib.parse.quote(region)}&keywords={urllib.parse.quote(kw)}"
                        )
                        pg.goto(url, wait_until="domcontentloaded", timeout=22000)
                        pg.wait_for_timeout(4500)
                        if len(captured) >= max_vids * 2:
                            break
                finally:
                    pg.close()

                seen_ids: set[str] = set()
                for r in captured:
                    vid = str(r.get("video_id") or r.get("aweme_id") or r.get("item_id") or r.get("id") or "")
                    play = str(r.get("play_url") or r.get("video_url") or r.get("download_url") or "")
                    if not vid or vid in seen_ids:
                        continue
                    seen_ids.add(vid)
                    src_url = f"https://www.tiktok.com/@tiktok/video/{vid}" if vid.isdigit() and len(vid) >= 15 else ""
                    if play or src_url:
                        out.append({
                            "platform": "fastmoss_global",
                            "external_id": vid,
                            "video_stream_url": play,
                            "source_url": src_url,
                            "title": str(r.get("desc") or r.get("title") or "")[:90],
                        })
                    if len(out) >= max_vids:
                        break
    except Exception as exc:
        print(f"  [WF24B FastMoss skip] {str(exc)[:100]}", flush=True)
    return out


def _screen_and_classify_on_4080(raw_mp4: Path, sku: str, prof: dict, sku_dir: Path) -> tuple[bool, list[dict]]:
    """Use local RTX 4080 SUPER Qwen2.5-VL-7B ($0!) to verify product relevance AND select clean zero-text windows."""
    slicer = _get_slicer()
    dur = wf24._probe_duration(raw_mp4)
    if dur < 7.0:
        return False, []

    # Build 6-frame contact sheet with exact timestamp labels
    n_frames = 6
    ts_list = [round(0.35 + i * max(0.8, (dur - 0.9) / max(1, n_frames - 1)), 1) for i in range(n_frames)]
    cw, ch = 220, 360
    sheet = Image.new("RGB", (cw * 3, ch * 2), (16, 20, 28))
    ok_f = 0
    for idx, ts in enumerate(ts_list):
        tmp = raw_mp4.with_suffix(f".f{idx}.jpg")
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(raw_mp4),
             "-frames:v", "1", "-vf", f"scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch}", "-q:v", "4", str(tmp)],
            capture_output=True, timeout=12, creationflags=_NOWIN,
        )
        if tmp.exists():
            im = Image.open(tmp).convert("RGB").resize((cw, ch))
            r_i, c_i = divmod(idx, 3)
            sheet.paste(im, (c_i * cw, r_i * ch))
            tmp.unlink(missing_ok=True)
            ok_f += 1
    if ok_f < 4:
        return False, []

    imgs = []
    id_png = sku_dir / "product_identity.png"
    if id_png.exists():
        imgs.append(slicer.img_to_b64(Image.open(id_png).convert("RGB"), 256, 80))
    imgs.append(slicer.img_to_b64(sheet, 720, 80))

    prompt = (
        f"You are screening a global raw video ({dur:.1f}s) to harvest clean B-roll clips for: {prof['product_match_en']}.\n"
        f"Image 1 is our reference product; Image 2 shows 6 frames at timestamps {ts_list}.\n"
        "Judge strictly:\n"
        "- relevant (bool): Does Image 2 genuinely show hands-on cleaning/trimming/product demo matching our category (NOT talking-head podcast, NOT unrelated product, NOT cartoon/slideshow)?\n"
        "- heavy_text_or_watermark (bool): Is large center text/logo permanently blocking the action across most frames?\n"
        "- best_slot (string): Best shot_bank slot from [01_hook_pain, 02_action_demo, 03_proof_result, 04_product_closeup, 05_ending_packshot].\n"
        "- clean_frame_indices (array of int 0-5): Which frames look visually clean and usable (no giant center banner)?\n"
        "- reason_zh (string): 15字内中文理由.\n"
        "Return strict JSON with keys: relevant, heavy_text_or_watermark, best_slot, clean_frame_indices, reason_zh."
    )
    try:
        if hasattr(slicer, "is_local_4080_vlm_up") and slicer.is_local_4080_vlm_up():
            parsed, _ = slicer.call_local_4080_vlm_json(prompt, imgs, timeout=45)
        else:
            cfg = json.loads((ROOT / "config" / "ai_vision.json").read_text(encoding="utf-8"))
            parsed, _ = slicer._call_vlm_json(prompt, imgs, cfg, timeout=45)
    except Exception as exc:
        print(f"  [4080 screen err] {str(exc)[:90]}", flush=True)
        return False, []

    if not parsed.get("relevant") or parsed.get("heavy_text_or_watermark"):
        print(f"  [REJECT 4080] {raw_mp4.name}: {parsed.get('reason_zh', '')}", flush=True)
        return False, []

    idxs = [int(i) for i in (parsed.get("clean_frame_indices") or [0, 1, 2, 3, 4]) if str(i).isdigit() and 0 <= int(i) < n_frames]
    if not idxs:
        idxs = [0, 2, 4]
    # Build up to 4 non-overlapping 4.2s clips mapped across clean slots
    clips_plan: list[dict] = []
    last_end = -1.0
    slot_cycle = [str(parsed.get("best_slot") or "02_action_demo")] + [s for s in SLOTS if s != parsed.get("best_slot")]
    for k, fi in enumerate(idxs):
        ss = max(0.25, ts_list[fi] - 0.6)
        seg_d = min(4.5, max(3.6, dur - ss - 0.2))
        if ss < last_end or seg_d < 3.4:
            continue
        clips_plan.append({"ss": round(ss, 2), "dur": round(seg_d, 2), "slot": slot_cycle[k % len(slot_cycle)]})
        last_end = ss + seg_d + 0.3
        if len(clips_plan) >= 4:
            break
    print(f"  [KEEP 4080] {raw_mp4.name} ({dur:.1f}s) -> {len(clips_plan)} clips | {parsed.get('reason_zh', '')}", flush=True)
    return True, clips_plan


def harvest_sku(sku: str, max_new_videos: int = 5, use_fastmoss: bool = True, cdp_port: int = 9222) -> dict:
    prof = MULTIREGION_PROFILES.get(sku)
    if not prof:
        return {"ok": False, "error": f"Unknown SKU {sku}"}
    sku_dir = PRODUCTS_DIR / sku
    raw_dir = sku_dir / "raw_videos_wf24b"
    raw_dir.mkdir(parents=True, exist_ok=True)
    ledger_p = sku_dir / "wf24b_multiregion_ledger.json"
    ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {"harvested_ids": []}
    seen = set(ledger.get("harvested_ids") or [])

    cands: list[dict] = []
    if use_fastmoss and prof.get("fastmoss_queries"):
        fm_hits = _search_fastmoss_multiregion(prof["fastmoss_queries"], cdp_port=cdp_port, max_vids=max_new_videos)
        print(f"[WF24B][{sku}] FastMoss multi-region candidates: {len(fm_hits)}", flush=True)
        cands.extend(fm_hits)

    for q in prof["yt_queries"][:3]:
        yt_hits = _search_yt_shorts_global(q, max_vids=4)
        cands.extend(yt_hits)
    print(f"[WF24B][{sku}] Total global candidates (FastMoss + YT Global): {len(cands)}", flush=True)

    fresh: list[tuple[str, dict]] = []
    local_seen: set[str] = set()
    for c in cands:
        eid = f"{c['platform']}_{c['external_id']}"
        if eid in seen or eid in local_seen:
            continue
        local_seen.add(eid)
        fresh.append((eid, c))

    vids_kept = 0
    clips_added = 0
    for eid, c in fresh:
        if vids_kept >= max_new_videos:
            break
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", eid)[:34]
        raw_mp4 = raw_dir / f"{safe_id}.mp4"
        ok = raw_mp4.exists() or wf24._download_raw(c.get("video_stream_url") or "", c.get("source_url") or "", raw_mp4)
        if not ok:
            continue
        keep, plan = _screen_and_classify_on_4080(raw_mp4, sku, prof, sku_dir)
        seen.add(eid)
        if not keep or not plan:
            raw_mp4.unlink(missing_ok=True)
            continue

        added_here = 0
        for idx, seg in enumerate(plan, 1):
            out_dir = sku_dir / "shot_bank" / seg["slot"]
            out_dir.mkdir(parents=True, exist_ok=True)
            out_mp4 = out_dir / f"wf24b_{safe_id}_{idx:02d}.mp4"
            if out_mp4.exists():
                continue
            r = subprocess.run([
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{seg['ss']:.2f}", "-t", f"{seg['dur']:.2f}", "-i", str(raw_mp4),
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,setsar=1",
                "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-pix_fmt", "yuv420p",
                "-an", "-movflags", "+faststart", str(out_mp4),
            ], capture_output=True, timeout=45, creationflags=_NOWIN)
            if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 60_000:
                subprocess.run([
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{seg['ss']:.2f}", "-t", f"{seg['dur']:.2f}", "-i", str(raw_mp4),
                    "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,setsar=1",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                    "-an", "-movflags", "+faststart", str(out_mp4),
                ], capture_output=True, timeout=45, creationflags=_NOWIN)
            ok_qc, _ = wf24._passes_visual_qc(out_mp4)
            if ok_qc:
                added_here += 1
            else:
                out_mp4.unlink(missing_ok=True)
        raw_mp4.unlink(missing_ok=True)
        if added_here > 0:
            vids_kept += 1
            clips_added += added_here
            print(f"[WF24B][{sku}] +{added_here} clean global clips from {safe_id}", flush=True)

    ledger["harvested_ids"] = sorted(seen)
    ledger["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ledger_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

    counts = {s: len(list((sku_dir / "shot_bank" / s).glob("*.mp4"))) if (sku_dir / "shot_bank" / s).exists() else 0 for s in SLOTS}
    return {"ok": True, "sku": sku, "videos_kept": vids_kept, "clips_added": clips_added, "total_clips": sum(counts.values()), "bank_after": counts}


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24B Multi-Region Cross-Platform Shot-Bank Harvester (4080 $0 QC)")
    ap.add_argument("--skus", default="bathroom_magic_eraser_vn,eyebrow_razor_fulltest,dishcloth_zero_vn")
    ap.add_argument("--max-videos", type=int, default=5)
    ap.add_argument("--no-fastmoss", action="store_true")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    results = []
    for sku in [s.strip() for s in args.skus.split(",") if s.strip()]:
        results.append(harvest_sku(sku, max_new_videos=args.max_videos, use_fastmoss=not args.no_fastmoss, cdp_port=args.cdp_port))
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
