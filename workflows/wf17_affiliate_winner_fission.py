#!/usr/bin/env python3
"""
WF17: Affiliate-Winner 1:10 Zero-Commission Fission Pipeline (达人爆片 1:10 零佣金裂变引擎)

Workflow:
  1. Reads winning affiliate creator metadata (`products/<sku>/aff_winners/winners_manifest.json`).
  2. Plans & renders 10 distinct 0%-commission variants across cloned affiliate-winner frameworks
     via `engine/02_mix_and_render.py` (using locked AI consistent host hooks + clean real shots +
     final-3s native TikTok Shop VN card overlay + unique BGM/VO/subtitle hooks).
  3. Runs 3-frame perceptual dHash dedup gate (`08b_video_dedup_and_fission.py`, threshold < 0.85).
  4. Runs AI Output Auditor (`engine/07_output_auditor_agent.py`, pass >= 85 pts, auto-quarantine bad slices).
  5. Enqueues all passing >=85-pt 0%-commission videos into `config/gmvmax_publish_queue.json`
     and optionally runs `workflows/wf5_auto_creative_uploader.py` for zero-popup upload into `创意作品`!
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engine"
WF_DIR = ROOT / "workflows"
QUEUE_FILE = ROOT / "config" / "gmvmax_publish_queue.json"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(WF_DIR))
try:
    import silent_win  # noqa: F401
except Exception:
    pass


DEFAULT_DISHCLOTH_FRAMEWORKS = [
    ("dc_affclone01_health_bacteria_roi372", 4),
    ("dc_affclone02_price_combo_75orders", 4),
    ("dc_affclone03_stack_value_roi233", 2),
]


def _run(cmd: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    print(f"[WF17] RUN: {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _load_queue() -> list[dict]:
    if not QUEUE_FILE.exists():
        return []
    try:
        d = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else list(d.get("items") or [])
    except Exception:
        return []


def _save_queue(items: list[dict]) -> None:
    QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def run_fission(sku: str, count: int = 10, upload: bool = True, max_upload: int = 10) -> dict:
    sku_dir = ROOT / "products" / sku
    out_dir = sku_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    py = sys.executable or "python"

    before_mp4s = {p.name for p in out_dir.glob("*.mp4")}
    t0 = time.time()

    # 1) Render 10 fission variants split across the 3 cloned affiliate-winner frameworks
    if sku == "dishcloth_zero_vn":
        plan_splits = DEFAULT_DISHCLOTH_FRAMEWORKS
        if count != 10:
            c1 = max(1, round(count * 0.4))
            c2 = max(1, round(count * 0.4))
            c3 = max(0, count - c1 - c2)
            plan_splits = [
                ("dc_affclone01_health_bacteria_roi372", c1),
                ("dc_affclone02_price_combo_75orders", c2),
                ("dc_affclone03_stack_value_roi233", c3),
            ]
    else:
        plan_splits = [(None, count)]

    render_logs = []
    for fw_id, n in plan_splits:
        if n <= 0:
            continue
        cmd = [py, "-u", str(ENGINE / "02_mix_and_render.py"), "--sku-dir", str(sku_dir), "--count", str(n)]
        if fw_id:
            cmd += ["--framework-id", fw_id]
        r = _run(cmd, timeout=900)
        render_logs.append({"framework_id": fw_id, "count": n, "rc": r.returncode, "tail": (r.stdout or "")[-400:]})
        print(f"[WF17] Rendered {fw_id} x{n} -> rc={r.returncode}", flush=True)

    after_mp4s = sorted(p for p in out_dir.glob("*.mp4") if p.name not in before_mp4s)
    print(f"[WF17] Newly rendered fission MP4s: {len(after_mp4s)}", flush=True)

    # 2) Perceptual 3-frame dHash dedup gate (< 0.85)
    dedup_kept: list[Path] = []
    dedup_dropped: list[dict] = []
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("dedup_mod", ENGINE / "08b_video_dedup_and_fission.py")
        dmod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dmod)
        for mp4 in after_mp4s:
            is_dup, max_sim, matched = dmod.check_duplicate(mp4, sku_dir, threshold=0.85)
            if is_dup:
                dedup_dropped.append({"file": mp4.name, "sim": round(max_sim, 3), "matched": matched})
                rej = out_dir / "_dedup_rejected"
                rej.mkdir(exist_ok=True)
                mp4.rename(rej / mp4.name)
            else:
                dedup_kept.append(mp4)
        dmod.index_sku_outputs(sku_dir, threshold=0.85)
    except Exception as exc:
        print(f"[WF17] Dedup warning (continuing): {exc}", flush=True)
        dedup_kept = list(after_mp4s)

    print(f"[WF17] After dHash dedup: kept={len(dedup_kept)}, dropped={len(dedup_dropped)}", flush=True)

    # 3) AI Output Auditor (>=85分 pass gate) on newly created fission videos
    aud_r = _run([py, "-u", str(ENGINE / "07_output_auditor_agent.py"), "--sku-dir", str(sku_dir), "--only-pending"], timeout=600)
    print(f"[WF17] Auditor rc={aud_r.returncode}", flush=True)

    # Read _audit_report_latest.json to filter passing >=85 videos among dedup_kept
    audit_report_p = out_dir / "_audit_report_latest.json"
    approved_map: dict[str, float] = {}
    if audit_report_p.exists():
        try:
            rep = json.loads(audit_report_p.read_text(encoding="utf-8"))
            for entry in (rep.get("approved") or []):
                nm = entry.get("name") or entry.get("file") or ""
                if nm:
                    approved_map[nm] = float(entry.get("score") or 90)
        except Exception:
            pass

    approved_new: list[dict] = []
    rejected_new: list[dict] = []
    for mp4 in dedup_kept:
        if not mp4.exists():
            rejected_new.append({"file": mp4.name, "reason": "moved_by_auditor"})
            continue
        if mp4.name in approved_map and approved_map[mp4.name] >= 85:
            approved_new.append({"file": mp4.name, "path": str(mp4), "score": approved_map[mp4.name]})
        else:
            rejected_new.append({"file": mp4.name, "score": approved_map.get(mp4.name, 0), "verdict": "not_approved"})

    # 4) Enqueue approved 0%-commission fission variants into gmvmax_publish_queue.json
    q_items = _load_queue()
    existing_files = {str(it.get("file") or "") for it in q_items}
    enqueued = 0
    now_s = time.strftime("%Y-%m-%d %H:%M:%S")
    for item in approved_new:
        if item["file"] not in existing_files:
            q_items.append({
                "sku": sku,
                "file": item["file"],
                "path": item["path"],
                "status": "ready_to_upload",
                "source": "wf17_affiliate_winner_fission_1to10",
                "audit_score": item["score"],
                "added_at": now_s,
            })
            existing_files.add(item["file"])
            enqueued += 1
    _save_queue(q_items)
    print(f"[WF17] Enqueued {enqueued} approved 0%-comm fission videos to publish queue", flush=True)

    # 5) Silent zero-popup upload via WF5 (if enabled)
    upload_rc = None
    upload_tail = ""
    if upload and enqueued > 0:
        ur = _run([py, "-u", str(WF_DIR / "wf5_auto_creative_uploader.py"), "--skus", sku, "--max-per-sku", str(max_upload)], timeout=600)
        upload_rc = ur.returncode
        upload_tail = (ur.stdout or "")[-600:]
        print(f"[WF17] WF5 upload rc={upload_rc}", flush=True)

    summary = {
        "sku": sku,
        "completed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 1),
        "rendered_count": len(after_mp4s),
        "dedup_kept": len(dedup_kept),
        "dedup_dropped": dedup_dropped,
        "approved_count": len(approved_new),
        "approved_files": approved_new,
        "rejected_count": len(rejected_new),
        "enqueued_count": enqueued,
        "upload_rc": upload_rc,
        "upload_tail": upload_tail,
    }
    report_p = sku_dir / "aff_winners" / "fission_run_latest.json"
    report_p.parent.mkdir(parents=True, exist_ok=True)
    report_p.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku", default="dishcloth_zero_vn")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--max-upload", type=int, default=10)
    args = ap.parse_args()
    run_fission(args.sku, count=args.count, upload=not args.no_upload, max_upload=args.max_upload)
