#!/usr/bin/env python3
"""
Video Factory V2 — Automatic Shot-Scheduler with Framework Fallback & Machine-Checkable Blueprints
(`ORD_20261226_007` Step 3 ⑥).

Reads ALL rules dynamically from `video_factory_v2/pipeline_rules_v1.json` v1.1:
  - `frameworks` (F1..F6 roles, duration bounds, voice personas, BGM moods, special requires)
  - `first_round_mix` (`F1:2, F2:1, F3:1, F4:1, F6:1`) / `steady_mix`
  - `fallback` (`H->F2/F3`, `R->F6`, `S_multi->F1`, `scattered_sources->F4`, `else->reduce_count_and_write_shoot_list`)
  - `usage_caps` (via `ShotUsageLedgerV2`)
  - `library_min_per_sku` (`H:12, C:8, D:16, R:10, K:8, S:6, total:60, distinct_sources:12`)
  - `source_phase` & `harvest` (`exact_product_required_roles: C,D,R,S`; `pain_hook_may_be_non_product: true`)

Produces 100% machine-checkable batch plan JSON + exact deficit shoot/harvest list.
ZERO uploads, ZERO renders on `in_stock=false` SKUs without approval.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from bgm_mixer_v2 import load_bgm_registry, pick_bgm_track
from config import DIR_PENDING, DIR_SHOTS, DIR_TRUTH, load_pipeline_rules, load_truth
from shot_usage_ledger_v2 import ShotUsageLedgerV2, now_utc7

UTC_PLUS_7 = timezone(timedelta(hours=7))

SKU_SHORT_CODE = {
    "bathroom_magic_eraser_vn": "B01B",
    "volume_magic_comb_vn": "C06",
    "nano_hair_remover_vn": "N8",
    "pu_lotion_applicator_vn": "P04",
}


def load_shot_library(sku: str, library_path: Path | None = None) -> dict[str, Any]:
    p = library_path or (DIR_SHOTS / sku / "shot_library_v2.json")
    if not p.exists():
        raise FileNotFoundError(f"Missing unified V2 shot library: {p}")
    return json.loads(p.read_text(encoding="utf-8-sig"))


def compute_sku_gap(
    sku: str,
    shots: list[dict[str, Any]],
    ledger: ShotUsageLedgerV2,
    rules: dict[str, Any] | None = None,
    shop: str = "B_shop",
    ref_ts: float | None = None,
) -> dict[str, Any]:
    """Compute exact per-role eligible shot inventory & deficit vs `library_min_per_sku`."""
    r = rules if rules is not None else load_pipeline_rules()
    mins = r["library_min_per_sku"]
    roles = list(r.get("roles") or ["H", "C", "D", "R", "K", "S"])
    now_t = ref_ts if ref_ts is not None else now_utc7().timestamp()

    total_by_role = {rl: 0 for rl in roles}
    eligible_by_role = {rl: 0 for rl in roles}
    all_sources: set[str] = set()
    eligible_sources: set[str] = set()
    continuous_4s_d = 0
    multi_item_s = 0
    retired_or_cooling = 0

    for s in shots:
        rl = str(s.get("role") or "").upper()
        if rl not in total_by_role:
            continue
        if not bool(s.get("clean_text_free", True)):
            continue
        total_by_role[rl] += 1
        src_id = str(s.get("source_id") or s.get("source_vid") or "")
        if src_id:
            all_sources.add(src_id)
        ok, _ = ledger.shot_eligibility(s, role=rl, framework="", shop=shop, ref_ts=now_t)
        if ok:
            eligible_by_role[rl] += 1
            if src_id:
                eligible_sources.add(src_id)
            if rl == "D" and bool(s.get("continuous_4s", float(s.get("duration", 0)) >= 4.0)):
                continuous_4s_d += 1
            if rl == "S" and bool(s.get("is_multi_item", False)):
                multi_item_s += 1
        else:
            retired_or_cooling += 1

    gaps = {rl: max(0, int(mins.get(rl, 0)) - eligible_by_role[rl]) for rl in roles}
    total_eligible = sum(eligible_by_role.values())
    total_gap = max(0, int(mins.get("total", 60)) - total_eligible)
    src_gap = max(0, int(mins.get("distinct_sources", 12)) - len(eligible_sources))

    return {
        "sku": sku,
        "total_clean_shots": sum(total_by_role.values()),
        "eligible_shots": total_eligible,
        "retired_or_cooling_shots": retired_or_cooling,
        "total_distinct_sources": len(all_sources),
        "eligible_distinct_sources": len(eligible_sources),
        "continuous_4s_D_eligible": continuous_4s_d,
        "multi_item_S_eligible": multi_item_s,
        "by_role_total": total_by_role,
        "by_role_eligible": eligible_by_role,
        "target_min": {rl: int(mins.get(rl, 0)) for rl in roles},
        "gap_by_role": gaps,
        "total_gap": total_gap,
        "sources_gap": src_gap,
        "meets_safety_floor": (total_eligible >= int(mins.get("total", 60)) and len(eligible_sources) >= int(mins.get("distinct_sources", 12)) and all(v == 0 for v in gaps.values())),
    }


def _allocate_durations(shots: list[dict[str, Any]], fw_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Assign realistic play durations within framework [dur_min, dur_max] preserving continuous_4s D shots."""
    dur_lo, dur_hi = float(fw_cfg["dur"][0]), float(fw_cfg["dur"][1])
    target_tot = round((dur_lo + dur_hi) / 2.0, 2)
    n = len(shots)
    base_durs: list[float] = []
    for s in shots:
        raw_d = float(s.get("duration") or 3.5)
        if s.get("assigned_role") == "D" and bool(s.get("continuous_4s", raw_d >= 4.0)):
            alloc = min(max(4.0, min(raw_d, 4.4)), 4.6)
        else:
            alloc = min(max(2.6, min(raw_d, 3.8)), 4.2)
        base_durs.append(round(alloc, 2))

    cur_sum = sum(base_durs)
    if cur_sum < dur_lo:
        scale = dur_lo / max(1.0, cur_sum)
        base_durs = [round(min(4.6, d * scale), 2) for d in base_durs]
    elif cur_sum > dur_hi:
        scale = target_tot / max(1.0, cur_sum)
        new_durs = []
        for s, d in zip(shots, base_durs):
            if s.get("assigned_role") == "D" and bool(s.get("continuous_4s", False)):
                new_durs.append(max(4.0, round(d * scale, 2)))
            else:
                new_durs.append(max(2.5, round(d * scale, 2)))
        base_durs = new_durs

    out = []
    for s, d in zip(shots, base_durs):
        row = dict(s)
        row["alloc_dur"] = round(d, 2)
        out.append(row)
    return out


