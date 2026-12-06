#!/usr/bin/env python3
"""Step 1F: High-Volume Vietnamese Script Bank Expander (35-50 compliant lines per action subtag).

Generates 350-450 strictly audio-visual-synced Vietnamese lines across 10 fine action buckets
(oldpain, brow, fuzz, stubble, safetest, hairproof, smoothskin, dualhead, twopack, ending_cta)
spanning 6 distinct creator personas so 500+ ads/day NEVER collide on TikTok ASR text deduplication!
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib.util
import json
from pathlib import Path
import re
import time

ROOT = Path(__file__).resolve().parent.parent

SUBTAG_SPECS: dict[str, str] = {
    "oldpain": "Comparing an OLD bare-metal razor that nicks/scratches skin or leaves red irritation vs switching to a safer blade (pain hook).",
    "brow": "Female creator actively shaping/trimming her eyebrows neatly at home with the slim matte-lavender dual-ended safety razor.",
    "fuzz": "Shaving fine facial peach fuzz / cheek / forehead / arm hair smoothly so makeup applies evenly without caking.",
    "stubble": "Male creator (or partner) neatly trimming mustache, stubble, jawline, sideburns, or thick eyebrows with the compact dual-ended razor.",
    "safetest": "Rubbing the micro-guard safety-mesh blade directly against palm or back of hand to prove it does NOT cut or scratch skin.",
    "hairproof": "Showing the visible pile of freshly shaved hair/stubble/fuzz on palm, fingers, tissue, or blade tip as undeniable proof.",
    "smoothskin": "Close-up of clean, smooth, bright skin or sharp eyebrow outline right after shaving, zero redness.",
    "dualhead": "Macro close-up of the matte-lavender dual-ended razor: large head for wide areas + mini precision head + micro safety guard + frosted caps.",
    "twopack": "Holding 2 matte-lavender dual-ended razors with translucent caps — great value for keeping one at home & one in bag, or sharing with partner.",
    "ending_cta": "Final call-to-action announcing exact price (1 piece = {p1}, combo 2 pieces = {p2}) and pointing to the orange shopping cart below (NO 'TikTok' word!).",
}


def _load_slicer():
    spec = importlib.util.spec_from_file_location("ai_s", str(ROOT / "engine/01d_ai_smart_slicer.py"))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _generate_bucket(subtag: str, desc: str, prof: dict, cfg: dict, target_n: int, slicer_mod) -> tuple[str, list[str], dict]:
    p1 = (prof.get("prices_vnd") or {}).get("1", "17.000₫")
    p2 = (prof.get("prices_vnd") or {}).get("2", "32.000₫")
    name_vi = prof.get("product_name_vi", "Dao cạo chân mày hai đầu màu tím nhám")
    forbidden = prof.get("forbidden_words") or ["tiktok", "100%", "vĩnh viễn", "tuyệt đối", "cam kết"]
    desc_f = desc.format(p1=p1, p2=p2)

    prompt = (
        f"You are a senior Vietnamese short-video e-commerce copywriter for {name_vi} (prices: 1 piece={p1}, combo 2 pieces={p2}).\n"
        f"Generate EXACTLY {target_n} COMPLETELY DIFFERENT, natural, spoken Vietnamese voiceover sentences (12-26 words each) for ONE visual beat:\n"
        f"VISUAL BEAT [{subtag}]: {desc_f}\n\n"
        f"STRICT ANTI-DUPLICATION & COMPLIANCE RULES:\n"
        f"1. Every sentence MUST sound like a DIFFERENT Vietnamese creator speaking naturally (mix 6 styles: bestie recommendation, skeptical tester, bargain shock, beginner tip, male practical voice, fast punchy hook).\n"
        f"2. NEVER repeat the same opening 4 words across sentences! Vary sentence structure, vocabulary, and angle widely so ASR transcripts never overlap.\n"
        f"3. Every sentence MUST accurately match the visual beat [{subtag}] — do NOT talk about unrelated actions.\n"
        f"4. FORBIDDEN WORDS (ZERO TOLERANCE): {', '.join(forbidden)}, trị dứt điểm, đảm bảo 100%, tốt nhất thế giới.\n"
        f"5. Write numbers naturally as spoken Vietnamese when mentioning price (e.g., 'mười bảy nghìn', 'ba mươi hai nghìn' or '17k', '32k').\n\n"
        f'Reply ONLY with strict JSON: {{"lines": ["sentence 1", "sentence 2", ...]}}'
    )
    parsed, usage = slicer_mod._call_vlm_json(prompt, [], cfg, timeout=60, retries=3)
    raw_lines = parsed.get("lines") or []
    bad_low = [w.lower() for w in forbidden] + ["tiktok", "100%", "vĩnh viễn"]
    clean: list[str] = []
    seen_norm: set[str] = set()
    for ln in raw_lines:
        s = re.sub(r"\s+", " ", str(ln or "").strip())
        if len(s) < 18 or len(s) > 220:
            continue
        low = s.lower()
        if any(b in low for b in bad_low):
            continue
        norm = re.sub(r"[^a-zà-ỹ0-9]", "", low)
        if norm in seen_norm:
            continue
        seen_norm.add(norm)
        clean.append(s)
    return subtag, clean, usage


def expand_sku_script_bank(sku_dir: Path, per_bucket: int = 40) -> dict:
    slicer = _load_slicer()
    cfg = slicer.load_vision_config()
    if cfg.get("provider") != "ollama" and not cfg.get("api_key"):
        raise RuntimeError("尚未配置 AI 视觉/语言模型 API Key，请先在控制台配置并保存。")

    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    bank_path = sku_dir / "script_bank_vi.json"
    existing: dict[str, list[str]] = {}
    if bank_path.exists():
        try:
            existing = json.loads(bank_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    t0 = time.time()
    buckets = list(SUBTAG_SPECS.items())
    total_b = len(buckets)
    done_b = 0
    in_tok = 0
    out_tok = 0
    workers = max(1, min(4, int(cfg.get("concurrency", 4) or 4)))
    print(f"=== 启动越南语台词库大扩容 | 模型={cfg['model']} | 目标={per_bucket}句/拍 × {total_b}类动作 ===", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_generate_bucket, k, v, prof, cfg, per_bucket, slicer): k for k, v in buckets}
        for fut in as_completed(futs):
            done_b += 1
            k = futs[fut]
            try:
                subtag, lines, usage = fut.result()
                in_tok += int(usage.get("prompt_tokens") or 0)
                out_tok += int(usage.get("completion_tokens") or 0)
                # Merge with existing deduplicated lines
                merged = list(existing.get(subtag) or [])
                seen = {re.sub(r"[^a-zà-ỹ0-9]", "", x.lower()) for x in merged}
                for ln in lines:
                    nrm = re.sub(r"[^a-zà-ỹ0-9]", "", ln.lower())
                    if nrm not in seen:
                        seen.add(nrm)
                        merged.append(ln)
                existing[subtag] = merged
                bank_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"[PROGRESS {done_b}/{total_b} | 累计={sum(len(v) for v in existing.values())}句] {subtag}: +{len(lines)} -> 共 {len(merged)} 句", flush=True)
            except Exception as exc:
                print(f"  [Warn] {k} 生成失败: {exc}", flush=True)

    tot_lines = sum(len(v) for v in existing.values())
    print(f"=== 越南语台词库扩容完成：共 {tot_lines} 句合规台词（耗时 {time.time() - t0:.1f}s | Token={in_tok + out_tok}）-> {bank_path.name} ===", flush=True)
    return {"ok": True, "total_lines": tot_lines, "buckets": {k: len(v) for k, v in existing.items()}, "tokens": in_tok + out_tok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--per-bucket", type=int, default=40)
    args = ap.parse_args()
    expand_sku_script_bank(Path(args.sku_dir), per_bucket=args.per_bucket)


if __name__ == "__main__":
    main()
