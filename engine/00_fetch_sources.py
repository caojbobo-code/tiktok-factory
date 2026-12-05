#!/usr/bin/env python3
"""Step 0: Multi-region matching-product short video finder & parallel downloader.

Two sanctioned, CAPTCHA-free sourcing modes:
1. Fast 2-phase multi-region search via YouTube Shorts (US/EU, MY/SG, ID/SEA, TH/SEA, CN):
   - Phase 1: extract_flat across all region keywords (fast, seconds per query)
   - Phase 2: 4-thread parallel download of 9:16 vertical short clips (8s-65s, width<=720)
2. Batch URL download from raw_videos/urls.txt (TikTok, Douyin, YouTube Shorts, Reels, etc.).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from urllib.parse import quote_plus
import imageio_ffmpeg
import yt_dlp


def try_tikwm_download(url: str, raw_dir: Path, custom_stem: str | None = None) -> dict | None:
    """Resolve TikTok Shop / creator video via public tikwm no-watermark API (skips photo posts cleanly)."""
    if "tiktok.com" not in url.lower():
        return None
    api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(url)
    req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("code") != 0 or not payload.get("data"):
        return None
    d = payload["data"]
    if d.get("images"):
        return {"skipped_photo": True}
    play_url = d.get("play") or d.get("wmplay")
    vid = str(d.get("id") or "")
    author = (d.get("author") or {}).get("unique_id") or "tt"
    if not play_url or not vid:
        return None
    safe_author = "".join(c for c in author if c.isalnum())[:16] or "tt"
    fname = f"{custom_stem}.mp4" if custom_stem else f"tt_{safe_author}_{vid}.mp4"
    out_path = raw_dir / fname
    if not out_path.exists() or out_path.stat().st_size < 50_000:
        vreq = urllib.request.Request(play_url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.tiktok.com/"})
        with urllib.request.urlopen(vreq, timeout=30) as vresp:
            out_path.write_bytes(vresp.read())
    if out_path.stat().st_size < 50_000:
        out_path.unlink(missing_ok=True)
        return None
    return {
        "region": "URL_LIST",
        "id": vid,
        "creator": author,
        "title": d.get("title", ""),
        "duration": d.get("duration"),
        "file": out_path.name,
        "url": url,
    }


def get_ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    return imageio_ffmpeg.get_ffmpeg_exe()


def match_vertical_short(info: dict, *, incomplete: bool):
    if incomplete:
        return None
    dur = info.get("duration") or 0
    if dur < 8 or dur > 65:
        return f"Duration {dur}s outside 8-65s"
    w = info.get("width") or 0
    h = info.get("height") or 0
    if w > 0 and h > 0 and h < w:
        return f"Horizontal ({w}x{h})"
    return None


def collect_candidates(queries_by_region: dict[str, list[str]], per_query: int, already_ids: set[str]) -> list[dict]:
    """Fast flat metadata harvest using YouTube's Short-duration filter (sp=EgIYAQ%3D%3D)."""
    cands = []
    seen = set(already_ids)
    flat_opts = {
        "extract_flat": True,
        "playlistend": per_query,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "socket_timeout": 15,
    }
    with yt_dlp.YoutubeDL(flat_opts) as ydl:
        for region, queries in queries_by_region.items():
            for q in queries:
                search_url = f"https://www.youtube.com/results?search_query={quote_plus(q)}&sp=EgIYAQ%3D%3D"
                try:
                    res = ydl.extract_info(search_url, download=False)
                except Exception as exc:
                    print(f"[Warn] flat search failed '{q}': {exc}", flush=True)
                    continue
                entries = (res or {}).get("entries") or []
                added = 0
                for e in entries:
                    if not e:
                        continue
                    vid = e.get("id")
                    if not vid or vid in seen:
                        continue
                    dur = e.get("duration")
                    if dur is not None and (dur < 8 or dur > 65):
                        continue
                    seen.add(vid)
                    url = e.get("url") or f"https://www.youtube.com/watch?v={vid}"
                    if not url.startswith("http"):
                        url = f"https://www.youtube.com/watch?v={vid}"
                    cands.append({
                        "region": region,
                        "query": q,
                        "id": vid,
                        "title": e.get("title", ""),
                        "duration": dur,
                        "url": url,
                    })
                    added += 1
                print(f"[Harvest:{region}] '{q}' -> +{added} candidates (total pool: {len(cands)})", flush=True)
    return cands


