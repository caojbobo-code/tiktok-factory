#!/usr/bin/env python3
"""Parallel pipeline: Fetcher downloads while Slicer(+QA/Recolor) audits finished videos at the same time,
then Editor renders. Every output line is prefixed with [LANE:<agent>] so the Web UI lights up each AI employee."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

try:
    import sys as _sw_sys
    from pathlib import Path as _sw_Path
    _sw_wf = str(_sw_Path(__file__).resolve().parent.parent / 'workflows')
    if _sw_wf not in _sw_sys.path:
        _sw_sys.path.insert(0, _sw_wf)
    import silent_win  # noqa: F401
except Exception:
    pass
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engine"
PRINT_LOCK = threading.Lock()


def emit(lane: str, text: str):
    with PRINT_LOCK:
        print(f"[LANE:{lane}] {text}", flush=True)


def lane_of_line(default: str, line: str) -> str:
    if "改淡紫" in line:
        return "studio"
    if "[拦截]" in line:
        return "qa"
    return default


def stream(cmd: list[str], default_lane: str) -> subprocess.Popen:
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", env=env)

    def pump():
        assert proc.stdout is not None
        for ln in proc.stdout:
            ln = ln.rstrip("\r\n")
            if ln.strip():
                emit(lane_of_line(default_lane, ln), ln)

    t = threading.Thread(target=pump, daemon=True)
    t.start()
    proc._pump = t  # type: ignore[attr-defined]
    return proc


def vision_mode() -> str:
    try:
        return json.loads((ROOT / "config/ai_vision.json").read_text(encoding="utf-8")).get("mode", "rule")
    except Exception:
        return "rule"


def pending_videos(raw_dir: Path, manifest: Path) -> list[str]:
    done: set[str] = set()
    if manifest.exists():
        try:
            done = set(json.loads(manifest.read_text(encoding="utf-8")))
        except Exception:
            done = set()
    now = time.time()
    out = []
    for p in sorted(raw_dir.glob("*.mp4")):
        try:
            st = p.stat()
        except OSError:
            continue
        if p.name in done or st.st_size < 50_000 or now - st.st_mtime < 4:
            continue
        out.append(p.name)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--batch", type=int, default=4, help="slice once this many new videos are ready")
    ap.add_argument("--max-per-creator", type=int, default=0, help="cap videos per @creator in urls.txt")
    ap.add_argument("--render-count", type=int, default=0)
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    raw_dir = sku_dir / "raw_videos"
    py = sys.executable
    vlm = vision_mode() == "vlm"
    manifest = raw_dir / ("_ai_sliced_manifest.json" if vlm else "_sliced_manifest.json")
    slicer_cmd = (
        [py, str(ENGINE / "01d_ai_smart_slicer.py"), "--sku-dir", str(sku_dir), "--max-videos", "12"]
        if vlm else [py, str(ENGINE / "01_ingest_and_cut.py"), "--sku-dir", str(sku_dir)]
    )
    emit("autopilot", f"=== 并行流水线启动：采集官下载 ‖ 拆镜官({'AI视觉档' if vlm else '规则档'}) 边到边审 ‖ 质检/换装同步 → 混剪官 ===")

    fetch_cmd = [py, str(ENGINE / "00_fetch_sources.py"), "--sku-dir", str(sku_dir), "--max-total", "0"]
    if args.max_per_creator > 0:
        fetch_cmd += ["--max-per-creator", str(args.max_per_creator)]
    fetch = stream(fetch_cmd, "fetcher")

    stalls = 0
    last_wait_beat = 0.0
    while True:
        fetching = fetch.poll() is None
        pend = pending_videos(raw_dir, manifest)
        if pend and (len(pend) >= args.batch or not fetching):
            emit("slicer", f"检测到 {len(pend)} 条新原片已就绪，立即送审（采集仍在{'继续' if fetching else '已结束'}）")
            proc = stream(slicer_cmd, "slicer")
            proc.wait()
            proc._pump.join(timeout=5)  # type: ignore[attr-defined]
            after = pending_videos(raw_dir, manifest)
            if proc.returncode != 0 or len(after) >= len(pend):
                stalls += 1
                emit("slicer", f"本轮无进展/出错 (连续 {stalls}/3)，稍后重试")
                if stalls >= 3:
                    emit("slicer", "连续3轮无进展，停止自动拆镜（常见原因：API 限流/Key 无效/视频过短），请查看上方报错")
                    break
                time.sleep(15)
            else:
                stalls = 0
            continue
        if not fetching and not pend:
            break
        if time.time() - last_wait_beat > 10:
            last_wait_beat = time.time()
            emit("slicer", f"待命：等待新原片到达（已就绪待审 {len(pend)}/{args.batch}）")
        time.sleep(3)

    if fetch.poll() is None:
        fetch.terminate()
    fetch._pump.join(timeout=5)  # type: ignore[attr-defined]

    if args.render_count > 0:
        emit("editor", f"=== 混剪官开始出片 {args.render_count} 条 ===")
        r = stream([py, str(ENGINE / "02_mix_and_render.py"), "--sku-dir", str(sku_dir), "--count", str(args.render_count)], "editor")
        r.wait()
        r._pump.join(timeout=5)  # type: ignore[attr-defined]
    emit("autopilot", "=== 并行流水线全部完成 ===")


if __name__ == "__main__":
    main()