def _try_plan_single_framework(
    *,
    video_id: str,
    fw_id: str,
    fw_cfg: dict[str, Any],
    shots: list[dict[str, Any]],
    ledger: ShotUsageLedgerV2,
    peer_videos: list[dict[str, Any]],
    rules: dict[str, Any],
    truth: dict[str, Any],
    shop: str,
    ref_ts: float,
    bgm_counts: dict[str, int],
    voice_counts: dict[str, int],
    bgm_registry: dict[str, Any] | None,
) -> tuple[dict[str, Any] | None, list[str]]:
    """
    Attempt to assemble ONE valid, machine-checked shot sequence for framework `fw_id`.
    Returns `(plan_dict, [])` on success or `(None, failure_reasons)` on failure.
    """
    reasons: list[str] = []
    template = str(fw_cfg["template"]).split("|")[0]
    roles_seq: list[str] = list(fw_cfg["roles"])
    is_f4 = (fw_id == "F4") or (template == "half_card_b2_top65")
    min_sources = int(fw_cfg.get("min_sources", 2))
    max_per_src = int(fw_cfg.get("max_shots_per_source", 99))
    req = str(fw_cfg.get("requires") or "")
    caps = ledger.caps
    exact_required_roles = set((rules.get("harvest") or {}).get("exact_product_required_roles") or ["C", "D", "R", "S"])

    # Prerequisite checks
    if req == "real_shop_question":
        q_list = truth.get("real_shop_questions_vi") or []
        if not q_list:
            return None, ["missing_real_shop_question"]
    if req == "real_multi_item_shot":
        multi_s = [
            s for s in shots
            if str(s.get("role") or "").upper() == "S"
            and bool(s.get("is_multi_item", False))
            and not bool(s.get("is_pain_hook_only", False))
            and ledger.shot_eligibility(s, role="S", framework=fw_id, shop=shop, ref_ts=ref_ts)[0]
        ]
        if not multi_s:
            return None, ["missing_S_multi"]

    # Choose voice honoring same_voice_per_batch <= 3
    voice_limit = caps["same_voice_per_batch"]
    voice_pick = None
    for v in fw_cfg.get("voice") or []:
        if voice_counts.get(v, 0) < voice_limit:
            voice_pick = v
            break
    if not voice_pick:
        return None, ["voice_batch_cap_exhausted"]

    # Choose BGM honoring same_track_per_sku_per_week <= 3
    bgm_moods = list(fw_cfg.get("bgm") or ["none"])
    bgm_pick = None
    if bgm_moods != ["none"]:
        bgm_pick = pick_bgm_track(
            bgm_moods,
            recent_track_counts=bgm_counts,
            max_uses_per_week=caps["same_track_per_sku_per_week"],
            registry=bgm_registry,
        )
        if bgm_pick is None and "none" not in bgm_moods:
            return None, ["bgm_weekly_cap_exhausted"]

    # Build eligible candidate pools per role
    by_role: dict[str, list[dict[str, Any]]] = {}
    for rl in set(roles_seq):
        cands = []
        for s in shots:
            if str(s.get("role") or "").upper() != rl:
                continue
            if not bool(s.get("clean_text_free", True)):
                continue
            if rl in exact_required_roles and bool(s.get("is_pain_hook_only", False)):
                continue
            ok, _ = ledger.shot_eligibility(s, role=rl, framework=fw_id, shop=shop, ref_ts=ref_ts)
            if ok:
                cands.append(s)
        # Rank candidates: fewer uses, higher score, continuous_4s bonus for D, no-face bonus for diversity
        cands.sort(
            key=lambda x: (
                int((ledger.data["shots"].get(x["shot_id"]) or {}).get("effective_uses", 0)),
                -int(bool(x.get("continuous_4s", False)) if rl == "D" else 0),
                -float(x.get("score", 7)),
                1 if bool(x.get("face", False)) else 0,
                x["shot_id"],
            )
        )
        by_role[rl] = cands

    # Quick role-count check before search
    need_counts: dict[str, int] = {}
    for rl in roles_seq:
        need_counts[rl] = need_counts.get(rl, 0) + 1
    for rl, need in need_counts.items():
        if len(by_role.get(rl, [])) < need:
            reasons.append(f"missing_{rl}(have={len(by_role.get(rl, []))},need={need})")
    if reasons:
        return None, reasons

    # Precompute forbidden adjacent pairs & existing video shot sets for fast pruning
    forbidden_pairs: set[str] = set(ledger.data["adjacent_pairs"].keys())
    existing_sets: list[set[str]] = [
        set(vrec.get("shot_sequence") or []) for vrec in ledger.data["videos"].values()
    ]
    for pv in peer_videos:
        pseq = list(pv.get("shot_sequence") or [])
        existing_sets.append(set(pseq))
        for a, b in zip(pseq[:-1], pseq[1:]):
            forbidden_pairs.add(f"{a}->{b}")

    max_shared = caps["max_shared_shots_between_two_videos"]
    max_faces = 99 if is_f4 else caps["max_faces_fullscreen"]
    # Require >= 1 continuous_4s D shot if any D shot in the SKU has continuous_4s (strictly enforced for F1 & F4)
    has_any_c4s_d = any(bool(s.get("continuous_4s", float(s.get("duration", 0)) >= 4.0)) for s in by_role.get("D", []))
    require_c4s_d = (fw_id in ("F1", "F4")) or has_any_c4s_d

    # Fast bounded backtracking search over candidate lists
    n_slots = len(roles_seq)
    nodes_visited = [0]
    MAX_NODES = 12000
    best_solution: list[dict[str, Any]] | None = None

    def _dfs(
        idx: int,
        chosen: list[dict[str, Any]],
        used_ids: set[str],
        src_counts: dict[str, int],
        face_ids: set[str],
        shared_counts: list[int],
    ) -> bool:
        nonlocal best_solution
        if nodes_visited[0] >= MAX_NODES:
            return False
        nodes_visited[0] += 1

        if idx == n_slots:
            # Verify multi-item S for F6
            if req == "real_multi_item_shot":
                if not any(s["assigned_role"] == "S" and bool(s.get("is_multi_item", False)) for s in chosen):
                    return False
            # Verify >=1 continuous_4s D
            if require_c4s_d and "D" in roles_seq:
                if not any(s["assigned_role"] == "D" and bool(s.get("continuous_4s", float(s.get("duration", 0)) >= 4.0)) for s in chosen):
                    return False
            # Verify min distinct sources (especially F4 >= 3, others >= 2 unless self_shoot)
            distinct_srcs = len(src_counts)
            all_self = all(bool(s.get("is_self_shoot", False)) for s in chosen)
            if is_f4 and distinct_srcs < min_sources:
                return False
            if not all_self and distinct_srcs < 2:
                return False
            # Allocate durations & run full ShotUsageLedgerV2 machine validation
            with_durs = _allocate_durations(chosen, fw_cfg)
            ok, _viols = ledger.validate_video_plan(
                video_id=video_id,
                framework=fw_id,
                template=template,
                shots_with_durations=with_durs,
                shop=shop,
                bgm_track_id=(bgm_pick["track_id"] if bgm_pick else None),
                ref_ts=ref_ts,
                batch_peer_videos=peer_videos,
            )
            if ok:
                best_solution = with_durs
                return True
            return False

        rl = roles_seq[idx]
        prev_sid = chosen[-1]["shot_id"] if chosen else None
        # Prioritize candidates that satisfy F6 multi-item at slot 0, continuous_4s D, and source diversity
        cands = by_role[rl]
        ordered = list(cands)
        if req == "real_multi_item_shot" and rl == "S" and idx == 0:
            ordered.sort(key=lambda s: (0 if bool(s.get("is_multi_item", False)) else 1))
        elif is_f4:
            # Prefer unused sources first to hit >=3 distinct sources quickly
            ordered.sort(key=lambda s: (src_counts.get(str(s.get("source_id") or s.get("source_vid")), 0), -float(s.get("score", 7))))
        else:
            # Prefer diversifying away from dominant source so <=60% ratio holds naturally, while preserving face lock
            ordered.sort(
                key=lambda s: (
                    1 if src_counts.get(str(s.get("source_id") or s.get("source_vid")), 0) >= 3 else 0,
                    0 if (not bool(s.get("face", False)) or str(s.get("person_id") or "") in face_ids) else 1,
                    int((ledger.data["shots"].get(s["shot_id"]) or {}).get("effective_uses", 0)),
                    -float(s.get("score", 7)),
                )
            )

        for cand in ordered[:24]:
            sid = cand["shot_id"]
            if sid in used_ids:
                continue
            # Adjacent pair prune
            if prev_sid and caps["forbid_repeated_adjacent_pair"] and f"{prev_sid}->{sid}" in forbidden_pairs:
                continue
            # Source count prune
            src_id = str(cand.get("source_id") or cand.get("source_vid") or "unknown")
            new_sc = src_counts.get(src_id, 0) + 1
            if new_sc > max_per_src:
                continue
            # Quick <=60% external source ceiling prune
            if not bool(cand.get("is_self_shoot", False)) and new_sc > max(1, int(n_slots * caps["max_external_source_duration_ratio"])):
                continue
            # Face count prune (fullscreen <= 1)
            new_faces = set(face_ids)
            if not is_f4 and bool(cand.get("face", False)):
                pid = str(cand.get("person_id") or src_id)
                if pid.lower() != "none":
                    new_faces.add(pid)
                if len(new_faces) > max_faces:
                    continue
            # Shared shots <= 1 prune vs all historical & peer videos
            new_shared = list(shared_counts)
            shared_exceeded = False
            for vi, eset in enumerate(existing_sets):
                if sid in eset:
                    new_shared[vi] += 1
                    if new_shared[vi] > max_shared:
                        shared_exceeded = True
                        break
            if shared_exceeded:
                continue

            item = dict(cand)
            item["assigned_role"] = rl
            chosen.append(item)
            used_ids.add(sid)
            src_counts[src_id] = new_sc
            if _dfs(idx + 1, chosen, used_ids, src_counts, new_faces, new_shared):
                return True
            chosen.pop()
            used_ids.remove(sid)
            if new_sc == 1:
                del src_counts[src_id]
            else:
                src_counts[src_id] = new_sc - 1
        return False

    found = _dfs(0, [], set(), {}, set(), [0] * len(existing_sets))
    if not found or best_solution is None:
        fail_tag = f"constraints_unsatisfied_for_{fw_id}"
        if require_c4s_d and not has_any_c4s_d:
            fail_tag += "|missing_continuous_4s_D"
        return None, [fail_tag]

    # Final machine-check audit payload
    tot_dur = round(sum(float(s["alloc_dur"]) for s in best_solution), 2)
    src_dur: dict[str, float] = {}
    src_cnt: dict[str, int] = {}
    faces_used: set[str] = set()
    for s in best_solution:
        sv = str(s.get("source_id") or s.get("source_vid") or "unknown")
        src_dur[sv] = round(src_dur.get(sv, 0.0) + float(s["alloc_dur"]), 2)
        src_cnt[sv] = src_cnt.get(sv, 0) + 1
        if bool(s.get("face", False)) and str(s.get("person_id") or "none").lower() != "none":
            faces_used.add(str(s["person_id"]))
    max_src_ratio = round(max(src_dur.values()) / max(0.1, tot_dur), 3)
    ok_final, viols_final = ledger.validate_video_plan(
        video_id=video_id,
        framework=fw_id,
        template=template,
        shots_with_durations=best_solution,
        shop=shop,
        bgm_track_id=(bgm_pick["track_id"] if bgm_pick else None),
        ref_ts=ref_ts,
        batch_peer_videos=peer_videos,
    )

    plan_entry = {
        "video_id": video_id,
        "framework": fw_id,
        "template": template,
        "shop": shop,
        "persona_id": voice_pick,
        "bgm": {
            "mood_requested": bgm_moods,
            "track_id": bgm_pick["track_id"] if bgm_pick else "none",
            "title": bgm_pick["title"] if bgm_pick else "none",
            "license_url": bgm_pick["license_url"] if bgm_pick else "",
        },
        "total_planned_dur_sec": tot_dur,
        "dur_bounds_sec": list(fw_cfg["dur"]),
        "shot_sequence": [s["shot_id"] for s in best_solution],
        "shots": [
            {
                "slot_idx": i,
                "role": s["assigned_role"],
                "shot_id": s["shot_id"],
                "sop_name": s.get("sop_name", s["shot_id"]),
                "source_id": str(s.get("source_id") or s.get("source_vid") or ""),
                "alloc_dur": s["alloc_dur"],
                "raw_dur": s.get("duration"),
                "continuous_4s": bool(s.get("continuous_4s", False)),
                "face": bool(s.get("face", False)),
                "person_id": str(s.get("person_id") or "none"),
                "is_multi_item": bool(s.get("is_multi_item", False)),
                "is_pain_hook_only": bool(s.get("is_pain_hook_only", False)),
                "score": s.get("score"),
                "note": s.get("note", ""),
            }
            for i, s in enumerate(best_solution, 1)
        ],
        "machine_check": {
            "all_passed": ok_final,
            "violations": viols_final,
            "distinct_sources": len(src_cnt),
            "shots_per_source": src_cnt,
            "max_source_duration_ratio": max_src_ratio,
            "max_source_ratio_limit": caps["max_external_source_duration_ratio"],
            "distinct_faces": sorted(faces_used),
            "faces_limit": "exempt_F4" if is_f4 else caps["max_faces_fullscreen"],
            "has_continuous_4s_D": any(s["assigned_role"] == "D" and bool(s.get("continuous_4s", False)) for s in best_solution),
            "duration_in_bounds": (float(fw_cfg["dur"][0]) - 0.5 <= tot_dur <= float(fw_cfg["dur"][1]) + 0.5),
            "in_stock_at_plan": bool(truth.get("in_stock", False)),
            "upload_blocked_until_in_stock": not bool(truth.get("in_stock", False)),
        },
    }
    return plan_entry, []


