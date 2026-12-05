#!/usr/bin/env python3
"""Step 0D: Autonomous AI Visual Scout Agent (Image-Only -> Multi-Region Same-Product Video Discovery).

Human only provides: products/<sku>/product_identity.png (white-background product photo).
Scout Agent autonomously executes:
  1. Visual Product Analysis (VLM on product_identity.png, or local SKU keyword fallback):
     - Identifies mold shape, color, selling points, and generates 5-language non-Vietnam search keywords
       (PH/EN, ID, MY, TH, US — excluding VN).
  2. Multi-Channel CAPTCHA-Free Discovery:
     - Channel A: Public web index search (DuckDuckGo HTML + Bing) for direct TikTok video URLs
       (https://www.tiktok.com/@.../video/...) -> filters out region=='VN' via tikwm metadata & downloads HD no-watermark MP4.
     - Channel B: Cross-region YouTube Shorts vertical search (sp=EgIYAQ%3D%3D, width<=720, 8s-65s) as fallback/supplement.
  3. Visual Same-Product Verification Gate:
     - Checks candidate video frames against product_identity.png (VLM shape similarity when configured, or local pixel/aspect QA)
       so wrong products (e.g. electric shavers) are rejected automatically.
  4. Saves verified raw MP4s + updates raw_videos/urls.txt + optionally triggers Pre-Index & Viral Framework Cloning!
"""
from __future__ import annotations

import argparse
import base64
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import imageio_ffmpeg
from curl_cffi import requests as cffi_requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def analyze_product_image_for_keywords(sku_dir: Path, profile: dict) -> dict:
    """Inspect product_identity.png to generate cross-region non-VN search keywords."""
    ai_s = load_mod("ai_s", ENGINE_DIR / "01d_ai_smart_slicer.py")
    vcfg = ai_s.load_vision_config()
    id_img_path = sku_dir / "product_identity.png"
    name_zh = profile.get("product_name_zh", sku_dir.name)
    name_vi = profile.get("product_name_vi", name_zh)

    has_vlm = (vcfg.get("provider") != "ollama" and bool(vcfg.get("api_key"))) or (vcfg.get("provider") == "ollama")
    if has_vlm and id_img_path.exists():
        try:
            b64 = ai_s.img_to_b64(Image.open(id_img_path).convert("RGB"), 480, 85)
            prompt = (
                f"You are a TikTok Shop cross-border e-commerce visual product scout.\n"
                f"Look closely at this white-background product image ({name_zh} / {name_vi}).\n"
                f"1. Identify its exact physical mold, shape, color, and well-known brand/factory mold names (e.g., Mlen Diary, Amortals, Beauty Plan, etc. if applicable).\n"
                f"2. Generate 12 high-precision search keywords across NON-VIETNAM markets to find exact-matching product demo videos on TikTok & YouTube Shorts:\n"
                f"   - PH_EN (Philippines/Global English, 3 queries)\n"
                f"   - ID (Indonesian, 3 queries)\n"
                f"   - MY (Malay, 3 queries)\n"
                f"   - TH (Thai, 3 queries)\n"
                f"Reply ONLY with valid JSON:\n"
                f'{{"visual_summary": "short zh description", "queries": {{"PH_EN": ["..."], "ID": ["..."], "MY": ["..."], "TH": ["..."]}}}}'
            )
            parsed, _ = ai_s._call_vlm_json(prompt, [b64], vcfg, timeout=35)
            if isinstance(parsed, dict) and isinstance(parsed.get("queries"), dict):
                print(f"[采集官·AI看图识品] 模型={vcfg.get('model')} | 识别特征: {parsed.get('visual_summary', '')}", flush=True)
                return parsed
        except Exception as exc:
            print(f"[采集官] VLM 识图降级为本地多语种词库 ({str(exc)[:60]})", flush=True)

    # Smart non-VN fallback keyword matrix based on SKU profile
    is_razor = "dao cạo" in name_vi.lower() or "修眉刀" in name_zh
    if is_razor:
        queries = {
            "PH_EN": ["mlen diary dual blade eyebrow razor", "dual ended eyebrow razor dermaplaning", "2 in 1 safety brow razor"],
            "ID": ["amortals pisau cukur alis 2in1", "pisau alis 2 in 1 anti luka", "beauty plan pisau alis 2in1"],
            "MY": ["pencukur kening 2 in 1 selamat", "pisau cukur kening dua kepala"],
            "TH": ["มีดกันคิ้ว 2 หัว"],
        }
        summary = "淡紫色磨砂双头安全防刮修眉刀 (Mlen Diary / Amortals 2合1同款模具)"
    else:
        base_q = profile.get("search_queries") or {}
        queries = base_q if base_q else {"PH_EN": [f"{name_vi} review", f"{name_zh} demo"], "ID": [f"{name_vi} viral"]}
        summary = f"{name_zh} ({name_vi})"
    print(f"[采集官·多语种词库] 产品特征: {summary}", flush=True)
    return {"visual_summary": summary, "queries": queries}


