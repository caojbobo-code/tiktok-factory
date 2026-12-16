#!/usr/bin/env python3
"""
AI Output Auditor Agent (成片审计官):
Inspects rendered MP4 ads against the SKU's real hero product (`product_identity.png`)
using Cloud VLM to separate:
  - APPROVE (`approved`): clean product match, zero foreign baked-in subtitles, crisp visuals -> ready for GMV Max!
  - REJECT_REEDIT (`rejected`): wrong tool/product mismatch (e.g. makeup brushes, electric LED pens),
    foreign baked-in captions (top/mid/bottom), PiP/black bars -> automatically quarantines offending
    source clips into `shot_bank/_rejected/` and optionally auto re-renders clean replacements!
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
sys.path.insert(0, str(ENGINE_DIR))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401 - prevent flashing black CMD windows during ffmpeg subprocesses
except Exception:
    pass

import importlib.util


def _load_slicer():
    spec = importlib.util.spec_from_file_location("ai_slicer", ENGINE_DIR / "01d_ai_smart_slicer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _probe_duration(ffmpeg: str, mp4: Path) -> float:
    res = subprocess.run([ffmpeg, "-i", str(mp4)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
    if not m:
        return 15.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _build_audit_contact_sheet(ffmpeg: str, mp4: Path, n_frames: int = 6) -> Image.Image:
    """Build a crisp 3x2 labeled contact sheet (1080x1020) in ONE fast single-pass FFmpeg decode."""
    dur = max(2.0, _probe_duration(ffmpeg, mp4))
    cell_w, cell_h = 360, 510
    cols, rows = 3, 2
    grid = Image.new("RGB", (cell_w * cols, cell_h * rows), (15, 20, 30))
    draw = ImageDraw.Draw(grid)

    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 22)
    except Exception:
        font = ImageFont.load_default()

    fracs = [0.06, 0.22, 0.38, 0.54, 0.70, 0.86][:n_frames]
    eff_fps = 2.0 if dur <= 45.0 else max(0.5, 90.0 / max(1.0, dur))
    try:
        import numpy as np
        p = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-t", f"{min(dur + 0.5, 65.0):.2f}",
             "-i", str(mp4), "-vf", f"fps={eff_fps:.3f},scale={cell_w}:{cell_h}",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
            capture_output=True, timeout=30,
        )
        fb = cell_w * cell_h * 3
        n_dec = len(p.stdout) // fb if p.stdout else 0
    except Exception:
        n_dec = 0

    if n_dec >= 3:
        arr = np.frombuffer(p.stdout[: n_dec * fb], dtype=np.uint8).reshape(n_dec, cell_h, cell_w, 3)
        for idx, frac in enumerate(fracs):
            ts = max(0.2, min(dur - 0.3, dur * frac))
            fidx = min(n_dec - 1, max(0, int(round(ts * eff_fps))))
            r, c = divmod(idx, cols)
            x0, y0 = c * cell_w, r * cell_h
            grid.paste(Image.fromarray(arr[fidx]), (x0, y0))
            draw.rectangle([x0 + 6, y0 + 6, x0 + 138, y0 + 38], fill=(15, 23, 42))
            draw.text((x0 + 14, y0 + 10), f"#{idx+1} ({ts:.1f}s)", font=font, fill=(250, 204, 21))
        return grid

    tmp_dir = mp4.parent / f"_audit_tmp_{uuid.uuid4().hex[:10]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        for idx, frac in enumerate(fracs):
            ts = max(0.2, min(dur - 0.3, dur * frac))
            out_jpg = tmp_dir / f"f_{idx+1}.jpg"
            subprocess.run(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(out_jpg)],
                check=False,
            )
            r, c = divmod(idx, cols)
            x0, y0 = c * cell_w, r * cell_h
            if out_jpg.exists() and out_jpg.stat().st_size > 1000:
                im = Image.open(out_jpg).convert("RGB")
                im = im.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
                grid.paste(im, (x0, y0))
            draw.rectangle([x0 + 6, y0 + 6, x0 + 138, y0 + 38], fill=(15, 23, 42))
            draw.text((x0 + 14, y0 + 10), f"#{idx+1} ({ts:.1f}s)", font=font, fill=(250, 204, 21))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return grid


def _audit_one_video(
    mp4: Path,
    meta_rec: dict,
    identity_img: Image.Image,
    profile: dict,
    slicer,
    cfg: dict,
) -> dict:
    sheet = _build_audit_contact_sheet(slicer.FFMPEG, mp4, n_frames=6)
    is_razor = "dao cạo" in (profile.get("product_name_vi") or "").lower() or "修眉刀" in (profile.get("product_name_zh") or "")
    extra_ban = (
        "- CRITICAL FOR EYEBROW RAZOR: IMMEDIATELY REJECT if ANY frame shows eyebrow makeup brushes / spoolies, tweezers, scissors, OR cylindrical rose-gold/electric LED eyebrow trimmers/pens instead of our slim manual dual-ended razor!\n"
        if is_razor
        else f"- CRITICAL PRODUCT MATCH: IMMEDIATELY REJECT if ANY demo/closeup frame shows a completely unrelated product instead of {profile.get('product_name_zh')} ({profile.get('product_name_vi')})!\n"
    )
    prompt = (
        f"You are a STRICT TikTok Paid-Ad QA Auditor (成片审计官).\n"
        f"Image 1 is our OFFICIAL HERO PRODUCT: {profile.get('product_name_zh')} ({profile.get('product_name_vi')}).\n"
        f"Image 2 is a 6-frame storyboard (#1 to #6) extracted from a finished Vietnamese TikTok ad video (Vietnamese karaoke captions at the lower third are OUR OWN legitimate captions and should NOT be flagged!).\n\n"
        f"AUDIT EVERY FRAME (#1–#6) AGAINST THESE 4 HARD GATES:\n"
        f"1. PRODUCT MATCH (40 pts):\n{extra_ban}"
        f"   Note: Frame #6 may be our Vietnamese price packshot card — that is valid.\n"
        f"2. ZERO FOREIGN BAKED-IN CAPTIONS (30 pts): IMMEDIATELY REJECT if ANY English, Chinese, Thai, Indonesian, or Tagalog baked-in text/subtitles appear ANYWHERE on screen (especially TOP or MIDDLE of the frame! Ignore our own lower-third Vietnamese karaoke captions and final Vietnamese price card).\n"
        f"3. CLEAN VISUALS (20 pts): REJECT if heavy black letterbox bars, split-screen reaction PiP faces, watermarks, or severely blurry frames appear.\n"
        f"4. CONVERSION APPEAL (10 pts): Clear product demo & visual proof.\n\n"
        f"VERDICT RULE:\n"
        f"- Set verdict=\"APPROVE\" ONLY if product_match=true AND has_foreign_text=false AND score>=78.\n"
        f"- Otherwise set verdict=\"REJECT_REEDIT\" and list the exact offending frame numbers (1-6) in bad_frames.\n\n"
        f"Reply ONLY with valid JSON:\n"
        f'{{"verdict": "APPROVE", "score": 92, "product_match": true, "has_foreign_text": false, "bad_frames": [], "reason_zh": "一句中文简明审计结论（合格亮点或打回具体原因）"}}'
    )
    imgs_b64 = [slicer.img_to_b64(identity_img, 420, 85), slicer.img_to_b64(sheet, 1080, 82)]
    force_cloud = os.environ.get("AUDIT_FORCE_CLOUD", "0") == "1"
    local_only = os.environ.get("AUDIT_LOCAL_ONLY", "0") == "1"
    parsed = None
    usage = {}
    if not force_cloud and hasattr(slicer, "is_local_4080_vlm_up") and slicer.is_local_4080_vlm_up():
        try:
            loc_p, loc_u = slicer.call_local_4080_vlm_json(prompt, imgs_b64, timeout=75)
            loc_sc = int(loc_p.get("score") or 0)
            loc_ok = bool(loc_p.get("product_match", False)) and (not bool(loc_p.get("has_foreign_text", False))) and loc_sc >= 78
            if local_only or (not loc_ok):
                loc_u["audit_tier"] = "local_4080_only" if local_only else "local_4080_screen_reject"
                parsed, usage = loc_p, loc_u
            else:
                try:
                    c_p, c_u = slicer._call_vlm_json(prompt, imgs_b64, cfg, timeout=75)
                    c_u["audit_tier"] = "dual_4080_screen_to_cloud_final"
                    parsed, usage = c_p, c_u
                except Exception:
                    loc_u["audit_tier"] = "local_4080_cloud_fallback"
                    parsed, usage = loc_p, loc_u
        except Exception:
            pass
    if parsed is None:
        parsed, usage = slicer._call_vlm_json(prompt, imgs_b64, cfg, timeout=75)
        usage["audit_tier"] = "cloud_direct"
    score = int(parsed.get("score") or 0)
    pm = bool(parsed.get("product_match", False))
    ft = bool(parsed.get("has_foreign_text", False))
    verdict = str(parsed.get("verdict") or "REJECT_REEDIT").upper()
    if (not pm) or ft or score < 78:
        verdict = "REJECT_REEDIT"
    bad_frames = [int(x) for x in (parsed.get("bad_frames") or []) if isinstance(x, (int, float, str)) and str(x).isdigit()]
    reason_zh = str(parsed.get("reason_zh") or "").strip() or ("画面与本品一致，无脏字幕" if verdict == "APPROVE" else "检测到串品或外文硬字幕，打回重剪")
    return {
        "name": mp4.name,
        "verdict": verdict,
        "status": "approved" if verdict == "APPROVE" else "rejected",
        "score": score,
        "product_match": pm,
        "has_foreign_text": ft,
        "bad_frames": bad_frames,
        "reason_zh": reason_zh,
        "clips": meta_rec.get("clips") or [],
        "usage": usage,
    }


def _quarantine_clips_for_bad_frames(sku_dir: Path, clips: list[str], bad_frames: list[int]) -> list[str]:
    """Move offending source clips into shot_bank/_rejected/ so future renders never reuse them."""
    if not clips or not bad_frames:
        return []
    sb = sku_dir / "shot_bank"
    rej_dir = sb / "_rejected"
    rej_dir.mkdir(parents=True, exist_ok=True)
    # Exclude packshot_vn.mp4 from quarantine
    real_clips = [c for c in clips if c and "packshot" not in c.lower()]
    if not real_clips:
        return []
    quarantined = []
    target_names = set()
    for bf in bad_frames:
        if 1 <= bf <= 6:
            # Map frame #1..#6 proportionally onto real_clips indices
            idx = min(len(real_clips) - 1, int(round((bf - 1) * (len(real_clips) - 1) / 5.0)))
            target_names.add(real_clips[idx])
    for cname in sorted(target_names):
        for slot in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"):
            p = sb / slot / cname
            if p.exists():
                dst = rej_dir / cname
                try:
                    shutil.move(str(p), str(dst))
                    quarantined.append(f"{slot}/{cname}")
                except OSError:
                    pass
                break
    return quarantined


def _load_trusted_clips(sku_dir: Path, ometa: dict) -> set[str]:
    """Build/refresh zero-cost trusted clip allowlist from previously AI-approved (>=88) videos.
    Any clip that already passed visual audit with >=88 score (and was never quarantined) plus
    local AI hooks (`ai_hook_*.mp4`) & official packshots can pass future remixes at HK$0 API cost!
    """
    sb = sku_dir / "shot_bank"
    tp = sb / "_trusted_clips.json"
    trusted: set[str] = set()
    if tp.exists():
        try:
            trusted.update(json.loads(tp.read_text(encoding="utf-8")).get("trusted_clips") or [])
        except Exception:
            pass
    # Seed from already-approved high-score videos & never include rejected/bad clips
    rejected_clips: set[str] = set()
    for rec in ometa.values():
        if not isinstance(rec, dict):
            continue
        if rec.get("audit_verdict") == "REJECT_REEDIT":
            for q in rec.get("audit_quarantined") or []:
                rejected_clips.add(Path(str(q)).name)
    for rec in ometa.values():
        if not isinstance(rec, dict):
            continue
        if rec.get("audit_verdict") == "APPROVE" and int(rec.get("audit_score") or 0) >= 88:
            for c in rec.get("clips") or []:
                cn = Path(str(c)).name
                if cn and cn not in rejected_clips:
                    trusted.add(cn)
    # Local RTX 4080 AI hooks & official packshots are pre-verified zero-text
    for sub in ("01_hook_pain", "05_ending_packshot"):
        d = sb / sub
        if d.exists():
            for f in d.glob("*.mp4"):
                if f.name.startswith(("ai_hook_", "packshot_")):
                    trusted.add(f.name)
    trusted -= rejected_clips
    try:
        tp.write_text(json.dumps({"updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "trusted_clips": sorted(trusted)}, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return trusted


def audit_sku_outputs(
    sku_dir: Path,
    only_pending: bool = False,
    quarantine_bad_clips: bool = True,
    auto_reedit: bool = False,
    max_workers: int = 2,
    fast_pass_trusted: bool = False,
) -> dict:
    slicer = _load_slicer()
    cfg = slicer.load_vision_config()
    if cfg.get("provider") != "ollama" and not cfg.get("api_key"):
        raise RuntimeError("尚未配置 AI 视觉大模型 API Key，无法启动成片审计官。")

    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    identity_img = Image.open(sku_dir / "product_identity.png").convert("RGB")
    out_dir = sku_dir / "output"
    meta_path = out_dir / "_output_meta.json"
    ometa = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    trusted_clips = _load_trusted_clips(sku_dir, ometa) if fast_pass_trusted else set()

    mp4s = sorted(out_dir.glob("*.mp4"))
    targets = []
    fast_passed = []
    for p in mp4s:
        rec = ometa.get(p.name) or {}
        if only_pending and rec.get("audit_verdict") in ("APPROVE", "REJECT_REEDIT"):
            continue
        clips = [Path(str(c)).name for c in (rec.get("clips") or []) if c]
        if fast_pass_trusted and clips and p.stat().st_size > 200_000 and all(c in trusted_clips for c in clips):
            rec["status"] = "approved"
            rec["audit_verdict"] = "APPROVE"
            rec["audit_score"] = 92
            rec["audit_reason"] = f"本地零成本信任池放行（全部 {len(clips)} 个切片均已过 AI 视觉质检 ≥88 分，节省 Gemini API 费用）"
            rec["audit_bad_frames"] = []
            rec["audit_quarantined"] = []
            rec["audited_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            ometa[p.name] = rec
            fast_passed.append({"name": p.name, "score": 92, "verdict": "APPROVE", "status": "approved", "reason_zh": rec["audit_reason"], "clips": clips, "bad_frames": []})
            continue
        targets.append((p, rec))
    if fast_passed:
        meta_path.write_text(json.dumps(ometa, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== ⚡ 省钱极速放行 (HK$0 API) | SKU={sku_dir.name} | 信任池直通={len(fast_passed)} 条 | 仅剩含新切片需审={len(targets)} 条 ===", flush=True)

    print(f"=== 🛡️ AI 成片审计官启动 | SKU={sku_dir.name} | 模型={cfg.get('model')} | 待API审计={len(targets)}/{len(mp4s)} ===", flush=True)
    results = list(fast_passed)
    approved_list = list(fast_passed)
    rejected_list = []
    all_quarantined = []

    def _run_one(item):
        p, rec = item
        return _audit_one_video(p, rec, identity_img, prof, slicer, cfg)

    with ThreadPoolExecutor(max_workers=max(1, min(4, max_workers))) as ex:
        futs = {ex.submit(_run_one, it): it[0].name for it in targets}
        done_n = 0
        for fut in as_completed(futs):
            done_n += 1
            vname = futs[fut]
            try:
                r = fut.result()
                q_clips = []
                if r["verdict"] == "REJECT_REEDIT" and quarantine_bad_clips:
                    q_clips = _quarantine_clips_for_bad_frames(sku_dir, r["clips"], r["bad_frames"])
                    all_quarantined.extend(q_clips)
                r["quarantined_clips"] = q_clips

                rec = ometa.get(vname) or {}
                rec["status"] = r["status"]
                rec["audit_verdict"] = r["verdict"]
                rec["audit_score"] = r["score"]
                rec["audit_reason"] = r["reason_zh"]
                rec["audit_bad_frames"] = r["bad_frames"]
                rec["audit_quarantined"] = q_clips
                rec["audited_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                ometa[vname] = rec
                meta_path.write_text(json.dumps(ometa, ensure_ascii=False, indent=2), encoding="utf-8")

                results.append(r)
                if r["verdict"] == "APPROVE":
                    approved_list.append(r)
                    tag = "✅ 合格放行"
                else:
                    rejected_list.append(r)
                    tag = "❌ 打回重剪"
                q_msg = f" | 隔离坏镜头={len(q_clips)}" if q_clips else ""
                print(f"[PROGRESS {done_n}/{len(targets)}] {tag} ({r['score']}分) {vname} -> {r['reason_zh']}{q_msg}", flush=True)
            except Exception as exc:
                print(f"[AUDIT_ERR {done_n}/{len(targets)}] {vname}: {exc}", flush=True)

    summary = {
        "sku": sku_dir.name,
        "audited_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_audited": len(results),
        "approved_count": len(approved_list),
        "rejected_count": len(rejected_list),
        "quarantined_clips": sorted(set(all_quarantined)),
        "approved": [{"name": x["name"], "score": x["score"], "reason_zh": x["reason_zh"]} for x in approved_list],
        "rejected": [{"name": x["name"], "score": x["score"], "bad_frames": x["bad_frames"], "reason_zh": x["reason_zh"], "quarantined_clips": x["quarantined_clips"]} for x in rejected_list],
    }
    (out_dir / "_audit_report_latest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n=== 🛡️ 审计完成 | 合格可投={len(approved_list)} | 打回重剪={len(rejected_list)} | 隔离污染源镜头={len(summary['quarantined_clips'])} ===", flush=True)

    if auto_reedit and len(rejected_list) > 0:
        print(f"🔁 自动触发【打回重剪】补产 {len(rejected_list)} 条全新干净成片...", flush=True)
        subprocess.run([sys.executable, str(ENGINE_DIR / "02_mix_and_render.py"), "--sku-dir", str(sku_dir), "--count", str(len(rejected_list))], check=False)

    return summary


def main():
    ap = argparse.ArgumentParser(description="AI Output Auditor Agent (成片审计官)")
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--only-pending", action="store_true")
    ap.add_argument("--no-quarantine", action="store_true")
    ap.add_argument("--auto-reedit", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--fast-pass-trusted", action="store_true", help="Optional HK$0 trusted-clip fast-pass (default OFF: full Gemini 3.5-flash-lite API visual audit on every video)")
    args = ap.parse_args()
    audit_sku_outputs(
        Path(args.sku_dir),
        only_pending=args.only_pending,
        quarantine_bad_clips=not args.no_quarantine,
        auto_reedit=args.auto_reedit,
        max_workers=args.workers,
        fast_pass_trusted=args.fast_pass_trusted,
    )


if __name__ == "__main__":
    main()
