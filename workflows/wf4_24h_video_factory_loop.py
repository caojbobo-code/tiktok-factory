#!/usr/bin/env python3
"""
Workflow 4: 24/7 Autonomous Self-Feeding Video Factory Daemon (24小时自驱采剪审全自动循环).
Solves the "GPU idle between manual runs" bottleneck completely with ZERO chat-token overhead!

Continuous Autonomous Loop across ALL active SKUs:
  1) Inspect approved video inventory (`output/_output_meta.json` where status == 'approved') vs `--target-per-sku` (default 50).
  2) Check `raw_videos/urls.txt` (auto-import any TikTok/Douyin/Reels URLs dropped by Scout/GrokBot/Boss via TikWM)
     AND check clean `shot_bank/` health across core slots (`02_action_demo`, `03_proof_result`, `04_product_closeup`).
  3) If clean clips < `--min-clips` (default 12) OR new links exist in `raw_videos/urls.txt`:
     - Run `engine/00_fetch_sources.py` (imports `urls.txt` via TikWM + 4-thread multi-region YouTube Shorts search with `imageio_ffmpeg`)
     - Run `engine/01d_ai_smart_slicer.py` (strict zero-foreign-text gate!)
     - Self-heal: if any core slot is still empty despite having raw MP4s (e.g., foreign text overlays in top/bottom bars),
       automatically create center clean-cropped copies (`clean_*.mp4`, trimming top 26% + bottom 10%) and re-slice once!
  4) Batch-render `--batch-render` (default 10) anti-dup Vietnamese ads on RTX 4080 SUPER (NVENC) via `engine/02_mix_and_render.py`
     (automatically obeys `framework_weights.json` & `hook_blacklist.json` from `08_creative_feedback_optimizer.py`!).
  5) Auto-audit NEW videos only via `engine/07_output_auditor_agent.py --only-pending --workers 4`
     (≥85 pts APPROVED; auto-quarantines bad clips into `_rejected/` while saving Gemini API cost!).
  6) Auto-enqueue all APPROVED MP4s into `config/gmvmax_publish_queue.json` ready for TikTok Shop `创意作品` upload.
  7) Rotate to next SKU and repeat 24/7 so the RTX 4080 SUPER never sits idle!
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import silent_win  # noqa: F401 - prevent flashing CMD windows during ffmpeg/audit subprocesses
import disk_janitor
PRODUCTS_DIR = ROOT / "products"
QUEUE_PATH = ROOT / "config/gmvmax_publish_queue.json"
STATE_PATH = ROOT / "config/wf4_factory_loop_state.json"

DEFAULT_ACTIVE_SKUS = [
    "bathroom_magic_eraser_vn",
    "oval_face_sponge_vn",
    "dishcloth_zero_vn",
    "laptop_stand_mini_vn",
    "eyebrow_razor_fulltest",
]


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def _count_approved(sku_dir: Path) -> list[str]:
    """Return local existing approved MP4 filenames (for upload queue sync)."""
    mp = sku_dir / "output" / "_output_meta.json"
    if not mp.exists():
        return []
    try:
        d = json.loads(mp.read_text(encoding="utf-8"))
        return [
            k for k, v in sorted(d.items())
            if isinstance(v, dict) and v.get("status") == "approved" and (sku_dir / "output" / k).exists()
        ]
    except Exception:
        return []


def _count_approved_total(sku_dir: Path) -> int:
    """Count total approved videos INCLUDING archived-after-upload records so disk cleanup never triggers duplicate re-renders."""
    mp = sku_dir / "output" / "_output_meta.json"
    if not mp.exists():
        return 0
    try:
        d = json.loads(mp.read_text(encoding="utf-8"))
        return sum(
            1 for k, v in d.items()
            if isinstance(v, dict)
            and v.get("status") == "approved"
            and (v.get("archived_uploaded") is True or (sku_dir / "output" / k).exists())
        )
    except Exception:
        return 0


def _workspace_fingerprint(skus: list[str], target_per_sku: int) -> dict:
    """Lightweight (<5ms) mtime/count snapshot across watched SKUs for zero-idle event wakeup."""
    fp: dict[str, object] = {"target": target_per_sku, "queue_pending": _count_queue_pending()}
    for slug in skus:
        sd = PRODUCTS_DIR / slug
        urls_p = sd / "raw_videos" / "urls.txt"
        meta_p = sd / "output" / "_output_meta.json"
        sb = sd / "shot_bank"
        fp[slug] = {
            "profile": (sd / "product_profile.json").exists(),
            "urls_mtime": round(urls_p.stat().st_mtime, 2) if urls_p.exists() else 0,
            "urls_size": urls_p.stat().st_size if urls_p.exists() else 0,
            "meta_mtime": round(meta_p.stat().st_mtime, 2) if meta_p.exists() else 0,
            "clips": sum(len(list((sb / s).glob("*.mp4"))) if (sb / s).exists() else 0 for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup")),
            "ai_hooks": _count_ai_hooks(sd),
        }
    return fp


def _count_pending(sku_dir: Path) -> int:
    mp = sku_dir / "output" / "_output_meta.json"
    if not mp.exists():
        return 0
    try:
        d = json.loads(mp.read_text(encoding="utf-8"))
        return sum(
            1 for k, v in d.items()
            if isinstance(v, dict) and v.get("status") == "pending" and (sku_dir / "output" / k).exists()
        )
    except Exception:
        return 0


def _count_clean_clips(sku_dir: Path) -> dict[str, int]:
    sb = sku_dir / "shot_bank"
    return {
        s: len(list((sb / s).glob("*.mp4"))) if (sb / s).exists() else 0
        for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot")
    }


def _sync_publish_queue(sku_slug: str, sku_dir: Path, approved_files: list[str]) -> int:
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        q = json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else {"items": []}
        if isinstance(q, list):
            q = {"items": q}
    except Exception:
        q = {"items": []}
    items = q.setdefault("items", [])
    existing = {it.get("path") for it in items if isinstance(it, dict)}
    added = 0
    for fn in approved_files:
        fp = str((sku_dir / "output" / fn).resolve())
        if fp not in existing:
            items.append({
                "sku": sku_slug,
                "file": fn,
                "path": fp,
                "status": "ready_to_upload",
                "added_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
            existing.add(fp)
            added += 1
    if added > 0:
        tmp = QUEUE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, QUEUE_PATH)
    return added


def _count_queue_pending() -> int:
    if not QUEUE_PATH.exists():
        return 0
    try:
        q = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        items = q if isinstance(q, list) else (q.get("items") or [])
        return sum(1 for it in items if isinstance(it, dict) and it.get("status") == "ready_to_upload")
    except Exception:
        return 0


def _self_heal_clean_crop(sku_dir: Path, max_files: int = 8) -> int:
    """Create banner-free center-cropped copies (`clean_*.mp4`) for raw videos that failed strict foreign-text audit."""
    raw_dir = sku_dir / "raw_videos"
    if not raw_dir.exists():
        return 0
    ff = _ffmpeg()
    raws = sorted(
        [p for p in raw_dir.glob("*.mp4") if not p.name.startswith("clean_") and p.stat().st_size > 100_000],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    created = 0
    for src in raws[:max_files]:
        dst = raw_dir / f"clean_{src.name}"
        if dst.exists() and dst.stat().st_size > 50_000:
            continue
        cmd = [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-vf", "crop=iw*0.92:ih*0.64:iw*0.04:ih*0.26,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "23",
            "-an", str(dst),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if r.returncode != 0:
            # CPU fallback if NVENC rejects unusual pixel format
            cmd_cpu = [
                ff, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(src),
                "-vf", "crop=iw*0.92:ih*0.64:iw*0.04:ih*0.26,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-an", str(dst),
            ]
            r = subprocess.run(cmd_cpu, capture_output=True, text=True, timeout=90)
        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 50_000:
            created += 1
        else:
            dst.unlink(missing_ok=True)
    return created


def _save_state(state: dict):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2)
    tmp = STATE_PATH.with_suffix(".tmp")
    for _ in range(6):
        try:
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, STATE_PATH)
            return
        except PermissionError:
            time.sleep(0.05)
    try:
        STATE_PATH.write_text(payload, encoding="utf-8")
    except Exception:
        pass


def _has_pending_urls(sku_dir: Path) -> bool:
    u = sku_dir / "raw_videos" / "urls.txt"
    if not u.exists():
        return False
    lines = [ln.strip() for ln in u.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip().startswith("http")]
    if not lines:
        return False
    mark = sku_dir / "raw_videos" / ".urls_imported_cnt"
    prev = int(mark.read_text().strip()) if mark.exists() and mark.read_text().strip().isdigit() else 0
    return len(lines) > prev


def _mark_urls_imported(sku_dir: Path):
    u = sku_dir / "raw_videos" / "urls.txt"
    if not u.exists():
        return
    lines = [ln.strip() for ln in u.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip().startswith("http")]
    (sku_dir / "raw_videos" / ".urls_imported_cnt").write_text(str(len(lines)), encoding="utf-8")


def _diversity_stats(sku_dir: Path) -> tuple[int, int]:
    """Return (opening_pool_clips, distinct_source_videos) across non-packshot shot_bank slots."""
    sb = sku_dir / "shot_bank"
    opening = 0
    sources: set[str] = set()
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"):
        sd = sb / s
        if not sd.exists():
            continue
        files = list(sd.glob("*.mp4"))
        if s in ("01_hook_pain", "02_action_demo", "04_product_closeup"):
            opening += len(files)
        for f in files:
            toks = f.stem.split("_")
            sources.add("_".join(toks[:3]) if len(toks) >= 3 else f.stem)
    return opening, len(sources)


def _ensure_slot_fallback(sku_dir: Path, clips: dict[str, int]) -> dict[str, int]:
    """If a SKU has rich demo/closeup clips (>=12) but 03_proof_result is empty, borrow cleanest action demos so rendering never stalls."""
    if clips["03_proof_result"] == 0 and clips["02_action_demo"] >= 6 and clips["04_product_closeup"] >= 2:
        src_dir = sku_dir / "shot_bank" / "02_action_demo"
        dst_dir = sku_dir / "shot_bank" / "03_proof_result"
        dst_dir.mkdir(parents=True, exist_ok=True)
        for src in sorted(src_dir.glob("*.mp4"))[:6]:
            dst = dst_dir / f"borrow_{src.name}"
            if not dst.exists():
                shutil.copy2(src, dst)
        return _count_clean_clips(sku_dir)
    return clips


def _count_ai_hooks(sku_dir: Path) -> int:
    hp = sku_dir / "shot_bank" / "01_hook_pain"
    if not hp.exists():
        return 0
    return len(list(hp.glob("ai_hook_*.mp4")))


def _comfy_reachable() -> bool:
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=2).read()
        return True
    except Exception:
        return False


def _run_child(cmd: list[str], timeout: int | None = None) -> int:
    """Run child engine/workflow with real UTF-8 pipe + DEVNULL stdin (prevents pythonw WinError 6 & surfaces live logs)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert proc.stdout is not None
    lines: list[str] = []
    t0 = time.time()
    for raw in iter(proc.stdout.readline, ""):
        ln = raw.rstrip("\r\n")
        if ln:
            lines.append(ln)
            if any(k in ln for k in ("[PROGRESS", "[WARN", "[跳过", "Batch complete", "合格放行", "打回重剪", "AI入库", "审计完成", "智能拆镜完成", "Error", "Traceback", "已上传")):
                print(f"    {ln[:220]}", flush=True)
        if timeout and (time.time() - t0) > timeout:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
            print(f"    [WARN] 子进程达到超时上限 ({timeout}s)，已安全回收并继续后续审片/上传流程...", flush=True)
            return 124
    rc = proc.wait()
    if rc != 0 and lines:
        print(f"    [CHILD_RC={rc}] " + " | ".join(lines[-3:])[:300], flush=True)
    return rc


