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
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "workflows"))
try:
    import silent_win  # noqa: F401 - prevent flashing CMD windows during yt-dlp/ffmpeg
except Exception:
    pass
import urllib.parse
import urllib.request
from urllib.parse import quote_plus
import imageio_ffmpeg
import yt_dlp


def resolve_tikwm_meta(url: str) -> dict | None:
    """Resolve TikTok video metadata & CDN play URL via tikwm API without blocking on MP4 bytes."""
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
    return {
        "play_url": play_url,
        "id": vid,
        "creator": author,
        "safe_author": safe_author,
        "title": d.get("title", ""),
        "duration": d.get("duration"),
        "url": url,
    }


def download_cdn_mp4(meta: dict, raw_dir: Path, custom_stem: str | None = None) -> dict | None:
    """Atomically download MP4 bytes from TikWM CDN via .part temp file (prevents half-written corrupt MP4s)."""
    fname = f"{custom_stem}.mp4" if custom_stem else f"tt_{meta['safe_author']}_{meta['id']}.mp4"
    out_path = raw_dir / fname
    part_path = raw_dir / f"{fname}.part"
    if not out_path.exists() or out_path.stat().st_size < 50_000:
        vreq = urllib.request.Request(meta["play_url"], headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.tiktok.com/"})
        try:
            with urllib.request.urlopen(vreq, timeout=45) as vresp:
                part_path.write_bytes(vresp.read())
            if part_path.stat().st_size < 50_000:
                part_path.unlink(missing_ok=True)
                return None
            part_path.replace(out_path)
        except Exception:
            part_path.unlink(missing_ok=True)
            return None
    if not out_path.exists() or out_path.stat().st_size < 50_000:
        out_path.unlink(missing_ok=True)
        return None
    return {
        "region": "URL_LIST",
        "id": meta["id"],
        "creator": meta["creator"],
        "title": meta["title"],
        "duration": meta["duration"],
        "file": out_path.name,
        "url": meta["url"],
    }


def try_tikwm_download(url: str, raw_dir: Path, custom_stem: str | None = None) -> dict | None:
    """Resolve TikTok Shop / creator video via public tikwm no-watermark API (skips photo posts cleanly)."""
    meta = resolve_tikwm_meta(url)
    if not meta or meta.get("skipped_photo"):
        return meta
    return download_cdn_mp4(meta, raw_dir, custom_stem=custom_stem)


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


def download_from_urls_file(
    urls_file: Path,
    raw_dir: Path,
    ff_exe: str,
    max_per_creator: int = 0,
    failed_out: Path | None = None,
) -> list[dict]:
    if not urls_file.exists():
        return []
    import re as _re
    raw_lines = urls_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    urls: list[str] = []
    seen_u: set[str] = set()
    creator_counts: dict[str, int] = {}
    dup_creator_skipped = 0
    for ln in raw_lines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        m_url = _re.search(r"https?://[^\s,;\t\"'<>]+", s)
        if m_url:
            u = m_url.group(0).strip()
            if u in seen_u:
                continue
            if max_per_creator > 0:
                m_cr = _re.search(r"tiktok\.com/@([^/?#]+)", u, _re.I)
                if m_cr:
                    cr_key = m_cr.group(1).lower()
                    if creator_counts.get(cr_key, 0) >= max_per_creator:
                        dup_creator_skipped += 1
                        continue
                    creator_counts[cr_key] = creator_counts.get(cr_key, 0) + 1
            seen_u.add(u)
            urls.append(u)
    if not urls:
        if failed_out and urls_file == failed_out:
            failed_out.write_text("", encoding="utf-8")
        return []

    existing_vids = {p.stem.split("_")[-1] for p in raw_dir.glob("*.mp4") if p.stat().st_size > 50_000}
    total = len(urls)
    ok_cnt = 0
    cached_cnt = 0
    skip_cnt = 0
    done_cnt = 0
    failed_urls: list[str] = []
    cr_note = f" · 已按单达人上限({max_per_creator})筛除 {dup_creator_skipped} 条同达人重复" if max_per_creator > 0 else ""
    print(f"=== 开始高速流水线拉取无水印原片：队列共 {total} 条链接{cr_note} (4线程并行流拉取 · 本机已缓存 {len(existing_vids)} 条将秒跳过) ===", flush=True)
    print(f"[PROGRESS 0/{total} | 新增=0 | 已缓存=0 | 跳过=0] 准备连接下载通道...", flush=True)

    archive = raw_dir / "_downloaded_ids.txt"
    downloaded = []
    ydl_opts = {
        "format": "bv*+ba/best",
        "merge_output_format": "mp4",
        "ffmpeg_location": ff_exe,
        "outtmpl": str(raw_dir / "url_%(extractor)s_%(id)s.%(ext)s"),
        "download_archive": str(archive),
        "ignoreerrors": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "sleep_interval": 1,
        "max_sleep_interval": 2,
        "retries": 1,
    }

    pending_futs: dict = {}

    def _drain_ready(block_all: bool = False):
        nonlocal ok_cnt, skip_cnt, done_cnt
        done_list = [f for f in list(pending_futs) if block_all or f.done()]
        for f in done_list:
            meta = pending_futs.pop(f)
            done_cnt += 1
            try:
                tw = f.result()
            except Exception:
                tw = None
            if tw and tw.get("file"):
                ok_cnt += 1
                existing_vids.add(str(tw.get("id", "")))
                downloaded.append(tw)
                print(f"[TikWM OK] {tw['file']} ({tw.get('duration')}s)", flush=True)
                print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] {tw['file']}", flush=True)
            else:
                skip_cnt += 1
                if meta.get("url"):
                    failed_urls.append(meta["url"])
                print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] CDN 拉流超时跳过 ({meta.get('id', '')})", flush=True)

    with ThreadPoolExecutor(max_workers=4) as cdn_pool, yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for u in urls:
            _drain_ready(block_all=False)
            if "tiktok.com" in u.lower():
                if "/photo/" in u.lower():
                    skip_cnt += 1
                    done_cnt += 1
                    print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] 跳过图文帖", flush=True)
                    continue
                m_vid = _re.search(r"/video/(\d+)", u)
                if m_vid and m_vid.group(1) in existing_vids:
                    cached_cnt += 1
                    done_cnt += 1
                    print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] 已存在秒跳过 ({m_vid.group(1)})", flush=True)
                    continue

                meta = None
                last_err = ""
                for attempt in range(2):
                    try:
                        meta = resolve_tikwm_meta(u)
                        if meta:
                            break
                        last_err = "接口限流或视频已失效"
                    except Exception as exc:
                        last_err = str(exc)[:60]
                    time.sleep(1.5 + attempt)

                if meta and meta.get("skipped_photo"):
                    skip_cnt += 1
                    done_cnt += 1
                    print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] 跳过图文轮播帖", flush=True)
                elif meta and meta.get("play_url"):
                    existing_vids.add(str(meta["id"]))
                    # Submit CDN MP4 stream download in parallel while next URL resolves!
                    pending_futs[cdn_pool.submit(download_cdn_mp4, meta, raw_dir)] = meta
                    while len(pending_futs) >= 8:
                        time.sleep(0.2)
                        _drain_ready(block_all=False)
                else:
                    skip_cnt += 1
                    done_cnt += 1
                    failed_urls.append(u)
                    print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] 跳过不可用链接 ({last_err})", flush=True)
                time.sleep(1.1)
                continue

            # Non-TikTok platforms (YouTube Shorts / Douyin / Bilibili / Reels)
            done_cnt += 1
            try:
                info = ydl.extract_info(u, download=True)
                if info:
                    fname = Path(ydl.prepare_filename(info)).with_suffix(".mp4").name
                    ok_cnt += 1
                    downloaded.append({"region": "URL_LIST", "id": info.get("id"), "title": info.get("title", ""), "duration": info.get("duration"), "file": fname, "url": u})
                    print(f"[URL OK] {fname}", flush=True)
                    print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] {fname}", flush=True)
                else:
                    skip_cnt += 1
                    failed_urls.append(u)
                    print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] 跳过外链", flush=True)
            except Exception as exc:
                skip_cnt += 1
                failed_urls.append(u)
                print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] 跳过 ({str(exc)[:50]})", flush=True)

        # Wait for all remaining parallel CDN MP4 streams to finish cleanly
        for f in as_completed(list(pending_futs)):
            meta = pending_futs.pop(f)
            done_cnt += 1
            try:
                tw = f.result()
            except Exception:
                tw = None
            if tw and tw.get("file"):
                ok_cnt += 1
                downloaded.append(tw)
                print(f"[TikWM OK] {tw['file']} ({tw.get('duration')}s)", flush=True)
                print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] {tw['file']}", flush=True)
            else:
                skip_cnt += 1
                if meta.get("url"):
                    failed_urls.append(meta["url"])
                print(f"[PROGRESS {done_cnt}/{total} | 新增={ok_cnt} | 已缓存={cached_cnt} | 跳过={skip_cnt}] CDN 拉流超时跳过 ({meta.get('id', '')})", flush=True)

    if failed_out is not None:
        uniq_failed = list(dict.fromkeys(failed_urls))
        failed_out.write_text("\n".join(uniq_failed) + ("\n" if uniq_failed else ""), encoding="utf-8")
        if uniq_failed:
            print(f"[失败清单] 已记录 {len(uniq_failed)} 条限流/超时链接到 {failed_out.name}，可随时点【重试失败链接】补拉。", flush=True)
        else:
            print("[失败清单] 本轮 0 条失败，失败清单已清空。", flush=True)
    return downloaded


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--per-query", type=int, default=12)
    ap.add_argument("--max-total", type=int, default=50)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-per-creator", type=int, default=0, help="Cap videos per TikTok @creator in urls.txt (0=unlimited)")
    ap.add_argument("--retry-failed", action="store_true", help="Retry only raw_videos/_failed_urls.txt")
    ap.add_argument("--query-mode", default="all", choices=["all", "core", "pain"], help="Harvest core queries, pain_point_queries, or both (default: all)")
    ap.add_argument("--auto-ingest", action="store_true")
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    raw_dir = sku_dir / "raw_videos"
    raw_dir.mkdir(parents=True, exist_ok=True)
    profile = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    ff_exe = get_ffmpeg_exe()

    already_ids = {p.stem.split("_")[-1] for p in raw_dir.glob("net_*.mp4")}
    failed_path = raw_dir / "_failed_urls.txt"
    src_list = failed_path if args.retry_failed else (raw_dir / "urls.txt")
    results = download_from_urls_file(
        src_list,
        raw_dir,
        ff_exe,
        max_per_creator=0 if args.retry_failed else args.max_per_creator,
        failed_out=failed_path,
    )

    queries_merged: dict[str, list[str]] = {}
    if args.query_mode in ("all", "core"):
        for reg, ql in (profile.get("search_queries") or {}).items():
            if isinstance(ql, list) and ql:
                queries_merged.setdefault(reg, []).extend(ql)
    if args.query_mode in ("all", "pain"):
        for reg, ql in (profile.get("pain_point_queries") or {}).items():
            if isinstance(ql, list) and ql:
                queries_merged.setdefault(f"PAIN_{reg}", []).extend(ql)
    if queries_merged and args.max_total > 0:
        cands = collect_candidates(queries_merged, args.per_query, already_ids)
        # Round-robin interleave core product queries & PAIN_* long-tail scene queries so both tiers get equal share
        core_cands = [c for c in cands if not str(c.get("region", "")).startswith("PAIN_")]
        pain_cands = [c for c in cands if str(c.get("region", "")).startswith("PAIN_")]
        if core_cands and pain_cands:
            interleaved: list[dict] = []
            max_len = max(len(core_cands), len(pain_cands))
            for idx in range(max_len):
                if idx < len(core_cands):
                    interleaved.append(core_cands[idx])
                if idx < len(pain_cands):
                    interleaved.append(pain_cands[idx])
            cands = interleaved
            print(
                f"[Layered Sourcing] Core={len(core_cands)} + PainPoint={len(pain_cands)} -> interleaved pool={len(cands)}",
                flush=True,
            )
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
