#!/usr/bin/env python3
r"""
Video Factory V2 — Unified Shot Library Builder & 4-SKU Gap Report Generator
(`ORD_20261226_007` Step 2 ④ & ⑤).

Combines:
  - Multimodal Visual Agent H/C/D/R/K/S + structured tags (`shot_tags_v2.json`)
  - `shots_manifest.json` + `verified_manifest.json` (provenance: source_id, creator_id, sha256, duration)
  - `ShotUsageLedgerV2.merge_historical_ledgers()` (imports legacy `config/clip_usage_ledger.json` + V2 ledgers)

Outputs per SKU:
  - `E:\TK_Video_Factory_V2\03_clean_shots\{sku}\shot_library_v2.json` (unified SOP V1.1 schema)
  - `E:\TK_Video_Factory_V2\03_clean_shots\{sku}\shot_tags.json` (backward-compatible for Step 4)
  - `E:\TK_Video_Factory_V2\03_clean_shots\{sku}\shot_usage_ledger_v2.json` (V2 caps + legacy history)
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from auto_shot_scheduler_v2 import SKU_SHORT_CODE, compute_sku_gap, schedule_sku_batch
from config import DIR_SHOTS, DIR_VERIFIED, load_pipeline_rules, load_truth
from shot_usage_ledger_v2 import ShotUsageLedgerV2, now_utc7, sha256_file

UTC_PLUS_7 = timezone(timedelta(hours=7))


def _infer_creator_id(source_name: str, platform: str = "") -> str:
    """Extract stable creator/source handle identifier from provenance filename."""
    stem = Path(str(source_name or "")).stem
    stem = re.sub(r"^(?:V\d{2,4}_|P\d{2,4}_)+", "", stem)
    if not stem:
        return "unknown"
    return f"{platform}:{stem}" if platform and not stem.startswith(platform) else stem


def build_sku_shot_library(
    sku: str,
    visual_tags: dict[str, dict[str, Any]],
    *,
    reviewer_label: str = "multimodal_visual_agent_v2_6role",
    duplicate_source_vids: set[str] | None = None,
    shop: str = "B_shop",
) -> dict[str, Any]:
    rules = load_pipeline_rules()
    valid_roles = set(rules.get("roles") or ["H", "C", "D", "R", "K", "S"])
    code = SKU_SHORT_CODE.get(sku, sku[:6].upper())
    dup_srcs = set(duplicate_source_vids or set())

    shots_dir = DIR_SHOTS / sku
    manifest_p = shots_dir / "shots_manifest.json"
    ver_p = DIR_VERIFIED / sku / "verified_manifest.json"
    manifest = json.loads(manifest_p.read_text(encoding="utf-8-sig"))
    ver_by_id: dict[str, dict] = {}
    if ver_p.exists():
        vd = json.loads(ver_p.read_text(encoding="utf-8-sig"))
        for v in vd.get("passed") or []:
            ver_by_id[str(v["id"])] = v

    manifest_by_sid = {str(s["shot_id"]): s for s in manifest.get("shots") or []}
    # Also map master_clean shots (e.g. M_V054_01) if their MP4 exists on disk even if not in shots_manifest
    for sid in visual_tags:
        if sid not in manifest_by_sid:
            cand_mp4 = shots_dir / f"{sid}.mp4"
            if cand_mp4.exists():
                m = re.search(r"(V\d{2,4}|P\d{2,4})", sid)
                sv = m.group(1) if m else sid.split("_")[0]
                manifest_by_sid[sid] = {
                    "shot_id": sid,
                    "source_vid": sv,
                    "source_file": ver_by_id.get(sv, {}).get("filename", f"{sv}.mp4"),
                    "path": str(cand_mp4),
                    "duration": 4.4,
                }

    # Build unified shot records
    shots_out: list[dict[str, Any]] = []
    dropped_out: list[dict[str, Any]] = []
    seq_counter: dict[tuple[str, str], int] = {}

    for sid in sorted(visual_tags.keys()):
        tag = visual_tags[sid]
        mrec = manifest_by_sid.get(sid)
        if not mrec:
            continue
        mp4_p = Path(str(mrec["path"]))
        if not mp4_p.exists():
            continue

        src_vid = str(mrec.get("source_vid") or sid.split("_")[0])
        role = str(tag.get("role") or "DROP").upper()
        clean = bool(tag.get("clean_text_free", False))

        # Auto-drop visually duplicated source videos (e.g., #04 V025 == V022)
        if src_vid in dup_srcs:
            dropped_out.append({"shot_id": sid, "source_vid": src_vid, "reason": "visual_duplicate_source", "note": tag.get("note", "")})
            continue

        if role not in valid_roles or not clean:
            dropped_out.append({"shot_id": sid, "source_vid": src_vid, "reason": role if role not in valid_roles else "not_text_free", "note": tag.get("note", "")})
            continue

        vrec = ver_by_id.get(src_vid, {})
        src_name = str(vrec.get("source_name") or mrec.get("source_file") or f"{src_vid}.mp4")
        platform = str(vrec.get("platform") or mrec.get("platform") or "unknown")
        is_pain_only = bool(vrec.get("is_pain_hook_only") or mrec.get("is_pain_hook_only") or src_vid.startswith("P"))
        # Safety invariant: pain-hook-only sources may ONLY hold role H
        if is_pain_only and role != "H":
            dropped_out.append({"shot_id": sid, "source_vid": src_vid, "reason": f"pain_source_invalid_role_{role}", "note": tag.get("note", "")})
            continue

        dur = round(float(mrec.get("duration") or 3.5), 2)
        c4s = bool(mrec.get("continuous_4s", dur >= 4.0))
        sha = str(mrec.get("sha256") or "")
        if not sha:
            sha = sha256_file(mp4_p)

        seq_key = (role, src_vid)
        seq_counter[seq_key] = seq_counter.get(seq_key, 0) + 1
        sop_name = f"{code}_{role}_{src_vid}_{seq_counter[seq_key]:02d}"

        face_flag = bool(tag.get("face", False))
        person_id = str(tag.get("person_id") or ("none" if not face_flag else f"P_{src_vid}"))
        if not face_flag:
            person_id = "none"

        shots_out.append({
            "shot_id": sid,
            "sop_name": sop_name,
            "sku": sku,
            "role": role,
            "source_id": src_vid,
            "source_vid": src_vid,
            "source_file": src_name,
            "creator_id": _infer_creator_id(src_name, platform),
            "platform": platform,
            "is_self_shoot": False,
            "is_pain_hook_only": is_pain_only,
            "face": face_flag,
            "person_id": person_id,
            "scene": str(tag.get("scene") or "indoor"),
            "light": str(tag.get("light") or "bright_indoor"),
            "lighting_group": str(tag.get("light") or "bright_indoor"),
            "view": str(tag.get("view") or "hands_only"),
            "duration": dur,
            "continuous_4s": c4s,
            "is_multi_item": bool(tag.get("is_multi_item", False)),
            "clean_text_free": True,
            "score": int(tag.get("score", 8)),
            "note": str(tag.get("note") or ""),
            "path": str(mp4_p),
            "sha256": sha,
            "uses": 0,
            "last_used": "",
        })

    # Merge historical ledgers (legacy config/clip_usage_ledger.json + pre-existing V2 ledger + rendered JSONs)
    ledger = ShotUsageLedgerV2(sku, rules=rules)
    merge_meta = ledger.merge_historical_ledgers(shots_out, default_shop=shop)
    ledger.save()

    # Stamp merged uses & last_used directly onto shot_library_v2 records
    for s in shots_out:
        lrec = ledger.data["shots"].get(s["shot_id"]) or {}
        s["uses"] = int(lrec.get("effective_uses", 0))
        s["v2_uses"] = int(lrec.get("v2_uses", 0))
        s["legacy_uses"] = int(lrec.get("legacy_exact_uses", 0)) + int(lrec.get("legacy_lineage_uses", 0))
        s["last_used"] = str(lrec.get("last_used_at") or "")
        s["frameworks_used"] = list(lrec.get("frameworks_used") or [])
        s["shops_used"] = list(lrec.get("shops_used") or [])

    gap = compute_sku_gap(sku, shots_out, ledger, rules=rules, shop=shop)

    lib_payload = {
        "schema_version": "v2.1",
        "sku": sku,
        "batch_code": code,
        "reviewer": reviewer_label,
        "used_4080_vlm": False,
        "updated_at": now_utc7().strftime("%Y-%m-%d %H:%M:%S UTC+7"),
        "legacy_merge_meta": merge_meta,
        "summary": gap,
        "dropped_count": len(dropped_out),
        "shots": shots_out,
        "dropped": dropped_out,
    }
    lib_path = shots_dir / "shot_library_v2.json"
    lib_path.write_text(json.dumps(lib_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Also write backward-compatible `shot_tags.json` for step4_render_v2.py
    compat_tags = {
        "sku": sku,
        "reviewer": reviewer_label,
        "updated_at": lib_payload["updated_at"],
        "tags": {
            s["shot_id"]: {
                "sop_name": s["sop_name"],
                "role": s["role"],
                "source_id": s["source_id"],
                "creator_id": s["creator_id"],
                "face": s["face"],
                "person_id": s["person_id"],
                "scene": s["scene"],
                "light": s["light"],
                "lighting_group": s["light"],
                "view": s["view"],
                "continuous_4s": s["continuous_4s"],
                "is_multi_item": s["is_multi_item"],
                "is_pain_hook_only": s["is_pain_hook_only"],
                "clean_text_free": True,
                "score": s["score"],
                "uses": s["uses"],
                "last_used": s["last_used"],
                "note": s["note"],
            }
            for s in shots_out
        },
    }
    (shots_dir / "shot_tags.json").write_text(json.dumps(compat_tags, ensure_ascii=False, indent=2), encoding="utf-8")
    return lib_payload
