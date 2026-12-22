#!/usr/bin/env python3
"""
WF24C: Zero-Paywall Global Exact-Product Video Discovery Engine
(Stage 1: Bing -> Exact 9:16 TikTok Video URLs + Stage 2: Meta Ad Library Exact-Phrase HD MP4s).

Feeds `config/wf24b_fastmoss_video_seeds.json` and `config/wf24b_meta_adlib_seeds.json`
directly into `workflows/wf24b_multiregion_shot_harvester.py` for RTX 4080 VLM screening
and 5-slot silent slicing onto E-drive.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TIKTOK_SEEDS_PATH = ROOT / "config" / "wf24b_fastmoss_video_seeds.json"
META_SEEDS_PATH = ROOT / "config" / "wf24b_meta_adlib_seeds.json"

DEFAULT_BING_QUERIES: dict[str, list[str]] = {
    "volume_magic_comb_vn": [
        "site:tiktok.com lược tạo phồng chân tóc",
        "site:tiktok.com lược làm phồng tóc",
        "site:tiktok.com lược bán nguyệt tạo phồng",
        "site:tiktok.com hair volume comb root lift",
    ],
    "nano_hair_remover_vn": [
        "site:tiktok.com tẩy lông thủy tinh nano",
        "site:tiktok.com cục tẩy lông nano",
        "site:tiktok.com crystal hair eraser legs",
        "site:tiktok.com nano glass hair remover painless",
        "site:tiktok.com penghilang bulu kristal nano",
    ],
    "pu_lotion_applicator_vn": [
        "site:tiktok.com mút thoa kem body",
        "site:tiktok.com bông thoa kem body",
        "site:tiktok.com mút bôi kem dưỡng thể",
        "site:tiktok.com body lotion applicator puff",
    ],
    "bathroom_magic_eraser_vn": [
        "site:tiktok.com mút tẩy cặn canxi kính nhà tắm",
        "site:tiktok.com tẩy cặn canxi vách kính",
        "site:tiktok.com shower glass hard water sponge eraser",
    ],
}

DEFAULT_META_EXACT_QUERIES: dict[str, list[tuple[str, str]]] = {
    "volume_magic_comb_vn": [
        ("ALL", "volume comb"),
        ("VN", "lược chải tóc làm phồng"),
    ],
    "nano_hair_remover_vn": [
        ("VN", "tẩy lông nano"),
        ("US", "crystal hair eraser"),
        ("ALL", "crystal hair eraser"),
    ],
    "pu_lotion_applicator_vn": [
        ("VN", "thoa kem body"),
        ("US", "lotion applicator"),
        ("ALL", "body lotion applicator"),
    ],
    "bathroom_magic_eraser_vn": [
        ("VN", "tẩy cặn canxi"),
    ],
}


def discover_exact_videos(skus: list[str], scrolls: int = 2) -> dict[str, dict[str, int]]:
    existing_tt = json.loads(TIKTOK_SEEDS_PATH.read_text(encoding="utf-8")) if TIKTOK_SEEDS_PATH.exists() else {}
    existing_meta = json.loads(META_SEEDS_PATH.read_text(encoding="utf-8")) if META_SEEDS_PATH.exists() else {}

    tt_by_sku = {s: {str(x.get("video_id") or ""): x for x in (existing_tt.get(s) or []) if x.get("video_id")} for s in skus}
    meta_by_sku = {s: {str(x.get("video_id") or ""): x for x in (existing_meta.get(s) or []) if x.get("video_id")} for s in skus}

    with sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", headless=True)
        ctx = br.new_context(
            viewport={"width": 1440, "height": 900},
            locale="en-US",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        page = ctx.new_page()

        # Stage 1: Bing -> exact tiktok.com/@user/video/<18-20 digit> URLs
        for sku in skus:
            for q in DEFAULT_BING_QUERIES.get(sku, []):
                for ep in (
                    f"https://www.bing.com/search?q={urllib.parse.quote(q)}&count=30",
                    f"https://www.bing.com/videos/search?q={urllib.parse.quote(q)}",
                ):
                    try:
                        page.goto(ep, wait_until="domcontentloaded", timeout=20000)
                        page.wait_for_timeout(1600)
                        html = page.content()
                        hits = 0
                        for blob in (html, urllib.parse.unquote(html)):
                            for m in re.finditer(r"https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9._-]+)/video/(\d{18,20})", blob):
                                handle, vid = m.group(1), m.group(2)
                                if vid not in tt_by_sku[sku]:
                                    tt_by_sku[sku][vid] = {
                                        "video_id": vid,
                                        "url": f"https://www.tiktok.com/@{handle}/video/{vid}",
                                        "author": handle,
                                        "keyword": q,
                                        "source": "bing_tiktok_exact",
                                    }
                                    hits += 1
                        if hits:
                            print(f"  [BING-TT] {sku:24s} | {q[:36]:36s} -> +{hits} TikTok URLs", flush=True)
                    except Exception:
                        pass

        # Stage 2: Meta Ad Library strict exact phrase (`keyword_exact_phrase`)
        for sku in skus:
            for country, kw in DEFAULT_META_EXACT_QUERIES.get(sku, []):
                url = (
                    "https://www.facebook.com/ads/library/"
                    f"?active_status=all&ad_type=all&country={country}"
                    f"&q={urllib.parse.quote(kw)}&media_type=video&search_type=keyword_exact_phrase"
                )
                try:
                    page.goto(url, wait_until="load", timeout=30000)
                    page.wait_for_timeout(3500)
                    for _ in range(scrolls):
                        page.evaluate("window.scrollTo(0, (document.body || document.documentElement).scrollHeight || 4000)")
                        page.wait_for_timeout(1400)
                    vids = page.evaluate(
                        """() => {
                            const out = [];
                            const seen = new Set();
                            for (const v of document.querySelectorAll('video')) {
                                const s = v.currentSrc || v.src || (v.querySelector('source') ? v.querySelector('source').src : '');
                                if (s && s.startsWith('http') && !seen.has(s)) {
                                    seen.add(s);
                                    const card = v.closest('[role="article"]') || v.parentElement?.parentElement?.parentElement;
                                    const txt = card ? (card.innerText || '').replace(/\\s+/g, ' ').slice(0, 140) : '';
                                    out.push({url: s, title: txt});
                                }
                            }
                            return out;
                        }"""
                    )
                    added = 0
                    for v in vids:
                        vid = "fbx_" + hashlib.md5(v["url"].split("?")[0].encode("utf-8")).hexdigest()[:14]
                        if vid not in meta_by_sku[sku]:
                            meta_by_sku[sku][vid] = {
                                "video_id": vid,
                                "video_stream_url": v["url"],
                                "url": v["url"],
                                "title": v["title"][:90],
                                "region": country,
                                "keyword": kw,
                                "source": f"meta_exact_{country}",
                            }
                            added += 1
                    print(f"  [META-EXACT] {sku:24s} | {country:3s} | \"{kw}\" -> +{added} new", flush=True)
                except Exception:
                    pass
        br.close()

    merged_tt = dict(existing_tt)
    merged_meta = dict(existing_meta)
    summary: dict[str, dict[str, int]] = {}
    for sku in skus:
        merged_tt[sku] = list(tt_by_sku[sku].values())
        merged_meta[sku] = list(meta_by_sku[sku].values())
        summary[sku] = {"tiktok_exact": len(merged_tt[sku]), "meta_exact": len(merged_meta[sku])}

    TIKTOK_SEEDS_PATH.write_text(json.dumps(merged_tt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    META_SEEDS_PATH.write_text(json.dumps(merged_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24C Zero-Paywall Exact TikTok + Meta Ad Library Video Discovery")
    ap.add_argument("--skus", default=",".join(DEFAULT_BING_QUERIES.keys()))
    ap.add_argument("--scrolls", type=int, default=2)
    args = ap.parse_args()
    skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    res = discover_exact_videos(skus, scrolls=args.scrolls)
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
