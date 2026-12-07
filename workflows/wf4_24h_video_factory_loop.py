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
PRODUCTS_DIR = ROOT / "products"
QUEUE_PATH = ROOT / "config/gmvmax_publish_queue.json"
STATE_PATH = ROOT / "config/wf4_factory_loop_state.json"

DEFAULT_ACTIVE_SKUS = [
    "dishcloth_zero_vn",
    "oval_face_sponge_vn",
    "laptop_stand_mini_vn",
    "eyebrow_razor_fulltest",
]


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def _count_approved(sku_dir: Path) -> list[str]:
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
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_PATH)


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
            proc.kill()
            raise subprocess.TimeoutExpired(cmd, timeout)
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
                ap = _count_approved(sd)
                summary[s] = {
                    "approved": len(ap),
                    "core_clips": cl["02_action_demo"] + cl["03_proof_result"] + cl["04_product_closeup"],
                    "target": target_per_sku,
                    "phase": "queued",
                }

        for slug in skus:
            sku_dir = PRODUCTS_DIR / slug
            if not (sku_dir / "product_profile.json").exists():
                continue

            approved = _count_approved(sku_dir)
            clips = _count_clean_clips(sku_dir)
            core_clips = clips["02_action_demo"] + clips["03_proof_result"] + clips["04_product_closeup"]
            summary[slug] = {"approved": len(approved), "core_clips": core_clips, "target": target_per_sku, "phase": "checking"}

            if len(approved) >= target_per_sku:
                _sync_publish_queue(slug, sku_dir, approved)
                summary[slug]["phase"] = "done"
                print(f"[Cycle #{cycle} | {slug}] ✅ 已达标 ({len(approved)}/{target_per_sku} 条过审)，切至下一品。", flush=True)
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                continue

            print(f"\n[Cycle #{cycle} | {slug}] 过审={len(approved)}/{target_per_sku} | 核心净镜头={core_clips} | 启动采剪审闭环...", flush=True)

            # 1) Ensure 8 Vietnamese packshots exist
            if clips["05_ending_packshot"] == 0 and (sku_dir / "product_identity.png").exists():
                summary[slug]["phase"] = "packshots"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                subprocess.run([py, "-u", str(ROOT / "engine/01_ingest_and_cut.py"), "--sku-dir", str(sku_dir)], check=False)

            # 2) Auto-harvest (imports urls.txt + multi-region YouTube Shorts) & AI smart slice
            has_new_urls = _has_pending_urls(sku_dir)
            if core_clips < min_clips or has_new_urls:
                summary[slug]["phase"] = "harvesting"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [自动采源+导链] 运行 00_fetch_sources.py ({slug})...", flush=True)
                try:
                    _run_child(
                        [py, "-u", str(ROOT / "engine/00_fetch_sources.py"), "--sku-dir", str(sku_dir), "--per-query", "8", "--max-total", "14", "--workers", "4"],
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

            # 3) Hard Diversity Circuit Breaker: NEVER churn out repetitive/same-thumbnail videos from a small shot_bank!
            opening_cnt, distinct_srcs = _diversity_stats(sku_dir)
            safe_cap = min(target_per_sku, opening_cnt * 2, max(8, distinct_srcs * 4))
            pending_cnt = _count_pending(sku_dir)
            r_mix_ok = True
            if len(approved) + pending_cnt >= safe_cap and distinct_srcs < 20:
                summary[slug]["phase"] = f"need_fresh_sources({distinct_srcs}src/{opening_cnt}op)"
                summary[slug]["core_clips"] = core_clips
                print(
                    f"  [防雷同硬熔断 {slug}] 独立源片仅 {distinct_srcs} 条 / 可开场净镜头 {opening_cnt} 个 -> 安全不撞脸上限={safe_cap} 条"
                    f"（已有过审 {len(approved)} + 待审 {pending_cnt}），停止继续重复混剪！请导入新 FastMoss 链接扩池。",
                    flush=True,
                )
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                # Still audit any existing pending clips if pending > 0
                if pending_cnt == 0:
                    continue
            elif pending_cnt >= 20:
                print(f"  [背压保护 {slug}] 已有 {pending_cnt} 条待审成片积压（可能 Gemini API 达到月限额），跳过混剪直接尝试审片...", flush=True)
            else:
                need = min(batch_render, max(1, safe_cap - len(approved) - pending_cnt))
                summary[slug]["phase"] = f"rendering_{need}"
                summary[slug]["core_clips"] = core_clips
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [4080 混剪] 渲染 {need} 条防重越南语成片 ({slug} | 源片={distinct_srcs} / 开场池={opening_cnt} / 安全上限={safe_cap})...", flush=True)
                r_mix_rc = _run_child(
                    [py, "-u", str(ROOT / "engine/02_mix_and_render.py"), "--sku-dir", str(sku_dir), "--count", str(need)],
                    timeout=600,
                )
                r_mix_ok = (r_mix_rc == 0)

            # 4) Mandatory AI Output Auditor Gate (--only-pending --workers 4 to save API & double speed)
            if r_mix_ok:
                summary[slug]["phase"] = "ai_auditing"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [AI 审片官] 仅审新片 + 自动隔离坏切片 ({slug})...", flush=True)
                _run_child(
                    [py, "-u", str(ROOT / "engine/07_output_auditor_agent.py"), "--sku-dir", str(sku_dir), "--only-pending", "--workers", "4"],
                    timeout=480,
                )

            approved_after = _count_approved(sku_dir)
            queued_new = _sync_publish_queue(slug, sku_dir, approved_after)
            summary[slug] = {
                "approved": len(approved_after),
                "core_clips": core_clips,
                "target": target_per_sku,
                "phase": "done" if len(approved_after) >= target_per_sku else "cycling",
            }
            did_work = True
            print(f"  [DONE {slug}] 本轮结束 -> 累计过审={len(approved_after)}/{target_per_sku} | 新入待传队列={queued_new} 条", flush=True)
            if auto_upload and queued_new > 0:
                summary[slug]["phase"] = "wf5_uploading"
                _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
                print(f"  [WF5 自动零弹窗直传] 触发 wf5_auto_creative_uploader.py ({slug})...", flush=True)
                try:
                    subprocess.run(
                        [py, "-u", str(ROOT / "workflows/wf5_auto_creative_uploader.py"), "--skus", slug, "--login-wait", "15", "--max-per-sku", "15"],
                        check=False,
                        timeout=900,
                    )
                except subprocess.TimeoutExpired:
                    print(f"  [WARN {slug}] WF5 上传单轮达 900s 上限，剩余视频下轮自动续传。", flush=True)
            _save_state({"pid": pid, "cycle": cycle, "active_sku": slug, "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})

        _save_state({"pid": pid, "cycle": cycle, "active_sku": "idle" if not did_work else "rotating", "queue_pending": _count_queue_pending(), "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "skus": summary})
        if not loop_forever:
            break
        wait_sec = sleep_s if did_work else max(sleep_s, 300)
        print(f"\n[Cycle #{cycle} 结束] 休眠 {wait_sec}s 后进入下一轮 24h 自动循环...", flush=True)
        time.sleep(wait_sec)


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