def download_one(cand: dict, raw_dir: Path, ff_exe: str, video_only: bool) -> dict | None:
    region = cand["region"]
    vid = cand["id"]
    # Note: for 9:16 vertical videos (720x1280), filter by width<=720 (NOT height<=720!)
    fmt = (
        "bv*[ext=mp4][width<=720]/b[ext=mp4][width<=720]/bv*[width<=720]/b[width<=720]/b"
        if video_only
        else "bv*[ext=mp4][width<=720]+ba[ext=m4a]/b[ext=mp4][width<=720]/b"
    )
    out_tmpl = str(raw_dir / f"net_{region}_{vid}.%(ext)s")
    ydl_opts = {
        "format": fmt,
        "merge_output_format": "mp4",
        "ffmpeg_location": ff_exe,
        "outtmpl": out_tmpl,
        "match_filter": match_vertical_short,
        "ignoreerrors": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 15,
        "retries": 2,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(cand["url"], download=True)
            if not info:
                return None
    except Exception:
        return None

    # Find downloaded file (mp4 or webm/mkv) and normalize to .mp4 if needed
    matches = list(raw_dir.glob(f"net_{region}_{vid}.*"))
    if not matches:
        return None
    fpath = matches[0]
    final_mp4 = raw_dir / f"net_{region}_{vid}.mp4"
    if fpath.suffix.lower() != ".mp4":
        try:
            subprocess.run([ff_exe, "-y", "-hide_banner", "-loglevel", "error", "-i", str(fpath), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-an", str(final_mp4)], check=True)
            fpath.unlink(missing_ok=True)
        except Exception:
            fpath.unlink(missing_ok=True)
            return None
    if not final_mp4.exists() or final_mp4.stat().st_size < 30_000:
        final_mp4.unlink(missing_ok=True)
        return None

    return {
        "region": region,
        "query": cand["query"],
        "id": vid,
        "title": info.get("title", cand["title"]),
        "duration": info.get("duration", cand["duration"]),
        "views": info.get("view_count"),
        "file": final_mp4.name,
        "url": cand["url"],
    }


def download_from_urls_file(urls_file: Path, raw_dir: Path, ff_exe: str) -> list[dict]:
    if not urls_file.exists():
        return []
    urls = [ln.strip() for ln in urls_file.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not urls:
        return []

    archive = raw_dir / "_downloaded_ids.txt"
    downloaded = []
    ydl_opts = {
        # Compatible with TikTok, Douyin, Bilibili, Reels, YouTube (avoids rejecting unknown vcodec tags)
        "format": "bv*+ba/best",
        "merge_output_format": "mp4",
        "ffmpeg_location": ff_exe,
        "outtmpl": str(raw_dir / "url_%(extractor)s_%(id)s.%(ext)s"),
        "download_archive": str(archive),
        "ignoreerrors": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "sleep_interval": 2,
        "max_sleep_interval": 4,
        "retries": 2,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for u in urls:
            if "tiktok.com" in u.lower():
                try:
                    tw = try_tikwm_download(u, raw_dir)
                    time.sleep(1.1)
                    if tw and tw.get("skipped_photo"):
                        print(f"[Skip Photo] {u}", flush=True)
                        continue
                    if tw and tw.get("file"):
                        downloaded.append(tw)
                        print(f"[TikWM OK] {tw['file']} ({tw.get('duration')}s)", flush=True)
                        continue
                except Exception as exc:
                    print(f"[TikWM Fallback] {u}: {exc}", flush=True)
            try:
                info = ydl.extract_info(u, download=True)
                if info:
                    fname = Path(ydl.prepare_filename(info)).with_suffix(".mp4").name
                    downloaded.append({"region": "URL_LIST", "id": info.get("id"), "title": info.get("title", ""), "duration": info.get("duration"), "file": fname, "url": u})
                    print(f"[URL OK] {fname}", flush=True)
            except Exception as exc:
                print(f"[URL Warn] {u}: {exc}", flush=True)
    return downloaded


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--per-query", type=int, default=12)
    ap.add_argument("--max-total", type=int, default=50)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--auto-ingest", action="store_true")
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    raw_dir = sku_dir / "raw_videos"
    raw_dir.mkdir(parents=True, exist_ok=True)
    profile = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    ff_exe = get_ffmpeg_exe()

    already_ids = {p.stem.split("_")[-1] for p in raw_dir.glob("net_*.mp4")}
    results = download_from_urls_file(raw_dir / "urls.txt", raw_dir, ff_exe)

    queries = profile.get("search_queries", {})
    if queries and args.max_total > 0:
        cands = collect_candidates(queries, args.per_query, already_ids)
        print(f"Starting {args.workers}-thread parallel download (target={args.max_total} from {len(cands)} candidates)...", flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {}
            cand_iter = iter(cands)
            # Prime worker queue
            for _ in range(min(args.workers * 2, len(cands))):
                c = next(cand_iter, None)
                if c:
                    futures[pool.submit(download_one, c, raw_dir, ff_exe, True)] = c

            while futures and len(results) < args.max_total:
                done_f = next(as_completed(futures))
                futures.pop(done_f)
                item = done_f.result()
                if item:
                    results.append(item)
                    print(f"  [OK {len(results)}/{args.max_total}] {item['file']} ({item['duration']}s) - {item['title'][:46]}", flush=True)
                if len(results) < args.max_total:
                    nxt = next(cand_iter, None)
                    if nxt:
                        futures[pool.submit(download_one, nxt, raw_dir, ff_exe, True)] = nxt

            for f in futures:
                f.cancel()

    report_path = raw_dir / "fetch_report.json"
    report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Fetch complete: {len(results)} new videos -> {report_path}", flush=True)

    if args.auto_ingest and results:
        ingest_py = Path(__file__).resolve().parent / "01_ingest_and_cut.py"
        subprocess.run([sys.executable, str(ingest_py), "--sku-dir", str(sku_dir)], check=True)


if __name__ == "__main__":
    main()
