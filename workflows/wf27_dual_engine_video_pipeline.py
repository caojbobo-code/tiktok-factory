#!/usr/bin/env python3
"""
WF27: Dual-Engine ¥0 Video Factory Pipeline (Single/Multi-Account Muse 3-Lock + Local RTX 4080 Wan2.1-VACE -> WF17 V2.5 -> AI Auditor).

Architecture:
  - Track A (Remote Cloud, ¥0): Runs `wf26_muse_3lock_shot_factory.py` sequentially (1 account) or concurrently
    (`--muse-workers N` once 3-4 Muse accounts are added to MuseCanvas pool :18611) to generate 5s before->after
    pixel-locked transformation hooks (`shot_bank/01_hook_pain/muse_3lock_*.mp4`).
  - Track B (Local RTX 4080 SUPER :8188, ¥0): Runs IN PARALLEL with Track A via `wf7_ai_hook_generator.py`
    (`Gemini 3.1 Flash Image` identity-locked frame -> local `Wan2.1-VACE-1.3B` 3.56s motion hook -> visual QA gate ->
    `shot_bank/01_hook_pain/ai_hook_*.mp4`).
  - Stage C (Unified V2.5 Synthesis & Audit): Once Tracks A & B finish injecting fresh shots, triggers
    `wf17_hook_elite_studio.py` to synthesize Native-UGC split-screen V2.5 finished videos (fusing Muse + 4080 clips +
    6 zero-repeat Vietnamese human voices + verified promo cards) and audits every output via `07_output_auditor_agent.py` (>=90pt).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
VN_TZ = timezone(timedelta(hours=7))
REPORT_JSON = ROOT / "config" / "wf27_dual_engine_latest.json"
REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "WF27_双引擎视频流水线战报_latest.md"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0


def _check_engines() -> dict:
    out = {"muse_ok": False, "muse_accounts": 0, "comfy_ok": False, "comfy_gpu": "", "comfy_vram_free_gb": 0.0}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open("http://127.0.0.1:18611/health", timeout=4) as r:
            j = json.loads(r.read().decode("utf-8", errors="replace"))
            accs = [a for a in (j.get("accounts") or []) if a.get("logged_in")]
            out["muse_ok"] = bool(j.get("ok")) and len(accs) > 0
            out["muse_accounts"] = len(accs)
    except Exception as exc:
        out["muse_err"] = str(exc)
    try:
        with opener.open("http://127.0.0.1:8188/system_stats", timeout=4) as r:
            j = json.loads(r.read().decode("utf-8", errors="replace"))
            devs = j.get("devices") or []
            if devs:
                out["comfy_ok"] = True
                out["comfy_gpu"] = str(devs[0].get("name") or "")
                out["comfy_vram_free_gb"] = round(float(devs[0].get("vram_free") or 0) / (1024**3), 2)
    except Exception as exc:
        out["comfy_err"] = str(exc)
    return out


def _run_cmd(cmd: list[str], tag: str, timeout_s: int = 900) -> dict:
    t0 = time.time()
    print(f"  [START {tag}] {' '.join(cmd)}", flush=True)
    try:
        proc = subprocess.run(
            cmd, cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout_s, creationflags=_NOWIN,
        )
        dur = round(time.time() - t0, 1)
        tail = "\n".join((proc.stdout or "").splitlines()[-12:])
        err_tail = "\n".join((proc.stderr or "").splitlines()[-6:])
        ok = proc.returncode == 0
        print(f"  [{'PASS ✅' if ok else 'FAIL ❌'} {tag}] rc={proc.returncode} ({dur}s)", flush=True)
        if not ok and err_tail:
            print(f"    stderr: {err_tail[:300]}", flush=True)
        return {"tag": tag, "ok": ok, "rc": proc.returncode, "sec": dur, "tail": tail, "err": err_tail}
    except Exception as exc:
        return {"tag": tag, "ok": False, "rc": -1, "sec": round(time.time() - t0, 1), "tail": "", "err": str(exc)}


def _run_muse_track(muse_jobs: list[tuple[str, str]], workers: int) -> list[dict]:
    if not muse_jobs:
        return []
    results: list[dict] = []
    if workers <= 1:
        for sku, var in muse_jobs:
            cmd = [sys.executable, "-u", str(ROOT / "workflows" / "wf26_muse_3lock_shot_factory.py"), "--sku", sku, "--variant", var]
            results.append(_run_cmd(cmd, f"MUSE:{sku}:{var}", timeout_s=720))
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [
                ex.submit(
                    _run_cmd,
                    [sys.executable, "-u", str(ROOT / "workflows" / "wf26_muse_3lock_shot_factory.py"), "--sku", sku, "--variant", var],
                    f"MUSE:{sku}:{var}",
                    720,
                )
                for sku, var in muse_jobs
            ]
            for f in futs:
                results.append(f.result())
    return results


def _run_4080_track(
    wf7_skus: list[str],
    next_missing: int,
    use_gemini_frames: bool,
    retry_quarantined: bool = False,
    no_reuse_frames: bool = False,
) -> list[dict]:
    if not wf7_skus or next_missing <= 0:
        return []
    cmd = [
        sys.executable, "-u", str(ROOT / "workflows" / "wf7_ai_hook_generator.py"),
        "--skus", ",".join(wf7_skus),
        "--next-missing", str(next_missing),
        "--publish-to-bank",
        "--auto-start-comfy",
    ]
    if use_gemini_frames:
        cmd.append("--use-gemini-frames")
    if retry_quarantined:
        cmd.append("--retry-quarantined")
    if no_reuse_frames:
        cmd.append("--no-reuse-frames")
    return [_run_cmd(cmd, f"4080_WAN21:{'+'.join(wf7_skus)}", timeout_s=900)]


def _run_dirty_track(dirty_skus: list[str], dirty_engine: str, dirty_limit: int) -> list[dict]:
    if not dirty_skus or dirty_limit <= 0:
        return []
    cmd = [
        sys.executable, "-u", str(ROOT / "workflows" / "wf27b_dirty_pain_shot_factory.py"),
        "--engine", dirty_engine,
        "--skus", ",".join(dirty_skus),
        "--limit", str(dirty_limit),
    ]
    return [_run_cmd(cmd, f"WF27B_DIRTY:{dirty_engine}:{'+'.join(dirty_skus)}", timeout_s=1800)]


def _run_wf17_stage(render_specs: list[tuple[str, str, int]], auto_dirty_top: bool = True) -> list[dict]:
    out: list[dict] = []
    for sku, only_slots, count in render_specs:
        cmd = [
            sys.executable, "-u", str(ROOT / "workflows" / "wf17_hook_elite_studio.py"),
            "--sku-dir", str(ROOT / "products" / sku),
            "--voice-engine", "ugc",
            "--max-rounds", "2",
        ]
        if auto_dirty_top:
            cmd.append("--auto-dirty-top")
        if only_slots:
            cmd.extend(["--only-slots", only_slots, "--target-pass", str(len([s for s in only_slots.split(",") if s.strip()]))])
        else:
            cmd.extend(["--count", str(count), "--target-pass", str(count)])
        out.append(_run_cmd(cmd, f"WF17:{sku}:{only_slots or count}", timeout_s=900))
    return out


def _snapshot_shot_bank(skus: list[str]) -> dict[str, dict]:
    snap = {}
    for sku in skus:
        d = ROOT / "products" / sku / "shot_bank" / "01_hook_pain"
        fs = sorted(p.name for p in d.glob("*.mp4")) if d.exists() else []
        snap[sku] = {
            "total_hook_clips": len(fs),
            "muse_3lock_clips": [n for n in fs if n.startswith("muse_3lock_")],
            "wan4080_clips": [n for n in fs if n.startswith("ai_hook_")],
            "dirty_pain_clips": [n for n in fs if n.startswith("dirty_")],
        }
    return snap


def main():
    ap = argparse.ArgumentParser(description="WF27 Dual-Engine ¥0 Video Pipeline (Muse 3-Lock + Local 4080 Wan2.1-VACE -> WF17)")
    ap.add_argument("--muse-jobs", default="oval_face_sponge_vn:default,laptop_stand_mini_vn:default",
                    help="Comma-separated sku:variant pairs for Muse 3-Lock (WF26)")
    ap.add_argument("--muse-workers", type=int, default=1, help="Muse concurrency (1 for single account, 3-4 once multi-account pool is active)")
    ap.add_argument("--wf7-skus", default="dishcloth_zero_vn,eyebrow_razor_fulltest",
                    help="Comma-separated SKUs for Local 4080 Wan2.1-VACE (WF7)")
    ap.add_argument("--wf7-next-missing", type=int, default=1, help="Missing scenes per SKU to render on local 4080")
    ap.add_argument("--use-gemini-frames", action="store_true", default=True)
    ap.add_argument("--retry-quarantined", action="store_true", help="Retry quarantined WF7 scenes")
    ap.add_argument("--no-reuse-frames", action="store_true", help="Force fresh Gemini first-frame generation in WF7")
    ap.add_argument("--wf17-renders", default="dishcloth_zero_vn|V25_DUAL_MUSE_PAN,V25_DUAL_MUSE_NONSTICK|2",
                    help="Semicolon-separated sku|only_slots|count specs to assemble after shot generation")
    ap.add_argument("--dirty-skus", default="", help="Optional SKUs for WF27B dirty-pain TOP shot generation (e.g. dishcloth_zero_vn)")
    ap.add_argument("--dirty-engine", default="local_4080", choices=["local_4080", "ark_seedance_480p", "minimax_h3_480p"])
    ap.add_argument("--dirty-limit", type=int, default=0, help="Number of dirty-pain shots to generate via WF27B")
    ap.add_argument("--skip-wf17", action="store_true")
    args = ap.parse_args()

    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    print(f"=== 🚀 WF27 双引擎 ¥0 视频流水线启动 ({ts_vn}) ===", flush=True)
    health = _check_engines()
    print(f"  [引擎体检] Muse={health['muse_ok']} (账号数={health['muse_accounts']}) | Local4080={health['comfy_ok']} ({health['comfy_gpu']} Free={health['comfy_vram_free_gb']}GB)", flush=True)

    muse_jobs: list[tuple[str, str]] = []
    for tok in [x.strip() for x in args.muse_jobs.split(",") if x.strip()]:
        parts = tok.split(":", 1)
        muse_jobs.append((parts[0], parts[1] if len(parts) > 1 else "default"))
    wf7_skus = [x.strip() for x in args.wf7_skus.split(",") if x.strip()]
    dirty_skus = [x.strip() for x in args.dirty_skus.split(",") if x.strip()]

    render_specs: list[tuple[str, str, int]] = []
    if not args.skip_wf17 and args.wf17_renders.strip():
        for spec in [x.strip() for x in args.wf17_renders.split(";") if x.strip()]:
            p = spec.split("|")
            sku = p[0].strip()
            slots = p[1].strip() if len(p) > 1 else ""
            cnt = int(p[2]) if len(p) > 2 and p[2].strip().isdigit() else 1
            render_specs.append((sku, slots, cnt))

    tracked_skus = sorted({s for s, _ in muse_jobs} | set(wf7_skus) | set(dirty_skus) | {s for s, _, _ in render_specs})
    before_snap = _snapshot_shot_bank(tracked_skus)

    # STAGE 1+2: Run Track A (Muse 3-Lock Cloud) AND Local 4080 (WF7 + optional WF27B sequential on GPU) IN PARALLEL!
    print("\n=== 阶段 1/2：双引擎并行补血 (Muse 3-Lock ∥ Local 4080 Wan2.1-VACE + WF27B 脏镜头工厂) ===", flush=True)
    dirty_res: list[dict] = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_muse = pool.submit(_run_muse_track, muse_jobs if health["muse_ok"] else [], args.muse_workers)
        def _gpu_seq():
            w = _run_4080_track(
                wf7_skus if health["comfy_ok"] else [],
                args.wf7_next_missing,
                args.use_gemini_frames,
                args.retry_quarantined,
                args.no_reuse_frames,
            )
            d = _run_dirty_track(dirty_skus, args.dirty_engine, args.dirty_limit) if (dirty_skus and args.dirty_limit > 0) else []
            return w, d
        f_gpu = pool.submit(_gpu_seq)
        muse_res = f_muse.result()
        wan_res, dirty_res = f_gpu.result()

    after_snap = _snapshot_shot_bank(tracked_skus)

    # STAGE 3: Unified WF17 V2.5 Assembly + AI Auditor (>=90pt)
    wf17_res: list[dict] = []
    if render_specs:
        print("\n=== 阶段 3：WF17 双引擎合体成片渲染 + AI 审计官质检 ===", flush=True)
        wf17_res = _run_wf17_stage(render_specs, auto_dirty_top=True)

    summary = {
        "ts_vn": ts_vn,
        "engine_health": health,
        "before_shot_bank": before_snap,
        "after_shot_bank": after_snap,
        "muse_results": muse_res,
        "wan4080_results": wan_res,
        "dirty_results": dirty_res,
        "wf17_results": wf17_res,
    }
    REPORT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write Markdown report
    lines = [
        f"# WF27 双引擎 ¥0 视频流水线战报 ({ts_vn})",
        f"- **Muse 3-Lock 引擎**: `{'在线' if health['muse_ok'] else '离线'}`（当前在线账号数: `{health['muse_accounts']}`，并发度 `{args.muse_workers}`）",
        f"- **本地 4080 视频模型 (`Wan2.1-VACE-1.3B`)**: `{'在线' if health['comfy_ok'] else '离线'}`（`{health['comfy_gpu']}`，空闲显存 `{health['comfy_vram_free_gb']} GB`）",
        "",
        "## 镜头库补血前后对比 (`shot_bank/01_hook_pain/`)",
        "| SKU | 补血前 Muse / 4080 | 补血后 Muse / 4080 | 新增 |",
        "|---|---|---|---|",
    ]
    for sku in tracked_skus:
        b = before_snap[sku]
        a = after_snap[sku]
        dm = len(a["muse_3lock_clips"]) - len(b["muse_3lock_clips"])
        dw = len(a["wan4080_clips"]) - len(b["wan4080_clips"])
        lines.append(f"| `{sku}` | `{len(b['muse_3lock_clips'])}` / `{len(b['wan4080_clips'])}` | `{len(a['muse_3lock_clips'])}` / `{len(a['wan4080_clips'])}` | `+{dm} Muse, +{dw} 4080` |")
    lines.append("")
    lines.append("## 执行明细")
    for r in muse_res + wan_res + wf17_res:
        lines.append(f"- **{'✅' if r['ok'] else '❌'} `{r['tag']}`** ({r['sec']}s, rc={r['rc']})")
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n=== ✅ WF27 双引擎流水线完成 | 报告: {REPORT_MD} ===", flush=True)


if __name__ == "__main__":
    main()