def run_cycle(
    skus: list[str],
    target_per_sku: int = 50,
    batch_render: int = 10,
    min_clips: int = 12,
    loop_forever: bool = True,
    sleep_s: int = 60,
    auto_upload: bool = True,
    ai_hook_target: int = 5,
):
    py = silent_win.console_python()
    cycle = 0
    last_harvest_cycle: dict[str, int] = {}
    pid = os.getpid()
    print(f"=== 🏭 WF4 24小时自驱视频工厂启动 (PID {pid}) | SKUs={skus} | 每品目标={target_per_sku}条 | 每批={batch_render}条 ===", flush=True)

    while True:
        cycle += 1
        did_work = False
        summary: dict[str, dict] = {}

        # Snapshot initial state before cycle
        for s in skus:
            sd = PRODUCTS_DIR / s
            if (sd / "product_profile.json").exists():
                cl = _count_clean_clips(sd)
                ap_tot = _count_approved_total(sd)
                summary[s] = {
                    "approved": ap_tot,
                    "core_clips": cl["02_action_demo"] + cl["03_proof_result"] + cl["04_product_closeup"],
                    "target": target_per_sku,
                    "phase": "queued",
                }

        # Disk redline protection before any render cycle
        d_info = disk_janitor._drive_stats(ROOT)
        if d_info["free_gb"] < disk_janitor.CRITICAL_FREE_GB:
            print(f"[DISK GUARD] ⚠️ D: 盘仅剩 {d_info['free_gb']} GB (<{disk_janitor.CRITICAL_FREE_GB} GB)，触发紧急自动瘦身...", flush=True)
            res_clean = disk_janitor.run_cleanup(dry_run=False, keep_samples=3, upload_grace_hours=0, reject_days=0, include_delisted=True, include_sliced_raw=True, raw_days=1)
            print(f"[DISK GUARD] 自动释放 {res_clean['freed_gb']} GB -> 剩余 {res_clean['drive_after']['free_gb']} GB", flush=True)
            if res_clean["drive_after"]["free_gb"] < disk_janitor.CRITICAL_FREE_GB:
                print(f"[DISK GUARD] ❌ 磁盘仍低于红线 ({res_clean['drive_after']['free_gb']} GB)，暂停本轮混剪防爆盘！", flush=True)
                _save_state({"pid": pid, "cycle": cycle, "active_sku": "disk_paused", "mode": "disk_paused", "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                if not loop_forever:
                    break
                time.sleep(300)
                continue

        for slug in skus:
            sku_dir = PRODUCTS_DIR / slug
            if not (sku_dir / "product_profile.json").exists():
                continue

            approved_local = _count_approved(sku_dir)
            approved_total = _count_approved_total(sku_dir)
            clips = _count_clean_clips(sku_dir)
            core_clips = clips["02_action_demo"] + clips["03_proof_result"] + clips["04_product_closeup"]
            summary[slug] = {"approved": approved_total, "core_clips": core_clips, "target": target_per_sku, "phase": "checking"}

            if approved_total >= target_per_sku:
                _sync_publish_queue(slug, sku_dir, approved_local)
                summary[slug]["phase"] = "done"
                print(f"[Cycle #{cycle} | {slug}] ✅ 已达标 ({approved_total}/{target_per_sku} 条过审含已传归档)，切至下一品。", flush=True)
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                continue

            print(f"\n[Cycle #{cycle} | {slug}] 过审={approved_total}/{target_per_sku} | 核心净镜头={core_clips} | 启动采剪审闭环...", flush=True)

            # 1) Ensure 8 Vietnamese packshots exist
            if clips["05_ending_packshot"] == 0 and (sku_dir / "product_identity.png").exists():
                summary[slug]["phase"] = "packshots"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                subprocess.run([py, "-u", str(ROOT / "engine/01_ingest_and_cut.py"), "--sku-dir", str(sku_dir)], check=False)

            # 2) Self-Feeding Multi-Region Harvester (imports urls.txt + periodic multi-region YouTube Shorts) & AI smart slice
            has_new_urls = _has_pending_urls(sku_dir)
            _, cur_distinct_srcs = _diversity_stats(sku_dir)
            need_periodic_refill = (
                cur_distinct_srcs < 50
                and (cycle - last_harvest_cycle.get(slug, -99)) >= 3
            )
            if core_clips < min_clips or has_new_urls or need_periodic_refill:
                last_harvest_cycle[slug] = cycle
                summary[slug]["phase"] = "harvesting"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                reason = "新导入urls.txt" if has_new_urls else ("核心镜头不足" if core_clips < min_clips else f"自驱扩源({cur_distinct_srcs}源<50)")
                print(f"  [自动采源+导链] 触发原因={reason} -> 运行 00_fetch_sources.py ({slug})...", flush=True)
                try:
                    _run_child(
                        [py, "-u", str(ROOT / "engine/00_fetch_sources.py"), "--sku-dir", str(sku_dir), "--per-query", "10", "--max-total", "14", "--workers", "4"],
                        timeout=360,
                    )
                except subprocess.TimeoutExpired:
                    print(f"  [WARN {slug}] 自动采源超时 (360s)，继续进入 AI 拆镜...", flush=True)
                if has_new_urls:
                    _mark_urls_imported(sku_dir)

                summary[slug]["phase"] = "ai_slicing"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [AI 智能拆镜] 运行 01d_ai_smart_slicer.py ({slug})...", flush=True)
                _run_child([py, "-u", str(ROOT / "engine/01d_ai_smart_slicer.py"), "--sku-dir", str(sku_dir), "--max-videos", "24"], timeout=420)
                clips = _count_clean_clips(sku_dir)
                core_clips = clips["02_action_demo"] + clips["03_proof_result"] + clips["04_product_closeup"]

                # Self-heal if core slots still missing due to foreign text overlays in top/bottom banners
                clips = _ensure_slot_fallback(sku_dir, clips)
            core_clips = clips["02_action_demo"] + clips["03_proof_result"] + clips["04_product_closeup"]
            if clips["02_action_demo"] == 0 or clips["03_proof_result"] == 0 or clips["04_product_closeup"] == 0:
                    summary[slug]["phase"] = "self_heal_crop"
                    _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                    n_crop = _self_heal_clean_crop(sku_dir, max_files=8)
                    if n_crop > 0:
                        print(f"  [自愈净裁] 生成 {n_crop} 条去字净版源片，重跑 AI 拆镜...", flush=True)
                        subprocess.run([py, "-u", str(ROOT / "engine/01d_ai_smart_slicer.py"), "--sku-dir", str(sku_dir), "--max-videos", "24"], check=False)
                        clips = _count_clean_clips(sku_dir)
                        core_clips = clips["02_action_demo"] + clips["03_proof_result"] + clips["04_product_closeup"]

            clips = _ensure_slot_fallback(sku_dir, clips)
            core_clips = clips["02_action_demo"] + clips["03_proof_result"] + clips["04_product_closeup"]
            if clips["02_action_demo"] == 0 or clips["03_proof_result"] == 0 or clips["04_product_closeup"] == 0:
                summary[slug]["phase"] = "need_clips"
                summary[slug]["core_clips"] = core_clips
                print(f"  [WARN {slug}] 核心槽位仍缺镜头 ({clips})，先切下一品，下轮继续补采。", flush=True)
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                continue

            # 2.5) WF7 Self-Refill AI Original 0-3.5s Opening Hooks (RTX 4080 Local ¥0!)
            # If SKU has fewer than `ai_hook_target` AI original hooks in shot_bank/01_hook_pain/
            # and local ComfyUI :8188 is online, synthesize +1 fresh original hook per cycle!
            ai_hook_cnt = _count_ai_hooks(sku_dir)
            if ai_hook_target > 0 and ai_hook_cnt < ai_hook_target and _comfy_reachable():
                summary[slug]["phase"] = f"wf7_ai_hook({ai_hook_cnt}/{ai_hook_target})"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [WF7 AI原创首镜补给] {slug} 当前 AI 首镜={ai_hook_cnt}/{ai_hook_target}，自动调用 4080 免费生产 +1 条入库 01_hook_pain...", flush=True)
                try:
                    subprocess.run(
                        [py, "-u", str(ROOT / "workflows/wf7_ai_hook_generator.py"), "--skus", slug, "--next-missing", "1", "--publish-to-bank"],
                        check=False,
                        timeout=480,
                    )
                except subprocess.TimeoutExpired:
                    print(f"  [WARN {slug}] WF7 单条首镜超时 (480s)，跳过继续混剪。", flush=True)

            # 3) Multi-Framework 500-Scale Capacity Gate (12-16 frameworks x 30 voices x 8 caption themes x self-feeding sources!)
            opening_cnt, distinct_srcs = _diversity_stats(sku_dir)
            if distinct_srcs >= 28 or core_clips >= 32:
                safe_cap = target_per_sku
            else:
                safe_cap = min(target_per_sku, max(opening_cnt * 12, distinct_srcs * 16, 40))
            pending_cnt = _count_pending(sku_dir)
            r_mix_ok = True
            if approved_total + pending_cnt >= safe_cap and distinct_srcs < 10:
                summary[slug]["phase"] = f"need_fresh_sources({distinct_srcs}src/{opening_cnt}op)"
                summary[slug]["core_clips"] = core_clips
                print(
                    f"  [防雷同硬熔断 {slug}] 独立源片仅 {distinct_srcs} 条 / 可开场净镜头 {opening_cnt} 个 -> 安全不撞脸上限={safe_cap} 条"
                    f"（已有过审 {approved_total} + 待审 {pending_cnt}），停止继续重复混剪！请导入新 FastMoss 链接扩池。",
                    flush=True,
                )
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                # Still audit any existing pending clips if pending > 0
                if pending_cnt == 0:
                    continue
            elif pending_cnt >= 20:
                print(f"  [背压保护 {slug}] 已有 {pending_cnt} 条待审成片积压（可能 Gemini API 达到月限额），跳过混剪直接尝试审片...", flush=True)
            else:
                need = min(batch_render, max(1, safe_cap - approved_total - pending_cnt))
                summary[slug]["phase"] = f"rendering_{need}"
                summary[slug]["core_clips"] = core_clips
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [4080 混剪] 渲染 {need} 条防重越南语成片 ({slug} | 源片={distinct_srcs} / 开场池={opening_cnt} / 安全上限={safe_cap})...", flush=True)
                r_mix_rc = _run_child(
                    [py, "-u", str(ROOT / "engine/02_mix_and_render.py"), "--sku-dir", str(sku_dir), "--count", str(need)],
                    timeout=max(1200, need * 150),
                )
                r_mix_ok = (r_mix_rc in (0, 124))

            # 4) Mandatory AI Output Auditor Gate (--only-pending --workers 4 to save API & double speed)
            if r_mix_ok:
                summary[slug]["phase"] = "ai_auditing"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [AI 审片官] 仅审新片 + 自动隔离坏切片 ({slug})...", flush=True)
                _run_child(
                    [py, "-u", str(ROOT / "engine/07_output_auditor_agent.py"), "--sku-dir", str(sku_dir), "--only-pending", "--workers", "4"],
                    timeout=480,
                )

            approved_after_local = _count_approved(sku_dir)
            approved_after_total = _count_approved_total(sku_dir)
            queued_new = _sync_publish_queue(slug, sku_dir, approved_after_local)
            summary[slug] = {
                "approved": approved_after_total,
                "core_clips": core_clips,
                "target": target_per_sku,
                "phase": "done" if approved_after_total >= target_per_sku else "cycling",
            }
            did_work = True
            print(f"  [DONE {slug}] 本轮结束 -> 累计过审={approved_after_total}/{target_per_sku} | 新入待传队列={queued_new} 条", flush=True)
            if auto_upload and queued_new > 0:
                summary[slug]["phase"] = "wf5_uploading"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [WF5 自动零弹窗直传] 触发 wf5_auto_creative_uploader.py ({slug})...", flush=True)
                try:
                    subprocess.run(
                        [py, "-u", str(ROOT / "workflows/wf5_auto_creative_uploader.py"), "--skus", slug, "--include-razor", "--login-wait", "15", "--max-per-sku", "20"],
                        check=False,
                        timeout=900,
                    )
                except subprocess.TimeoutExpired:
                    print(f"  [WARN {slug}] WF5 上传单轮达 900s 上限，剩余视频下轮自动续传。", flush=True)
            _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})

        if not loop_forever:
            _save_state({"pid": pid, "cycle": cycle, "active_sku": "idle" if not did_work else "rotating", "mode": "once", "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
            break

        if did_work:
            _save_state({"pid": pid, "cycle": cycle, "active_sku": "rotating", "mode": "active", "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
            print(f"\n[Cycle #{cycle} 结束] 本轮有新产出，休眠 {sleep_s}s 后进入下一轮...", flush=True)
            time.sleep(sleep_s)
        else:
            # Event-Driven Smart Idle: ZERO log spam! Watch urls.txt / shot_bank / ai_hooks every 30s and wake instantly on change!
            base_fp = _workspace_fingerprint(skus, target_per_sku)
            _save_state({"pid": pid, "cycle": cycle, "active_sku": "smart_idle", "mode": "event_watch", "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
            print(
                f"\n[Cycle #{cycle} -> 💤 智能待命] 所有品均已达标或触发防雷同熔断，进入「事件监听零空转」模式"
                f"（每 30s 静默检测 urls.txt / shot_bank / AI首镜变动，无变动不再刷屏，有新素材秒级唤醒）...",
                flush=True,
            )
            last_hb = time.time()
            while True:
                time.sleep(30)
                cur_fp = _workspace_fingerprint(skus, target_per_sku)
                if cur_fp != base_fp:
                    print(f"\n[⚡ 事件唤醒 {time.strftime('%H:%M:%S')}] 检测到素材库 / urls.txt / 队列发生变动，立即唤醒进入下一轮生产！", flush=True)
                    break
                if time.time() - last_hb >= 900:
                    # Silent state heartbeat every 15 min (no noisy console log spam)
                    last_hb = time.time()
                    _save_state({"pid": pid, "cycle": cycle, "active_sku": "smart_idle", "mode": "event_watch", "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})


def main():
    ap = argparse.ArgumentParser(description="Workflow 4: 24/7 Self-Feeding Video Factory Daemon")
    ap.add_argument("--skus", default=",".join(DEFAULT_ACTIVE_SKUS), help="Comma-separated SKU folder names under products/")
    ap.add_argument("--target-per-sku", type=int, default=80)
    ap.add_argument("--batch-render", type=int, default=10)
    ap.add_argument("--min-clips", type=int, default=12)
    ap.add_argument("--once", action="store_true", help="Run 1 full cycle and exit")
    ap.add_argument("--sleep", type=int, default=60)
    ap.add_argument("--ai-hook-target", type=int, default=5, help="Auto-refill WF7 AI original hooks per SKU when ComfyUI :8188 is online (0=off)")
    ap.add_argument("--no-auto-upload", action="store_true", help="Disable automatic WF5 Creative Assets upload after audit")
    args = ap.parse_args()
    skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    run_cycle(
        skus,
        target_per_sku=args.target_per_sku,
        batch_render=args.batch_render,
        min_clips=args.min_clips,
        loop_forever=not args.once,
        sleep_s=args.sleep,
        auto_upload=not args.no_auto_upload,
        ai_hook_target=args.ai_hook_target,
    )


if __name__ == "__main__":
    main()