def schedule_sku_batch(
    sku: str,
    *,
    max_videos: int = 6,
    shop: str = "B_shop",
    batch_tag: str | None = None,
    library_path: Path | None = None,
    ledger: ShotUsageLedgerV2 | None = None,
    rules: dict[str, Any] | None = None,
    truth: dict[str, Any] | None = None,
    bgm_registry: dict[str, Any] | None = None,
    ref_ts: float | None = None,
    f4_boss_approved: bool = False,
) -> dict[str, Any]:
    """
    Generate a full machine-checkable batch plan (up to `max_videos`) for `sku`,
    automatically applying SOP V1.1 fallback rules or reducing count cleanly when shots run short.
    """
    r = rules if rules is not None else load_pipeline_rules()
    tr = truth if truth is not None else load_truth(sku)
    lib = load_shot_library(sku, library_path=library_path)
    shots = list(lib.get("shots") or [])
    led = ledger if ledger is not None else ShotUsageLedgerV2(sku, rules=r)
    now_t = ref_ts if ref_ts is not None else now_utc7().timestamp()
    b_tag = batch_tag or datetime.fromtimestamp(now_t, UTC_PLUS_7).strftime("%Y%m%d")
    code = SKU_SHORT_CODE.get(sku, sku[:6].upper())

    if bgm_registry is None:
        try:
            bgm_registry = load_bgm_registry()
        except FileNotFoundError:
            bgm_registry = None

    gap = compute_sku_gap(sku, shots, led, rules=r, shop=shop, ref_ts=now_t)
    frameworks = r["frameworks"]
    fallback_cfg = r["fallback"]

    # Build target framework queue from first_round_mix
    mix = r["first_round_mix"]
    target_queue: list[str] = []
    for fw_id, cnt in mix.items():
        for _ in range(int(cnt)):
            if len(target_queue) < max_videos:
                target_queue.append(fw_id)

    # SOP Section 12 rule: if eligible sources < 6, restrict to multi-source F4/scattered or reduce to 2-3
    low_source_mode = gap["eligible_distinct_sources"] < 6
    if low_source_mode:
        max_allowed = min(max_videos, 3)
        target_queue = target_queue[:max_allowed]

    # Seed rolling 7d BGM counts from ledger
    week_cutoff = now_t - 7.0 * 86400.0
    bgm_counts: dict[str, int] = {}
    for rec in led.data.get("bgm_history") or []:
        if float(rec.get("used_ts", 0)) >= week_cutoff:
            tid = str(rec.get("track_id") or "")
            bgm_counts[tid] = bgm_counts.get(tid, 0) + 1

    voice_counts: dict[str, int] = {}
    planned_videos: list[dict[str, Any]] = []
    fallback_events: list[dict[str, Any]] = []
    reduction_reasons: list[str] = []
    f4_planned_cnt = 0

    for slot_idx, req_fw in enumerate(target_queue, 1):
        vid = f"{code}_V2_{b_tag}_P{slot_idx:02d}"

        # Determine ordered framework attempts (primary + SOP V1.1 fallback chain)
        attempts: list[tuple[str, str]] = [(req_fw, "primary")]
        if low_source_mode and "F4" not in [a[0] for a in attempts]:
            for fb in fallback_cfg.get("scattered_sources", ["F4"]):
                attempts.append((fb, "fallback:scattered_sources"))

        # Add role-based fallbacks dynamically based on primary failure
        chosen_plan = None
        tried: set[str] = set()
        slot_fail_log: list[dict[str, Any]] = []

        idx_a = 0
        while idx_a < len(attempts):
            fw_try, reason_tag = attempts[idx_a]
            idx_a += 1
            if fw_try in tried:
                continue
            tried.add(fw_try)
            fw_cfg = frameworks.get(fw_try)
            if not fw_cfg:
                continue
            # Honor F4 PILOT_1_ONLY_UNTIL_BOSS_OK
            if fw_try == "F4" and not f4_boss_approved and f4_planned_cnt >= 1:
                slot_fail_log.append({"fw": fw_try, "reasons": ["F4_limited_to_1_pilot_until_boss_ok"]})
                continue

            plan_dict, fail_reasons = _try_plan_single_framework(
                video_id=vid,
                fw_id=fw_try,
                fw_cfg=fw_cfg,
                shots=shots,
                ledger=led,
                peer_videos=planned_videos,
                rules=r,
                truth=tr,
                shop=shop,
                ref_ts=now_t,
                bgm_counts=bgm_counts,
                voice_counts=voice_counts,
                bgm_registry=bgm_registry,
            )
            if plan_dict is not None:
                plan_dict["requested_framework"] = req_fw
                plan_dict["selection_mode"] = reason_tag
                chosen_plan = plan_dict
                if fw_try != req_fw:
                    fallback_events.append({
                        "video_id": vid,
                        "requested": req_fw,
                        "switched_to": fw_try,
                        "reason": reason_tag,
                        "primary_failures": slot_fail_log,
                    })
                break

            slot_fail_log.append({"fw": fw_try, "reasons": fail_reasons})
            joined = " ".join(fail_reasons)
            # Trigger SOP fallback transitions dynamically
            if "missing_H" in joined:
                for fb in fallback_cfg.get("H", ["F2", "F3"]):
                    attempts.append((fb, "fallback:missing_H"))
            if "missing_R" in joined:
                for fb in fallback_cfg.get("R", ["F6"]):
                    attempts.append((fb, "fallback:missing_R"))
            if "missing_S_multi" in joined:
                for fb in fallback_cfg.get("S_multi", ["F1"]):
                    attempts.append((fb, "fallback:missing_S_multi"))
            if "missing_real_shop_question" in joined:
                attempts.append(("F2", "fallback:missing_real_shop_question"))
                attempts.append(("F1", "fallback:missing_real_shop_question"))
            if "constraints_unsatisfied" in joined:
                for fb in fallback_cfg.get("scattered_sources", ["F4"]) + ["F1", "F2", "F5", "F6"]:
                    attempts.append((fb, f"fallback:from_{fw_try}"))

        if chosen_plan is not None:
            planned_videos.append(chosen_plan)
            vp = chosen_plan["persona_id"]
            voice_counts[vp] = voice_counts.get(vp, 0) + 1
            bt = chosen_plan["bgm"]["track_id"]
            if bt and bt != "none":
                bgm_counts[bt] = bgm_counts.get(bt, 0) + 1
            if chosen_plan["framework"] == "F4":
                f4_planned_cnt += 1
        else:
            reduction_reasons.append(
                f"slot_{slot_idx}({req_fw}): reduced ({fallback_cfg.get('else', 'reduce_count_and_write_shoot_list')}) -> {slot_fail_log[:3]}"
            )

    # Batch-level voice cap machine check
    voice_ok, voice_viols = led.validate_batch_voice_cap(planned_videos)
    all_vid_checks_ok = all(v["machine_check"]["all_passed"] for v in planned_videos)

    # Build actionable deficit shoot/harvest list sorted by largest gap first
    shoot_deficit = [
        {"role": rl, "have_eligible": gap["by_role_eligible"][rl], "target_min": gap["target_min"][rl], "need_more": gap["gap_by_role"][rl]}
        for rl in sorted(gap["gap_by_role"].keys(), key=lambda k: -gap["gap_by_role"][k])
        if gap["gap_by_role"][rl] > 0
    ]
    if gap["sources_gap"] > 0:
        shoot_deficit.insert(0, {
            "role": "DISTINCT_SOURCES",
            "have_eligible": gap["eligible_distinct_sources"],
            "target_min": int(r["library_min_per_sku"]["distinct_sources"]),
            "need_more": gap["sources_gap"],
        })

    return {
        "schema_version": "v2.1",
        "generated_at": datetime.fromtimestamp(now_t, UTC_PLUS_7).strftime("%Y-%m-%d %H:%M:%S UTC+7"),
        "sku": sku,
        "batch_code": tr.get("batch_code", code),
        "shop": shop,
        "in_stock": bool(tr.get("in_stock", False)),
        "upload_allowed": False,  # Always requires independent Visual Agent + Boss approval & in_stock=true
        "requested_count": len(target_queue),
        "planned_count": len(planned_videos),
        "reduced_count": len(target_queue) - len(planned_videos),
        "low_source_mode_active": low_source_mode,
        "inventory_snapshot": gap,
        "batch_machine_check": {
            "all_videos_passed": all_vid_checks_ok,
            "voice_batch_cap_passed": voice_ok,
            "voice_distribution": voice_counts,
            "voice_violations": voice_viols,
            "bgm_distribution": bgm_counts,
            "all_passed": all_vid_checks_ok and voice_ok,
        },
        "fallback_events": fallback_events,
        "reduction_reasons": reduction_reasons,
        "deficit_shoot_list": shoot_deficit,
        "videos": planned_videos,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Auto Shot-Scheduler V2 (SOP V1.1)")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--max-videos", type=int, default=6)
    ap.add_argument("--shop", default="B_shop")
    ap.add_argument("--out", default="", help="Optional output JSON path")
    args = ap.parse_args()

    res = schedule_sku_batch(args.sku, max_videos=args.max_videos, shop=args.shop)
    out_p = Path(args.out) if args.out else (DIR_PENDING / args.sku / f"auto_plan_{args.sku}.json")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[AutoScheduler V2] {args.sku}: planned={res['planned_count']}/{res['requested_count']} "
        f"| fallbacks={len(res['fallback_events'])} | all_machine_checks={res['batch_machine_check']['all_passed']} -> {out_p}"
    )


if __name__ == "__main__":
    main()