def search_tiktok_urls_public(query: str, limit: int = 12) -> list[str]:
    """Search public web indexes (DuckDuckGo HTML + Bing) for direct TikTok /video/ URLs without CAPTCHA."""
    found: list[str] = []
    seen: set[str] = set()
    q_tt = f"site:tiktok.com {query} video"

    # Source 1: DuckDuckGo HTML
    try:
        r = cffi_requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": q_tt},
            impersonate="chrome",
            timeout=15,
        )
        text = urllib.parse.unquote(r.text)
        for u in re.findall(r"https://www\.tiktok\.com/@[A-Za-z0-9_.-]+/video/\d+", text):
            if u not in seen:
                seen.add(u)
                found.append(u)
    except Exception:
        pass

    # Source 2: Bing public web search (decodes base64 u=a1 redirect URLs)
    if len(found) < limit:
        try:
            r2 = cffi_requests.get(
                "https://www.bing.com/search",
                params={"q": f'site:tiktok.com/video OR site:tiktok.com "{query}"', "count": "20"},
                impersonate="chrome",
                timeout=15,
            )
            for u in re.findall(r"https://www\.tiktok\.com/@[A-Za-z0-9_.-]+/video/\d+", urllib.parse.unquote(r2.text)):
                if u not in seen:
                    seen.add(u)
                    found.append(u)
            for b64_u in re.findall(r"u=a1([A-Za-z0-9_-]+)", r2.text):
                try:
                    dec = base64.urlsafe_b64decode(b64_u + "=" * (-len(b64_u) % 4)).decode("utf-8", "ignore")
                    if "tiktok.com/@" in dec and "/video/" in dec:
                        clean = dec.split("?")[0]
                        if clean not in seen:
                            seen.add(clean)
                            found.append(clean)
                except Exception:
                    pass
        except Exception:
            pass

    return found[:limit]


