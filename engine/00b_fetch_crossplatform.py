#!/usr/bin/env python3
"""Fetch cross-platform (non-Vietnam) videos: non-VN TikTok URLs + China Bilibili short videos."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import imageio_ffmpeg
import yt_dlp


def get_ffmpeg_exe() -> str:
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def short_filter(info: dict, *, incomplete: bool):
    if incomplete:
        return None
    d = info.get("duration") or 0
    if d < 5 or d > 95:
        return f"dur {d}s"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    args = ap.parse_args()

    ff = get_ffmpeg_exe()
    sku = Path(args.sku_dir)
    raw = sku / "raw_videos"
    cross_dir = raw / "cross_platform"
    cross_dir.mkdir(parents=True, exist_ok=True)

    report = []

    # 1. Non-VN TikTok URLs (US/EU, AU, PH, TH)
    url_file = raw / "urls_crossplatform.txt"
    if url_file.exists():
        urls = [l.strip() for l in url_file.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
        tt_opts = {
            "format": "bv*+ba/best",
            "merge_output_format": "mp4",
            "ffmpeg_location": ff,
            "outtmpl": str(cross_dir / "xtt_%(id)s.%(ext)s"),
            "ignoreerrors": True,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 20,
            "sleep_interval": 1,
            "retries": 2,
        }
        with yt_dlp.YoutubeDL(tt_opts) as ydl:
            for u in urls:
                try:
                    info = ydl.extract_info(u, download=True)
                    if not info:
                        continue
                    vid = info["id"]
                    f = cross_dir / f"xtt_{vid}.mp4"
                    if f.exists() and f.stat().st_size > 50_000:
                        item = {"source": "X_TIKTOK", "id": vid, "creator": info.get("uploader", ""), "duration": info.get("duration"), "file": f.name, "url": u}
                        report.append(item)
                        print(f"[X-TikTok OK] {f.name} ({item['duration']}s) @{item['creator']}", flush=True)
                except Exception as exc:
                    print(f"[X-TikTok Warn] {u}: {exc}", flush=True)

    # 2. China Bilibili short videos (dual-ended razor / balloon test / peach test)
    bili_queries = [
        "bilisearch5:双头修眉刀",
        "bilisearch5:修眉刀 刮气球",
        "bilisearch5:修眉刀 刮水蜜桃",
        "bilisearch5:尔木萄 修眉刀",
    ]
    bili_opts = {
        "format": "bv*[ext=mp4][height<=1080]+ba[ext=m4a]/b[ext=mp4]/b",
        "merge_output_format": "mp4",
        "ffmpeg_location": ff,
        "outtmpl": str(cross_dir / "xbili_%(id)s.%(ext)s"),
        "match_filter": short_filter,
        "ignoreerrors": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "retries": 2,
    }
    with yt_dlp.YoutubeDL(bili_opts) as ydl:
        for bq in bili_queries:
            print(f"[Bili Search] {bq}", flush=True)
            try:
                res = ydl.extract_info(bq, download=True)
                for e in (res or {}).get("entries") or []:
                    if not e:
                        continue
                    vid = e["id"]
                    f = cross_dir / f"xbili_{vid}.mp4"
                    if f.exists() and f.stat().st_size > 50_000:
                        item = {"source": "CN_BILIBILI", "id": vid, "title": e.get("title", ""), "duration": e.get("duration"), "file": f.name}
                        report.append(item)
                        print(f"  [Bili OK] {f.name} ({item['duration']}s) - {item['title'][:36]}", flush=True)
            except Exception as exc:
                print(f"  [Bili Warn] {bq}: {exc}", flush=True)

    (cross_dir / "cross_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Cross-platform fetch complete: {len(report)} videos saved in {cross_dir}", flush=True)


if __name__ == "__main__":
    main()
