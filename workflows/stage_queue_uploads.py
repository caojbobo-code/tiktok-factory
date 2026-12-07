#!/usr/bin/env python3
"""
Reusable helper for Decision 2 (4-hour auto-upload to TikTok Shop `创意作品`):
- Scans all active SKUs' `output/_output_meta.json` for `status == 'approved'`
- Deduplicates against `config/gmvmax_publish_queue.json` (and known already-uploaded prefixes)
- Copies up to `--limit` brand-new `ready_to_upload` MP4s into `<uploads_dir>` with clean short ASCII names
- Supports `--mark-uploaded <short1,short2,...>` after browser upload succeeds!
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import time

ROOT = Path(__file__).resolve().parent.parent
QUEUE_PATH = ROOT / "config/gmvmax_publish_queue.json"
ACTIVE_SKUS = [
    "laptop_stand_mini_vn",
    "eagle_nail_clipper_vn",
    "usb_mini_nightlight_vn",
    "oval_face_sponge_vn",
    "dishcloth_zero_vn",
    "eyebrow_razor_fulltest",
]
LEGACY_UPLOADED_PREFIXES = (
    "oval_face_sponge_vn_v0007_",
    "oval_face_sponge_vn_v0012_",
    "oval_face_sponge_vn_v0014_",
    "oval_face_sponge_vn_v0016_",
    "oval_face_sponge_vn_v0020_",
    "oval_face_sponge_vn_v0021_",
    "dishcloth_zero_vn_v0025_",
    "dishcloth_zero_vn_v0027_",
    "dishcloth_zero_vn_v0028_",
    "dishcloth_zero_vn_v0030_",
)


def _load_queue() -> dict:
    if not QUEUE_PATH.exists():
        return {"items": []}
    try:
        q = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        return {"items": q} if isinstance(q, list) else q
    except Exception:
        return {"items": []}


def _save_queue(q: dict):
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = QUEUE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, QUEUE_PATH)


def _short_name(sku: str, filename: str) -> str:
    tag = sku.split("_")[0][:8]
    m = re.search(r"_v(\d+)", filename)
    ver = m.group(1) if m else filename[:8]
    return f"{tag}_v{ver}.mp4"


def sync_and_stage(uploads_dir: Path, limit: int = 20, skip_razor: bool = True) -> list[dict]:
    q = _load_queue()
    items = q.setdefault("items", [])
    existing_paths = {it.get("path") for it in items if isinstance(it, dict)}

    for sku in ACTIVE_SKUS:
        mp = ROOT / "products" / sku / "output" / "_output_meta.json"
        if not mp.exists():
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for fn, v in sorted(meta.items()):
            if isinstance(v, dict) and v.get("status") == "approved":
                fp = str((ROOT / "products" / sku / "output" / fn).resolve())
                if Path(fp).exists() and fp not in existing_paths:
                    items.append({
                        "sku": sku,
                        "file": fn,
                        "short": _short_name(sku, fn),
                        "path": fp,
                        "status": "ready_to_upload",
                        "added_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    })
                    existing_paths.add(fp)

    uploads_dir.mkdir(parents=True, exist_ok=True)
    staged: list[dict] = []
    for it in items:
        fn = it.get("file", "")
        it["short"] = _short_name(it.get("sku", "vid"), fn)
        if any(fn.startswith(p) for p in LEGACY_UPLOADED_PREFIXES):
            it["status"] = "uploaded"
            continue
        if skip_razor and it.get("sku") == "eyebrow_razor_fulltest":
            continue
        if it.get("status") == "ready_to_upload" and Path(it["path"]).exists() and len(staged) < limit:
            dst = uploads_dir / it["short"]
            shutil.copy2(it["path"], dst)
            staged.append({"sku": it["sku"], "short": it["short"], "file": fn})

    _save_queue(q)
    return staged


def mark_uploaded(short_names: list[str]) -> int:
    q = _load_queue()
    targets = set(short_names)
    cnt = 0
    for it in q.get("items") or []:
        if it.get("short") in targets or it.get("file") in targets:
            it["status"] = "uploaded"
            it["uploaded_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            cnt += 1
    _save_queue(q)
    return cnt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uploads-dir", default="")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--include-razor", action="store_true")
    ap.add_argument("--mark-uploaded", default="", help="Comma-separated short names to mark uploaded")
    args = ap.parse_args()
    if args.mark_uploaded:
        names = [x.strip() for x in args.mark_uploaded.split(",") if x.strip()]
        n = mark_uploaded(names)
        print(f"MARKED_UPLOADED={n}")
        return
    if not args.uploads_dir:
        raise SystemExit("--uploads-dir required")
    staged = sync_and_stage(Path(args.uploads_dir), limit=args.limit, skip_razor=not args.include_razor)
    print(f"STAGED_NEW_COUNT={len(staged)}")
    for s in staged:
        print(json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    main()