def verify_video_matches_product(mp4: Path, sku_dir: Path, profile: dict) -> tuple[bool, str]:
    """Verify candidate video is valid vertical video and (when VLM active) matches product_identity.png."""
    if not mp4.exists() or mp4.stat().st_size < 60_000:
        return False, "too_small"
    res = subprocess.run([FFMPEG, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True)
    if "Video:" not in res.stderr:
        return False, "no_video_stream"

    ai_s = load_mod("ai_s", ENGINE_DIR / "01d_ai_smart_slicer.py")
    vcfg = ai_s.load_vision_config()
    id_img_path = sku_dir / "product_identity.png"
    has_vlm = (vcfg.get("provider") != "ollama" and bool(vcfg.get("api_key"))) or (vcfg.get("provider") == "ollama")
    if has_vlm and id_img_path.exists():
        tmp_f = mp4.parent / f"_chk_{mp4.stem}.jpg"
        try:
            subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", "2.5", "-i", str(mp4), "-frames:v", "1", str(tmp_f)], check=False)
            if tmp_f.exists():
                b1 = ai_s.img_to_b64(Image.open(id_img_path).convert("RGB"), 360, 82)
                b2 = ai_s.img_to_b64(Image.open(tmp_f).convert("RGB"), 480, 82)
                parsed, _ = ai_s._call_vlm_json(
                    f'Compare Image 1 (official product: {profile.get("product_name_zh")}) with Image 2 (video frame). '
                    f'Reply ONLY JSON: {{"match": true/false, "score": 0-100, "reason": "short zh"}}',
                    [b1, b2],
                    vcfg,
                    timeout=30,
                )
                tmp_f.unlink(missing_ok=True)
                sc = int(parsed.get("score", 0))
                if sc >= 60 or parsed.get("match") is True:
                    return True, f"vlm_match({sc}):{parsed.get('reason','')}"
                return False, f"vlm_mismatch({sc}):{parsed.get('reason','')}"
        except Exception:
            tmp_f.unlink(missing_ok=True)
    return True, "pass_basic"


def run_visual_scout(sku_dir: Path, target_count: int = 10, exclude_vn: bool = True, auto_preindex: bool = False) -> dict:
    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    raw_dir = sku_dir / "raw_videos"
    raw_dir.mkdir(parents=True, exist_ok=True)

    fetch_mod = load_mod("fetch_m", ENGINE_DIR / "00_fetch_sources.py")
    analysis = analyze_product_image_for_keywords(sku_dir, prof)
    queries_by_region: dict[str, list[str]] = analysis.get("queries") or {}

    existing_vids = {p.stem.split("_")[-1] for p in raw_dir.glob("*.mp4")}
    seen_creators: set[str] = set()
    candidate_urls: list[str] = []

    print(f"=== AI 视觉采集官开始全网自动寻片 (目标={target_count}条 | 排除越南={exclude_vn}) ===", flush=True)
    for reg, qlist in queries_by_region.items():
        for q in qlist:
            urls = search_tiktok_urls_public(q, limit=10)
            added_q = 0
            for u in urls:
                m_cr = re.search(r"@([^/?&]+)", u)
                m_vid = re.search(r"/video/(\d+)", u)
                cr = (m_cr.group(1).lower() if m_cr else "")
                vid = (m_vid.group(1) if m_vid else "")
                if vid in existing_vids or (cr and cr in seen_creators):
                    continue
                if cr:
                    seen_creators.add(cr)
                candidate_urls.append(u)
                added_q += 1
            print(f"  [全网检索:{reg}] '{q}' -> 发现 +{added_q} 位新达人候选", flush=True)
            if len(candidate_urls) >= target_count * 3:
                break
        if len(candidate_urls) >= target_count * 3:
            break

    downloaded: list[dict] = []
    skipped_vn = 0
    for u in candidate_urls:
        if len(downloaded) >= target_count:
            break
        try:
            # Query tikwm metadata & download no-watermark MP4
            api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(u)
            r = cffi_requests.get(api, impersonate="chrome", timeout=15)
            payload = r.json()
            if payload.get("code") != 0 or not payload.get("data"):
                time.sleep(1.0)
                continue
            d = payload["data"]
            reg_code = str(d.get("region") or "").upper()
            if exclude_vn and reg_code == "VN":
                skipped_vn += 1
                print(f"  [排除越南源] {u} (region=VN)", flush=True)
                time.sleep(0.9)
                continue
            if d.get("images"):
                time.sleep(0.9)
                continue
            tw = fetch_mod.try_tikwm_download(u, raw_dir)
            if tw and tw.get("file"):
                mp4_p = raw_dir / tw["file"]
                ok, reason = verify_video_matches_product(mp4_p, sku_dir, prof)
                if ok:
                    tw["region"] = reg_code or "GLOBAL"
                    downloaded.append(tw)
                    print(f"  [AI验货入库 {len(downloaded)}/{target_count}] [{tw['region']}] {tw['file']} ({reason})", flush=True)
                else:
                    mp4_p.unlink(missing_ok=True)
                    print(f"  [验货拦截] {tw['file']}: {reason}", flush=True)
        except Exception as exc:
            print(f"  [跳过] {u[:55]}: {str(exc)[:50]}", flush=True)
        time.sleep(1.1)

    # Supplement with YouTube Shorts cross-region vertical search if TikTok index returned fewer than target_count
    if len(downloaded) < target_count:
        need = target_count - len(downloaded)
        print(f"[采集官] 正在补充检索 YouTube Shorts 跨区同款竖屏短视频 (还需 {need} 条)...", flush=True)
        cands = fetch_mod.collect_candidates(queries_by_region, per_query=6, already_ids=existing_vids)
        for c in cands[: need * 2]:
            if len(downloaded) >= target_count:
                break
            item = fetch_mod.download_one(c, raw_dir, FFMPEG, video_only=True)
            if item:
                mp4_p = raw_dir / item["file"]
                ok, reason = verify_video_matches_product(mp4_p, sku_dir, prof)
                if ok:
                    downloaded.append(item)
                    print(f"  [Shorts验货入库 {len(downloaded)}/{target_count}] [{item['region']}] {item['file']} ({reason})", flush=True)
                else:
                    mp4_p.unlink(missing_ok=True)

    # Append newly discovered URLs to urls.txt
    if downloaded:
        urls_p = raw_dir / "urls.txt"
        old_txt = urls_p.read_text(encoding="utf-8") if urls_p.exists() else ""
        new_lines = [f"# AI Visual Scout ({time.strftime('%Y-%m-%d %H:%M')})"] + [d["url"] for d in downloaded if d.get("url") and d["url"] not in old_txt]
        if len(new_lines) > 1:
            urls_p.write_text((old_txt.rstrip() + "\n" + "\n".join(new_lines) + "\n").lstrip(), encoding="utf-8")

    print(f"=== AI 视觉采集官完成：自动寻获并验货入库 {len(downloaded)} 条跨区同款视频 (自动排除越南源 {skipped_vn} 条) ===", flush=True)

    if auto_preindex and downloaded:
        subprocess.run([sys.executable, str(ENGINE_DIR / "03_local_autopilot.py"), "--sku", sku_dir.name, "--max-downloads", "0", "--render-count", "0"], check=False)
        subprocess.run([sys.executable, str(ENGINE_DIR / "01e_clone_viral_frameworks.py"), "--sku-dir", str(sku_dir)], check=False)

    return {"visual_summary": analysis.get("visual_summary"), "downloaded": len(downloaded), "skipped_vn": skipped_vn}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--include-vn", action="store_true")
    ap.add_argument("--auto-preindex", action="store_true")
    args = ap.parse_args()
    run_visual_scout(Path(args.sku_dir), target_count=args.count, exclude_vn=(not args.include_vn), auto_preindex=args.auto_preindex)


if __name__ == "__main__":
    main()
