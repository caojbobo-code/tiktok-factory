#!/usr/bin/env python3
"""
Step 2 — Apply Visual Reviewer Agent's Intake Verdicts (NO local 4080!).
Reads `intake_audit_verdicts.json` produced by the Multimodal Visual Agent:
  - PASS   -> moves/copies raw video into `02_verified_raw/{sku}/`
  - REJECT -> moves raw video into `99_rejected/{sku}/intake/`
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import shutil
from pathlib import Path

from config import ensure_vault_dirs, load_truth


def apply_verdicts(sku: str, verdicts_path: Path) -> dict:
    load_truth(sku)
    dirs = ensure_vault_dirs(sku)
    inbox = dirs["inbox"]
    verified = dirs["verified"]
    rejected = dirs["rejected"] / "intake"
    rejected.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((inbox / "inbox_manifest.json").read_text(encoding="utf-8"))
    verdicts_raw = json.loads(verdicts_path.read_text(encoding="utf-8"))
    verdicts = verdicts_raw.get("verdicts", verdicts_raw)

    by_id = {it["id"]: it for it in manifest.get("items", [])}
    passed_list = []
    rejected_list = []
    missing_list = []

    for vid_id, it in by_id.items():
        v = verdicts.get(vid_id)
        if not v:
            missing_list.append(vid_id)
            continue
        decision = str(v.get("verdict") or "").upper().strip()
        reason = str(v.get("reason") or "").strip()
        quality = str(v.get("quality") or "A").upper().strip()
        src = Path(it["inbox_path"])
        if not src.exists():
            continue

        record = {
            "id": vid_id,
            "filename": it["filename"],
            "source_name": it.get("source_name", ""),
            "duration": it.get("duration", 0),
            "width": it.get("width", 0),
            "height": it.get("height", 0),
            "verdict": decision,
            "quality": quality,
            "reason": reason,
            "reviewed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "reviewer": "multimodal_visual_agent",
        }
        if decision == "PASS":
            dst = verified / src.name
            shutil.copy2(src, dst)
            record["verified_path"] = str(dst)
            passed_list.append(record)
        else:
            dst = rejected / src.name
            shutil.copy2(src, dst)
            record["rejected_path"] = str(dst)
            rejected_list.append(record)

    summary = {
        "sku": sku,
        "reviewed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "reviewer": "multimodal_visual_agent",
        "total_in_manifest": len(by_id),
        "passed_count": len(passed_list),
        "rejected_count": len(rejected_list),
        "unreviewed_count": len(missing_list),
        "passed": passed_list,
        "rejected": rejected_list,
    }
    out_ledger = verified / "verified_manifest.json"
    out_ledger.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Step 2 OK] {sku}: PASS={len(passed_list)} | REJECT={len(rejected_list)} | Unreviewed={len(missing_list)}")
    print(f"  Verified ledger: {out_ledger}")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 2: Apply Visual Agent intake audit verdicts")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--verdicts", required=True, help="Path to intake_audit_verdicts.json")
    args = ap.parse_args()
    apply_verdicts(args.sku, Path(args.verdicts))


if __name__ == "__main__":
    main()
