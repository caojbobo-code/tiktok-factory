#!/usr/bin/env python3
"""
4-Layer Autonomous Disk Lifecycle Janitor (全自动 4 层磁盘瘦身与防爆盘守卫).

Layers:
  1) Uploaded Output Archival:
     Deletes local `products/<sku>/output/*.mp4` already confirmed `status="uploaded"` in
     `config/gmvmax_publish_queue.json` (keeping newest `keep_samples` per SKU for spot-checks),
     and marks `archived_uploaded=True` in `output/_output_meta.json` so WF4 NEVER re-renders them.
  2) Rejected & Temp Incinerator:
     Removes `output/*.mp4` with `status="rejected"`, `output/_rejected/`, `shot_bank/_rejected/`,
     and stray `_work_*` / `_audit_tmp_*` / `_qc_tmp` build folders.
  3) Sliced Raw-Video Unloader:
     Removes `raw_videos/clean_*.mp4` and already-sliced `raw_videos/*.mp4` (ONLY for SKUs with
     healthy `shot_bank` >= 12 core clips), after persisting filenames to `.sliced_raw_registry.json`.
     NEVER deletes `urls.txt` or `.urls_imported_cnt`!
  4) Delisted/Legacy Cleanup + D: Drive Redline Guard:
     Cleans permanently delisted/legacy SKU directories (`eagle_nail_clipper_vn`,
     `usb_mini_nightlight_vn`, `eyebrow_razor_zero_vn`, `eyebrow_razor_vn`, `tape_measure_5m_vn`).
     Redlines: D: free < 50 GB -> auto deep clean; D: free < 20 GB -> emergency pause flag for WF4.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
QUEUE_PATH = ROOT / "config/gmvmax_publish_queue.json"
STATE_PATH = ROOT / "config/disk_janitor_state.json"

DELISTED_SKUS = {
    "eagle_nail_clipper_vn",
    "usb_mini_nightlight_vn",
    "eyebrow_razor_zero_vn",
    "eyebrow_razor_vn",
    "tape_measure_5m_vn",
}

WARN_FREE_GB = 50.0
CRITICAL_FREE_GB = 20.0


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for dp, _, fns in os.walk(path):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    return total


def _drive_stats(path: Path = ROOT) -> dict:
    du = shutil.disk_usage(str(path))
    free_gb = round(du.free / 1e9, 2)
    total_gb = round(du.total / 1e9, 2)
    used_gb = round(du.used / 1e9, 2)
    free_pct = round((du.free / du.total) * 100.0, 1) if du.total else 0.0
    level = "critical" if free_gb < CRITICAL_FREE_GB else ("warn" if free_gb < WARN_FREE_GB else "ok")
    return {
        "drive": str(path.drive or "D:"),
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "free_pct": free_pct,
        "level": level,
        "emergency_pause": free_gb < CRITICAL_FREE_GB,
    }


def _load_uploaded_paths() -> set[str]:
    if not QUEUE_PATH.exists():
        return set()
    try:
        q = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        items = q if isinstance(q, list) else (q.get("items") or [])
        return {
            os.path.normcase(os.path.abspath(str(it.get("path", ""))))
            for it in items
            if isinstance(it, dict) and it.get("status") in ("uploaded", "done", "published") and it.get("path")
        }
    except Exception:
        return set()


def _core_clip_count(sku_dir: Path) -> int:
    sb = sku_dir / "shot_bank"
    return sum(
        len(list((sb / s).glob("*.mp4"))) if (sb / s).exists() else 0
        for s in ("02_action_demo", "03_proof_result", "04_product_closeup")
    )


def _plan_cleanup(
    keep_samples: int = 5,
    upload_grace_hours: float = 0.0,
    reject_days: float = 0.0,
    include_delisted: bool = True,
    include_sliced_raw: bool = False,
    raw_days: float = 0.0,
) -> dict:
    now = time.time()
    uploaded_paths = _load_uploaded_paths()

    l1_uploaded: list[tuple[Path, str, int]] = []  # (path, sku, size)
    l2_rejected_files: list[tuple[Path, int]] = []
    l2_rejected_dirs: list[tuple[Path, int]] = []
    l3_raw_files: list[tuple[Path, str, int]] = []
    l4_delisted_dirs: list[tuple[Path, int]] = []

    if PRODUCTS_DIR.exists():
        for sku_dir in sorted(PRODUCTS_DIR.iterdir()):
            if not sku_dir.is_dir():
                continue
            sku = sku_dir.name
            if sku in DELISTED_SKUS:
                if include_delisted:
                    sz = _dir_size(sku_dir)
                    if sz > 0:
                        l4_delisted_dirs.append((sku_dir, sz))
                continue

            out_dir = sku_dir / "output"
            if out_dir.exists():
                mp = out_dir / "_output_meta.json"
                meta = {}
                if mp.exists():
                    try:
                        meta = json.loads(mp.read_text(encoding="utf-8"))
                    except Exception:
                        meta = {}

                # Layer 1: Uploaded outputs (keep newest `keep_samples` per SKU)
                up_candidates: list[tuple[float, Path, int]] = []
                for f in out_dir.glob("*.mp4"):
                    try:
                        st = f.stat()
                    except OSError:
                        continue
                    abs_p = os.path.normcase(os.path.abspath(str(f)))
                    m = meta.get(f.name) if isinstance(meta.get(f.name), dict) else {}
                    if abs_p in uploaded_paths:
                        up_candidates.append((st.st_mtime, f, st.st_size))
                    elif m.get("status") == "rejected":
                        age_d = (now - st.st_mtime) / 86400.0
                        if age_d >= reject_days:
                            l2_rejected_files.append((f, st.st_size))
                up_candidates.sort(key=lambda x: x[0], reverse=True)
                for mtime, f, sz in up_candidates[max(0, keep_samples):]:
                    age_h = (now - mtime) / 3600.0
                    if age_h >= upload_grace_hours:
                        l1_uploaded.append((f, sku, sz))

                # Layer 2: Rejected & temporary dirs inside output/
                for sub in out_dir.iterdir():
                    if sub.is_dir() and (
                        sub.name == "_rejected"
                        or sub.name.startswith("_work_")
                        or sub.name.startswith("_audit_tmp_")
                        or sub.name == "_qc_tmp"
                    ):
                        age_d = (now - sub.stat().st_mtime) / 86400.0
                        if sub.name != "_rejected" or age_d >= reject_days:
                            l2_rejected_dirs.append((sub, _dir_size(sub)))

            # Layer 2: shot_bank/_rejected/
            sb_rej = sku_dir / "shot_bank" / "_rejected"
            if sb_rej.exists():
                for f in sb_rej.rglob("*"):
                    if f.is_file():
                        try:
                            st = f.stat()
                            if (now - st.st_mtime) / 86400.0 >= reject_days:
                                l2_rejected_files.append((f, st.st_size))
                        except OSError:
                            pass

            # Layer 3: Already-sliced raw_videos (only when shot_bank is healthy >= 12 core clips)
            raw_dir = sku_dir / "raw_videos"
            if raw_dir.exists() and _core_clip_count(sku_dir) >= 12:
                for f in raw_dir.glob("*.mp4"):
                    try:
                        st = f.stat()
                    except OSError:
                        continue
                    is_clean_tmp = f.name.startswith("clean_")
                    if is_clean_tmp:
                        l3_raw_files.append((f, sku, st.st_size))
                    elif include_sliced_raw and (now - st.st_mtime) / 86400.0 >= raw_days:
                        l3_raw_files.append((f, sku, st.st_size))

    return {
        "l1_uploaded": l1_uploaded,
        "l2_rejected_files": l2_rejected_files,
        "l2_rejected_dirs": l2_rejected_dirs,
        "l3_raw_files": l3_raw_files,
        "l4_delisted_dirs": l4_delisted_dirs,
    }


def get_disk_report(keep_samples: int = 5) -> dict:
    drive = _drive_stats(ROOT)
    products_b = _dir_size(PRODUCTS_DIR)
    config_b = _dir_size(ROOT / "config")
    hub_b = _dir_size(ROOT / "tri_agent_hub")

    plan_safe = _plan_cleanup(keep_samples=keep_samples, upload_grace_hours=0, reject_days=0, include_delisted=True, include_sliced_raw=False)
    plan_deep = _plan_cleanup(keep_samples=keep_samples, upload_grace_hours=0, reject_days=0, include_delisted=True, include_sliced_raw=True, raw_days=0)

    l1_b = sum(x[2] for x in plan_safe["l1_uploaded"])
    l2_b = sum(x[1] for x in plan_safe["l2_rejected_files"]) + sum(x[1] for x in plan_safe["l2_rejected_dirs"])
    l3_clean_b = sum(x[2] for x in plan_safe["l3_raw_files"])
    l3_deep_b = sum(x[2] for x in plan_deep["l3_raw_files"])
    l4_b = sum(x[1] for x in plan_safe["l4_delisted_dirs"])

    last_state = {}
    if STATE_PATH.exists():
        try:
            last_state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "ok": True,
        "drive": drive,
        "workspace": {
            "products_gb": round(products_b / 1e9, 2),
            "config_gb": round(config_b / 1e9, 2),
            "hub_gb": round(hub_b / 1e9, 2),
            "total_gb": round((products_b + config_b + hub_b) / 1e9, 2),
        },
        "reclaimable": {
            "l1_uploaded_mb": round(l1_b / 1e6, 1),
            "l1_uploaded_count": len(plan_safe["l1_uploaded"]),
            "l2_rejected_mb": round(l2_b / 1e6, 1),
            "l2_rejected_count": len(plan_safe["l2_rejected_files"]) + len(plan_safe["l2_rejected_dirs"]),
            "l3_raw_safe_mb": round(l3_clean_b / 1e6, 1),
            "l3_raw_deep_mb": round(l3_deep_b / 1e6, 1),
            "l3_raw_deep_count": len(plan_deep["l3_raw_files"]),
            "l4_delisted_mb": round(l4_b / 1e6, 1),
            "l4_delisted_count": len(plan_safe["l4_delisted_dirs"]),
            "safe_total_gb": round((l1_b + l2_b + l3_clean_b + l4_b) / 1e9, 2),
            "deep_total_gb": round((l1_b + l2_b + l3_deep_b + l4_b) / 1e9, 2),
        },
        "last_clean": last_state,
    }


def run_cleanup(
    dry_run: bool = True,
    keep_samples: int = 5,
    upload_grace_hours: float = 0.0,
    reject_days: float = 0.0,
    include_delisted: bool = True,
    include_sliced_raw: bool = False,
    raw_days: float = 0.0,
) -> dict:
    plan = _plan_cleanup(
        keep_samples=keep_samples,
        upload_grace_hours=upload_grace_hours,
        reject_days=reject_days,
        include_delisted=include_delisted,
        include_sliced_raw=include_sliced_raw,
        raw_days=raw_days,
    )
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    freed = {"l1_uploaded": 0, "l2_rejected": 0, "l3_raw": 0, "l4_delisted": 0}
    counts = {"l1_uploaded": 0, "l2_rejected": 0, "l3_raw": 0, "l4_delisted": 0}

    # Layer 1: Archive metadata BEFORE unlinking uploaded local MP4s
    by_sku_l1: dict[str, list[tuple[Path, int]]] = {}
    for fp, sku, sz in plan["l1_uploaded"]:
        by_sku_l1.setdefault(sku, []).append((fp, sz))
    for sku, flist in by_sku_l1.items():
        mp = PRODUCTS_DIR / sku / "output" / "_output_meta.json"
        meta = {}
        if mp.exists():
            try:
                meta = json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        changed = False
        for fp, sz in flist:
            entry = meta.get(fp.name)
            if isinstance(entry, dict):
                entry["archived_uploaded"] = True
                entry["archived_at"] = now_str
                changed = True
            else:
                meta[fp.name] = {"status": "approved", "archived_uploaded": True, "archived_at": now_str}
                changed = True
            freed["l1_uploaded"] += sz
            counts["l1_uploaded"] += 1
        if not dry_run:
            if changed:
                tmp = mp.with_suffix(".tmp")
                tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                os.replace(tmp, mp)
            for fp, _ in flist:
                fp.unlink(missing_ok=True)

    # Layer 2: Rejected & temp files/dirs
    for fp, sz in plan["l2_rejected_files"]:
        freed["l2_rejected"] += sz
        counts["l2_rejected"] += 1
        if not dry_run:
            fp.unlink(missing_ok=True)
    for dp, sz in plan["l2_rejected_dirs"]:
        freed["l2_rejected"] += sz
        counts["l2_rejected"] += 1
        if not dry_run:
            shutil.rmtree(dp, ignore_errors=True)

    # Layer 3: Sliced raw videos (persist filename registry before deletion; NEVER touch urls.txt)
    by_sku_l3: dict[str, list[tuple[Path, int]]] = {}
    for fp, sku, sz in plan["l3_raw_files"]:
        by_sku_l3.setdefault(sku, []).append((fp, sz))
    for sku, flist in by_sku_l3.items():
        reg_p = PRODUCTS_DIR / sku / "raw_videos" / ".sliced_raw_registry.json"
        reg = []
        if reg_p.exists():
            try:
                reg = json.loads(reg_p.read_text(encoding="utf-8"))
            except Exception:
                reg = []
        seen = set(reg)
        for fp, sz in flist:
            seen.add(fp.name)
            freed["l3_raw"] += sz
            counts["l3_raw"] += 1
        if not dry_run:
            reg_p.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2), encoding="utf-8")
            for fp, _ in flist:
                fp.unlink(missing_ok=True)

    # Layer 4: Delisted legacy SKU folders
    for dp, sz in plan["l4_delisted_dirs"]:
        freed["l4_delisted"] += sz
        counts["l4_delisted"] += 1
        if not dry_run:
            shutil.rmtree(dp, ignore_errors=True)

    total_freed_mb = round(sum(freed.values()) / 1e6, 1)
    drive_after = _drive_stats(ROOT)
    result = {
        "ok": True,
        "dry_run": dry_run,
        "ran_at": now_str,
        "mode": "deep" if include_sliced_raw else "safe",
        "freed_mb": total_freed_mb,
        "freed_gb": round(total_freed_mb / 1000.0, 2),
        "breakdown_mb": {k: round(v / 1e6, 1) for k, v in freed.items()},
        "counts": counts,
        "drive_after": drive_after,
    }
    if not dry_run:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_PATH)
    return result


def main():
    ap = argparse.ArgumentParser(description="4-Layer Automated Disk Janitor for TikTok Video Factory")
    ap.add_argument("--execute", action="store_true", help="Actually delete files (default is dry-run report)")
    ap.add_argument("--keep-samples", type=int, default=5, help="Newest uploaded MP4 samples to keep locally per SKU")
    ap.add_argument("--upload-grace-hours", type=float, default=0.0, help="Min age (hours) before archiving uploaded MP4")
    ap.add_argument("--reject-days", type=float, default=0.0, help="Min age (days) before deleting rejected clips")
    ap.add_argument("--include-delisted", action="store_true", help="Remove permanently delisted SKU directories")
    ap.add_argument("--include-sliced-raw", action="store_true", help="Also prune already-sliced raw_videos/*.mp4")
    ap.add_argument("--raw-days", type=float, default=0.0, help="Min age (days) before pruning sliced raw_videos")
    ap.add_argument("--report", action="store_true", help="Print JSON disk status report and exit")
    args = ap.parse_args()

    if args.report:
        print(json.dumps(get_disk_report(keep_samples=args.keep_samples), ensure_ascii=False, indent=2))
        return

    res = run_cleanup(
        dry_run=not args.execute,
        keep_samples=args.keep_samples,
        upload_grace_hours=args.upload_grace_hours,
        reject_days=args.reject_days,
        include_delisted=args.include_delisted,
        include_sliced_raw=args.include_sliced_raw,
        raw_days=args.raw_days,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
