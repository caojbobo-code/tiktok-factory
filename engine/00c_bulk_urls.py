#!/usr/bin/env python3
"""Parallel bulk downloader for a URL list (TikTok/Douyin/Reels). Skips photo/audio-only posts.
Output names: tt_<creator>_<id>.mp4 so the remix engine can enforce one-creator-per-video diversity.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import re
import shutil
import imageio_ffmpeg
import yt_dlp

FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def creator_of(url: str) -> str:
    m = re.search(r"@([^/]+)/", url)
    return re.sub(r"[^A-Za-z0-9]", "", m.group(1))[:20] if m else "unk"


def dl_one(url: str, out_dir: Path) -> str:
    vid = (re.search(r"/(?:video|photo)/(\d+)", url) or [None, None])[1]
    if "/photo/" in url:
        return f"SKIP photo {url}"
    cr = creator_of(url)
    final = out_dir / f"tt_{cr}_{vid}.mp4"
    if final.exists():
        return f"EXIST {final.name}"
    opts = {
        "format": "bv*+ba/b",
        "merge_output_format": "mp4",
        "ffmpeg_location": FF,
        "outtmpl": str(out_dir / f"_tmp_{vid}.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "retries": 3,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=True)
    except Exception as exc:
        for f in out_dir.glob(f"_tmp_{vid}.*"):
            f.unlink(missing_ok=True)
        return f"FAIL {vid}: {str(exc)[:90]}"
    got = list(out_dir.glob(f"_tmp_{vid}.*"))
    vids = [f for f in got if f.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
    for f in got:
        if f not in vids:
            f.unlink(missing_ok=True)
    if not vids or not (info or {}).get("vcodec", "x") or (info or {}).get("vcodec") == "none":
        for f in vids:
            f.unlink(missing_ok=True)
        return f"SKIP audio-only/photo {vid}"
    vids[0].replace(final)
    return f"OK {final.name}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    urls = []
    for ln in Path(a.urls).read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln.startswith("http") and ln not in urls:
            urls.append(ln)
    print(f"Total URLs: {len(urls)}", flush=True)
    ok = 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(dl_one, u, out) for u in urls]
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            if r.startswith(("OK", "EXIST")):
                ok += 1
            print(f"[{i}/{len(urls)}] {r}", flush=True)
    print(f"DONE: {ok} videos ready in {out}", flush=True)


if __name__ == "__main__":
    main()
