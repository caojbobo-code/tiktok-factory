#!/usr/bin/env python3
"""
Video Factory V2 — Shot Usage Caps & Historical Ledger Merger (`ORD_20261226_007` Step 2 ⑤).

Reads ALL numeric caps strictly from `video_factory_v2/pipeline_rules_v1.json` (`usage_caps`):
  - H role: max_uses=2, cooldown_days=7, distinct_framework=True
  - C/D/R/K/S roles: max_uses=3, cooldown_days=3
  - max_shared_shots_between_two_videos = 1
  - forbid_repeated_adjacent_pair = True
  - max_external_source_duration_ratio = 0.60 (exempt only if is_self_shoot=True)
  - max_faces_fullscreen = 1 (exempt for half_card_b2_top65 / F4)
  - same_track_per_sku_per_week = 3
  - same_voice_per_batch = 3
  - cross_shop_reuse = False (B-shop used shots never reused in C-shop)
  - Unique hook opening sentence & unique video title per SKU

Legacy merge:
  - Imports historical clip usage counts from `config/clip_usage_ledger.json` (and per-SKU legacy ledgers)
    by exact SHA-256 hash, sample_name/shot_id, and source-video lineage (`wf24b_<source_stem>_<idx>.mp4`),
    idempotently (zero double-counting on repeated syncs).
  - STRICTLY EXCLUDES legacy micro-speed (`setpts` wash), color-shift (`eq`/`hue` wash), and mirror (`hflip`)
    dedup tricks — when a shot hits its usage cap, it retires cleanly!
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from config import (
    DIR_APPROVED,
    DIR_PENDING,
    DIR_SHOTS,
    WORKSPACE_ROOT,
    load_pipeline_rules,
)

UTC_PLUS_7 = timezone(timedelta(hours=7))
LEGACY_GLOBAL_LEDGER = WORKSPACE_ROOT / "config" / "clip_usage_ledger.json"

LEGACY_SLOT_TO_V2_ROLE = {
    "01_hook_pain": "H",
    "02_action_demo": "D",
    "03_proof_result": "R",
    "04_product_closeup": "C",
    "05_ending_packshot": "S",
}


def now_utc7() -> datetime:
    return datetime.now(UTC_PLUS_7)


def parse_ts(val: Any) -> float | None:
    """Parse epoch float/int or ISO / 'YYYY-MM-DD HH:MM:SS[ VN]' string into UTC epoch seconds."""
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val) if float(val) > 0 else None
    s = str(val).strip()
    if not s:
        return None
    # Strip trailing timezone tags like 'VN' or 'UTC+7'
    tz = UTC_PLUS_7
    if s.endswith(" UTC+7"):
        s = s[:-6].strip()
    elif s.endswith(" VN"):
        s = s[:-3].strip()
    elif s.endswith("Z"):
        s = s[:-1].strip()
        tz = timezone.utc
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=tz)
            return dt.timestamp()
        except ValueError:
            continue
    return None


def fmt_ts(ts: float | None) -> str:
    if not ts:
        return ""
    return datetime.fromtimestamp(float(ts), UTC_PLUS_7).strftime("%Y-%m-%d %H:%M:%S UTC+7")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_source_stem(name: str) -> str:
    """
    Normalize a raw/legacy filename to its canonical source stem so legacy clips like
    `wf24b_tt_aff_7720304869738876180_03.mp4` match V2 raw `V406_tt_aff_7720304869738876180.mp4`.
    """
    s = Path(str(name or "")).stem.lower()
    if not s:
        return ""
    # Strip leading V2 raw prefixes like v077_ / p016_ / wf24b_ / wf24_
    s = re.sub(r"^(?:wf24b_|wf24_|v\d{2,4}_|p\d{2,4}_)+", "", s)
    # Strip trailing slice index _01 .. _99 or _c1 .. _s05
    s = re.sub(r"_(?:\d{1,2}|c\d{1,2}|s\d{1,2})$", "", s)
    return s


def load_usage_caps(rules: dict | None = None) -> dict[str, Any]:
    r = rules if rules is not None else load_pipeline_rules()
    caps = dict(r.get("usage_caps") or {})
    # Validate required fields exist
    h_cfg = caps.get("H") or {"max_uses": 2, "cooldown_days": 7, "distinct_framework": True}
    d_cfg = caps.get("default") or {"max_uses": 3, "cooldown_days": 3}
    return {
        "H": {
            "max_uses": int(h_cfg.get("max_uses", 2)),
            "cooldown_days": float(h_cfg.get("cooldown_days", 7)),
            "distinct_framework": bool(h_cfg.get("distinct_framework", True)),
        },
        "default": {
            "max_uses": int(d_cfg.get("max_uses", 3)),
            "cooldown_days": float(d_cfg.get("cooldown_days", 3)),
        },
        "max_shared_shots_between_two_videos": int(caps.get("max_shared_shots_between_two_videos", 1)),
        "forbid_repeated_adjacent_pair": bool(caps.get("forbid_repeated_adjacent_pair", True)),
        "max_external_source_duration_ratio": float(caps.get("max_external_source_duration_ratio", 0.6)),
        "max_faces_fullscreen": int(caps.get("max_faces_fullscreen", 1)),
        "same_track_per_sku_per_week": int(caps.get("same_track_per_sku_per_week", 3)),
        "same_voice_per_batch": int(caps.get("same_voice_per_batch", 3)),
        "cross_shop_reuse": bool(caps.get("cross_shop_reuse", False)),
    }


def _norm_text_key(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", str(text or "").lower())).strip()


class ShotUsageLedgerV2:
    r"""
    Persistent V2 Shot Usage Ledger & Rule Enforcer per SKU.
    Stored at `E:\TK_Video_Factory_V2\03_clean_shots\{sku}\shot_usage_ledger_v2.json`.
    """

    SCHEMA_VERSION = "v2.1"

    def __init__(
        self,
        sku: str,
        ledger_path: Path | None = None,
        rules: dict | None = None,
    ) -> None:
        self.sku = sku
        self.rules = rules if rules is not None else load_pipeline_rules()
        self.caps = load_usage_caps(self.rules)
        self.ledger_path = ledger_path or (DIR_SHOTS / sku / "shot_usage_ledger_v2.json")
        self.data: dict[str, Any] = self._load_or_init()

    def _empty_state(self) -> dict[str, Any]:
        return {
            "schema_version": self.SCHEMA_VERSION,
            "sku": self.sku,
            "updated_at": fmt_ts(now_utc7().timestamp()),
            "caps_snapshot": self.caps,
            "shots": {},            # shot_id -> usage record
            "videos": {},           # video_id -> rendered/planned summary
            "adjacent_pairs": {},   # "shotA->shotB" -> [video_id, ...]
            "bgm_history": [],      # [{track_id, video_id, used_ts, used_at}]
            "hook_sentences": {},   # norm_text -> video_id
            "titles": {},           # norm_title -> video_id
            "legacy_merge_meta": {
                "last_merged_at": "",
                "legacy_global_clips_scanned": 0,
                "matched_exact_sha256": 0,
                "matched_source_lineage": 0,
                "v2_legacy_uses_imported": 0,
            },
        }

    def _load_or_init(self) -> dict[str, Any]:
        if self.ledger_path.exists():
            raw = json.loads(self.ledger_path.read_text(encoding="utf-8-sig"))
            base = self._empty_state()
            base.update(raw)
            base["caps_snapshot"] = self.caps
            return base
        return self._empty_state()

    def save(self) -> Path:
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.data["updated_at"] = fmt_ts(now_utc7().timestamp())
        self.data["caps_snapshot"] = self.caps
        self.ledger_path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return self.ledger_path

    def _ensure_shot_entry(self, shot_id: str, role: str = "", source_file: str = "", sha256: str = "") -> dict[str, Any]:
        entry = self.data["shots"].setdefault(
            shot_id,
            {
                "shot_id": shot_id,
                "role": role,
                "source_file": source_file,
                "sha256": sha256,
                "v2_uses": 0,
                "legacy_exact_uses": 0,
                "legacy_lineage_uses": 0,
                "legacy_v2_pre_merge_uses": 0,
                "effective_uses": 0,
                "last_used_ts": None,
                "last_used_at": "",
                "frameworks_used": [],
                "shops_used": [],
                "videos_used": [],
                "legacy_matched_clips": [],
            },
        )
        if role:
            entry["role"] = role
        if source_file:
            entry["source_file"] = source_file
        if sha256:
            entry["sha256"] = sha256
        return entry

    def _recompute_effective(self, entry: dict[str, Any]) -> None:
        v2_tracked = max(int(entry.get("v2_uses", 0)), len(entry.get("videos_used") or []))
        v2_pre = int(entry.get("legacy_v2_pre_merge_uses", 0))
        # Avoid double counting between pre-v2.1 `clip_usage_ledger.json` counts and scanned V2 video JSONs
        v2_total = max(v2_tracked, v2_pre)
        leg_exact = int(entry.get("legacy_exact_uses", 0))
        leg_lin = int(entry.get("legacy_lineage_uses", 0))
        entry["v2_uses"] = v2_total
        entry["effective_uses"] = v2_total + leg_exact + leg_lin
        entry["last_used_at"] = fmt_ts(entry.get("last_used_ts"))

    def merge_historical_ledgers(
        self,
        shots: list[dict[str, Any]],
        legacy_global_path: Path | None = None,
        v2_old_ledger_path: Path | None = None,
        scan_v2_video_dirs: list[Path] | None = None,
        default_shop: str = "B_shop",
    ) -> dict[str, Any]:
        """
        Idempotently merge:
          1) Legacy `config/clip_usage_ledger.json` (exact sha256 + sample_name + source-stem/role lineage)
          2) Pre-existing V2 `03_clean_shots/{sku}/clip_usage_ledger.json`
          3) Rendered V2 video metadata JSONs in `04_pending_review/{sku}` & `05_approved_ready/{sku}`
        """
        leg_path = legacy_global_path or LEGACY_GLOBAL_LEDGER
        old_v2_p = v2_old_ledger_path or (DIR_SHOTS / self.sku / "clip_usage_ledger.json")
        vid_dirs = scan_v2_video_dirs if scan_v2_video_dirs is not None else [
            DIR_PENDING / self.sku,
            DIR_APPROVED / self.sku,
        ]

        # 1) Load legacy global clips for this SKU
        leg_clips: dict[str, dict] = {}
        if leg_path.exists():
            raw_leg = json.loads(leg_path.read_text(encoding="utf-8-sig"))
            leg_clips = ((raw_leg.get("skus") or {}).get(self.sku) or {}).get("clips") or {}

        leg_by_sha: dict[str, dict] = {}
        leg_by_name: dict[str, dict] = {}
        leg_by_stem: dict[str, list[dict]] = {}
        for hkey, rec in leg_clips.items():
            sha = str(rec.get("sha256") or hkey).lower()
            leg_by_sha[sha] = rec
            sname = str(rec.get("sample_name") or "").lower()
            if sname:
                leg_by_name[sname] = rec
                leg_by_name[Path(sname).stem] = rec
                stem = extract_source_stem(sname)
                if stem:
                    leg_by_stem.setdefault(stem, []).append(rec)

        # 2) Load pre-existing V2 simple ledger (`uses: {shot_id: int}`)
        old_v2_uses: dict[str, int] = {}
        old_v2_ts: float | None = None
        if old_v2_p.exists():
            ov = json.loads(old_v2_p.read_text(encoding="utf-8-sig"))
            old_v2_uses = {str(k): int(v) for k, v in (ov.get("uses") or {}).items()}
            old_v2_ts = parse_ts(ov.get("updated_at"))

        matched_sha = 0
        matched_lineage = 0
        v2_pre_imported = 0

        for sh in shots:
            sid = str(sh["shot_id"])
            role = str(sh.get("role") or "")
            src_file = str(sh.get("source_file") or "")
            sha = str(sh.get("sha256") or "").lower()
            if not sha and sh.get("path") and Path(sh["path"]).exists():
                sha = sha256_file(Path(sh["path"])).lower()

            entry = self._ensure_shot_entry(sid, role=role, source_file=src_file, sha256=sha)
            # Reset legacy-derived counters for clean idempotent recalculation
            entry["legacy_exact_uses"] = 0
            entry["legacy_lineage_uses"] = 0
            entry["legacy_matched_clips"] = []

            # Pre-v2.1 V2 ledger uses
            if sid in old_v2_uses and old_v2_uses[sid] > 0:
                entry["legacy_v2_pre_merge_uses"] = old_v2_uses[sid]
                v2_pre_imported += 1
                if default_shop not in entry["shops_used"]:
                    entry["shops_used"].append(default_shop)
                if old_v2_ts and (entry["last_used_ts"] is None or old_v2_ts > entry["last_used_ts"]):
                    entry["last_used_ts"] = old_v2_ts

            # Exact SHA-256 or filename match in legacy ledger
            exact_rec = leg_by_sha.get(sha) if sha else None
            if exact_rec is None:
                exact_rec = leg_by_name.get(sid.lower()) or leg_by_name.get(f"{sid.lower()}.mp4")
            if exact_rec is not None:
                u = int(exact_rec.get("total_uses", 0))
                ts = parse_ts(exact_rec.get("last_used_ts") or exact_rec.get("last_used_at"))
                entry["legacy_exact_uses"] = u
                entry["legacy_matched_clips"].append(
                    {"match": "exact", "sample_name": exact_rec.get("sample_name"), "uses": u, "last_used_at": exact_rec.get("last_used_at")}
                )
                if u > 0 and default_shop not in entry["shops_used"]:
                    entry["shops_used"].append(default_shop)
                if ts and (entry["last_used_ts"] is None or ts > entry["last_used_ts"]):
                    entry["last_used_ts"] = ts
                matched_sha += 1
            else:
                # Source-video lineage match: did the legacy pipeline already slice & publish this exact raw source video?
                stem = extract_source_stem(src_file)
                lin_recs = leg_by_stem.get(stem) if stem else None
                if lin_recs:
                    # Check if any legacy clip from this source was used in the SAME V2 role
                    role_uses = 0
                    latest_ts = None
                    matched_names = []
                    for lr in lin_recs:
                        slot_uses = lr.get("slot_uses") or {}
                        lr_ts = parse_ts(lr.get("last_used_ts") or lr.get("last_used_at"))
                        for lslot, cnt in slot_uses.items():
                            mapped_role = LEGACY_SLOT_TO_V2_ROLE.get(lslot, "")
                            if role and mapped_role == role and int(cnt) > 0:
                                role_uses += int(cnt)
                                matched_names.append(lr.get("sample_name"))
                                if lr_ts and (latest_ts is None or lr_ts > latest_ts):
                                    latest_ts = lr_ts
                    # Cap lineage inheritance conservatively at 1 historical use per matching role (avoids falsely
                    # exhausting 5 unrelated shots from a 60s raw video, while ensuring hook/slot cooldown & cap apply!)
                    if role_uses > 0:
                        entry["legacy_lineage_uses"] = 1
                        entry["legacy_matched_clips"].append(
                            {"match": "source_role_lineage", "source_stem": stem, "legacy_role_uses_raw": role_uses, "samples": matched_names[:4]}
                        )
                        if default_shop not in entry["shops_used"]:
                            entry["shops_used"].append(default_shop)
                        if latest_ts and (entry["last_used_ts"] is None or latest_ts > entry["last_used_ts"]):
                            entry["last_used_ts"] = latest_ts
                        matched_lineage += 1

            self._recompute_effective(entry)

        # 3) Reconstruct video-level shot sets, adjacent pairs, frameworks, hooks & titles from rendered V2 JSONs
        seen_vids: set[str] = set()
        for vd in vid_dirs:
            if not vd.exists():
                continue
            for jp in sorted(vd.glob("*.json")):
                if jp.name.startswith("plan_") or jp.name.startswith("pilot_plan") or jp.name.startswith("audit_"):
                    continue
                try:
                    meta = json.loads(jp.read_text(encoding="utf-8-sig"))
                except Exception:
                    continue
                vid = str(meta.get("video_id") or "")
                beats = meta.get("beats")
                if not vid or not isinstance(beats, list) or not beats or vid in seen_vids:
                    continue
                seen_vids.add(vid)
                shot_seq: list[str] = []
                for b in beats:
                    rls = b.get("relay_shots") or []
                    if rls:
                        for rl in rls:
                            if rl.get("shot_id"):
                                shot_seq.append(str(rl["shot_id"]))
                    elif b.get("shot_id"):
                        shot_seq.append(str(b["shot_id"]))
                if not shot_seq:
                    continue
                fw = str(meta.get("framework") or meta.get("template") or "unknown")
                ts = parse_ts(meta.get("rendered_at")) or now_utc7().timestamp()
                hook_vi = str(beats[0].get("spoken_vi") or "")
                title_vi = str(meta.get("title_vi") or "")
                bgm_tid = str((meta.get("bgm") or {}).get("track_id") or "")
                shop = str(meta.get("shop") or default_shop)
                self.record_video_usage(
                    video_id=vid,
                    shot_sequence=shot_seq,
                    framework=fw,
                    shop=shop,
                    used_ts=ts,
                    hook_sentence=hook_vi,
                    title_vi=title_vi,
                    bgm_track_id=bgm_tid or None,
                    save=False,
                )

        self.data["legacy_merge_meta"] = {
            "last_merged_at": fmt_ts(now_utc7().timestamp()),
            "legacy_global_clips_scanned": len(leg_clips),
            "matched_exact_sha256": matched_sha,
            "matched_source_lineage": matched_lineage,
            "v2_legacy_uses_imported": v2_pre_imported,
        }
        return self.data["legacy_merge_meta"]

    def shot_eligibility(
        self,
        shot: dict[str, Any],
        *,
        role: str | None = None,
        framework: str = "",
        shop: str = "B_shop",
        ref_ts: float | None = None,
    ) -> tuple[bool, list[str]]:
        """Check whether a single shot is eligible right now under all SOP V1.1 usage_caps."""
        reasons: list[str] = []
        sid = str(shot["shot_id"])
        r = (role or str(shot.get("role") or "")).upper()
        now_t = ref_ts if ref_ts is not None else now_utc7().timestamp()

        entry = self.data["shots"].get(sid)
        uses = int(entry.get("effective_uses", 0)) if entry else 0
        last_ts = entry.get("last_used_ts") if entry else None
        fws_used = list(entry.get("frameworks_used") or []) if entry else []
        shops_used = list(entry.get("shops_used") or []) if entry else []

        # Cross-shop isolation (B-shop used -> C-shop forbidden)
        if not self.caps["cross_shop_reuse"] and shops_used:
            other_shops = [sh for sh in shops_used if sh != shop]
            if other_shops:
                reasons.append(f"cross_shop_forbidden(used_in={other_shops},requested={shop})")

        # Role-specific max uses & cooldown
        if r == "H":
            max_u = self.caps["H"]["max_uses"]
            cd_days = self.caps["H"]["cooldown_days"]
            if uses >= max_u:
                reasons.append(f"H_max_uses_reached({uses}>={max_u})")
            if last_ts is not None and (now_t - last_ts) < cd_days * 86400.0:
                rem_d = round((cd_days * 86400.0 - (now_t - last_ts)) / 86400.0, 2)
                reasons.append(f"H_cooldown_active({rem_d}d_left_of_{cd_days}d)")
            if self.caps["H"]["distinct_framework"] and framework and framework in fws_used:
                reasons.append(f"H_same_framework_forbidden({framework})")
        else:
            max_u = self.caps["default"]["max_uses"]
            cd_days = self.caps["default"]["cooldown_days"]
            if uses >= max_u:
                reasons.append(f"max_uses_reached({uses}>={max_u})")
            if last_ts is not None and (now_t - last_ts) < cd_days * 86400.0:
                rem_d = round((cd_days * 86400.0 - (now_t - last_ts)) / 86400.0, 2)
                reasons.append(f"cooldown_active({rem_d}d_left_of_{cd_days}d)")

        return (len(reasons) == 0), reasons

    def validate_video_plan(
        self,
        *,
        video_id: str,
        framework: str,
        template: str,
        shots_with_durations: list[dict[str, Any]],
        shop: str = "B_shop",
        bgm_track_id: str | None = None,
        hook_sentence: str = "",
        title_vi: str = "",
        ref_ts: float | None = None,
        batch_peer_videos: list[dict[str, Any]] | None = None,
    ) -> tuple[bool, list[str]]:
        """
        Full machine-checkable validation of a candidate video blueprint against ALL usage_caps:
          - Individual shot caps, cooldowns, H distinct framework, cross-shop lock
          - Max shared shots <= 1 vs all historical + same-batch peer videos
          - Zero repeated adjacent pairs (shotA -> shotB)
          - Single external source duration ratio <= 60% (unless is_self_shoot=True)
          - Fullscreen distinct face count <= 1 (exempt for half_card_b2_top65 / F4)
          - BGM track usage <= 3 per SKU per rolling 7 days
          - Hook opening sentence & title uniqueness
        """
        violations: list[str] = []
        now_t = ref_ts if ref_ts is not None else now_utc7().timestamp()

        if not shots_with_durations:
            return False, ["empty_shot_sequence"]

        shot_ids = [str(s["shot_id"]) for s in shots_with_durations]
        shot_set = set(shot_ids)

        # 1) No duplicate shot within the same video
        if len(shot_set) != len(shot_ids):
            violations.append("duplicate_shot_within_single_video")

        # 2) Individual shot caps / cooldown / distinct framework / cross-shop
        for s in shots_with_durations:
            ok, reasons = self.shot_eligibility(
                s,
                role=s.get("assigned_role") or s.get("role"),
                framework=framework,
                shop=shop,
                ref_ts=now_t,
            )
            if not ok:
                violations.append(f"shot[{s['shot_id']}]:{';'.join(reasons)}")

        # 3) Max shared shots <= 1 vs historical videos + current batch peers
        max_shared = self.caps["max_shared_shots_between_two_videos"]
        compare_videos: list[tuple[str, list[str]]] = [
            (vid, list(vrec.get("shot_sequence") or []))
            for vid, vrec in self.data["videos"].items()
            if vid != video_id
        ]
        for peer in (batch_peer_videos or []):
            pvid = str(peer.get("video_id") or "")
            if pvid != video_id:
                compare_videos.append((pvid, list(peer.get("shot_sequence") or [])))

        for other_vid, other_seq in compare_videos:
            shared = sorted(shot_set & set(other_seq))
            if len(shared) > max_shared:
                violations.append(
                    f"shared_shots_exceeded(with={other_vid},count={len(shared)}>{max_shared},shots={shared})"
                )

        # 4) Adjacent pair uniqueness
        if self.caps["forbid_repeated_adjacent_pair"]:
            peer_pairs: dict[str, str] = {}
            for other_vid, other_seq in compare_videos:
                for a, b in zip(other_seq[:-1], other_seq[1:]):
                    peer_pairs[f"{a}->{b}"] = other_vid
            for a, b in zip(shot_ids[:-1], shot_ids[1:]):
                pk = f"{a}->{b}"
                if pk in self.data["adjacent_pairs"] and video_id not in self.data["adjacent_pairs"][pk]:
                    violations.append(f"repeated_adjacent_pair({pk},prev={self.data['adjacent_pairs'][pk]})")
                elif pk in peer_pairs:
                    violations.append(f"repeated_adjacent_pair_in_batch({pk},peer={peer_pairs[pk]})")

        # 5) External source duration ratio <= 60% (exempt only for is_self_shoot=True)
        max_ext_ratio = self.caps["max_external_source_duration_ratio"]
        src_dur: dict[str, float] = {}
        src_self_shoot: dict[str, bool] = {}
        tot_dur = 0.0
        for s in shots_with_durations:
            d = float(s.get("alloc_dur") or s.get("duration") or 3.0)
            sid_src = str(s.get("source_id") or s.get("source_vid") or "unknown")
            src_dur[sid_src] = src_dur.get(sid_src, 0.0) + d
            src_self_shoot[sid_src] = bool(s.get("is_self_shoot", False))
            tot_dur += d
        if tot_dur > 0:
            for sid_src, d in src_dur.items():
                if src_self_shoot.get(sid_src):
                    continue
                ratio = round(d / tot_dur, 4)
                if ratio > max_ext_ratio + 1e-6:
                    violations.append(
                        f"external_source_ratio_exceeded(source={sid_src},ratio={ratio:.3f}>{max_ext_ratio})"
                    )

        # 6) Max distinct faces in fullscreen <= 1 (exempt for half_card_b2_top65 / F4)
        is_b2_exempt = (template == "half_card_b2_top65") or (framework.upper() == "F4")
        if not is_b2_exempt:
            max_faces = self.caps["max_faces_fullscreen"]
            faces: set[str] = set()
            for s in shots_with_durations:
                if bool(s.get("face", False)):
                    pid = str(s.get("person_id") or s.get("source_id") or s.get("source_vid") or "unknown_face")
                    if pid.lower() != "none":
                        faces.add(pid)
            if len(faces) > max_faces:
                violations.append(f"fullscreen_faces_exceeded(faces={sorted(faces)},max={max_faces})")

        # 7) BGM track cap: <= 3 per SKU per 7 days
        if bgm_track_id and bgm_track_id.lower() != "none":
            week_cutoff = now_t - 7.0 * 86400.0
            recent_cnt = sum(
                1 for rec in self.data["bgm_history"]
                if rec.get("track_id") == bgm_track_id
                and rec.get("video_id") != video_id
                and float(rec.get("used_ts", 0)) >= week_cutoff
            )
            recent_cnt += sum(
                1 for peer in (batch_peer_videos or [])
                if peer.get("video_id") != video_id and peer.get("bgm_track_id") == bgm_track_id
            )
            if recent_cnt >= self.caps["same_track_per_sku_per_week"]:
                violations.append(
                    f"bgm_weekly_cap_reached(track={bgm_track_id},used={recent_cnt}>={self.caps['same_track_per_sku_per_week']})"
                )

        # 8) Hook sentence & title uniqueness
        hk = _norm_text_key(hook_sentence)
        if hk:
            prev_hk = self.data["hook_sentences"].get(hk)
            if prev_hk and prev_hk != video_id:
                violations.append(f"duplicate_hook_sentence(prev={prev_hk})")
            for peer in (batch_peer_videos or []):
                if peer.get("video_id") != video_id and _norm_text_key(peer.get("hook_sentence", "")) == hk:
                    violations.append(f"duplicate_hook_sentence_in_batch(peer={peer.get('video_id')})")

        tk = _norm_text_key(title_vi)
        if tk:
            prev_tk = self.data["titles"].get(tk)
            if prev_tk and prev_tk != video_id:
                violations.append(f"duplicate_title(prev={prev_tk})")
            for peer in (batch_peer_videos or []):
                if peer.get("video_id") != video_id and _norm_text_key(peer.get("title_vi", "")) == tk:
                    violations.append(f"duplicate_title_in_batch(peer={peer.get('video_id')})")

        return (len(violations) == 0), violations

    def validate_batch_voice_cap(self, batch_videos: list[dict[str, Any]]) -> tuple[bool, list[str]]:
        """Enforce `same_voice_per_batch <= 3` across all videos in a batch."""
        limit = self.caps["same_voice_per_batch"]
        counts: dict[str, int] = {}
        for v in batch_videos:
            pid = str(v.get("persona_id") or v.get("voice") or "").strip()
            if pid:
                counts[pid] = counts.get(pid, 0) + 1
        bad = [f"voice_batch_cap_exceeded(voice={k},count={c}>{limit})" for k, c in counts.items() if c > limit]
        return (len(bad) == 0), bad

    def record_video_usage(
        self,
        *,
        video_id: str,
        shot_sequence: list[str],
        framework: str,
        shop: str = "B_shop",
        used_ts: float | None = None,
        hook_sentence: str = "",
        title_vi: str = "",
        bgm_track_id: str | None = None,
        shot_roles: dict[str, str] | None = None,
        save: bool = True,
    ) -> None:
        """Record a rendered/approved video into the ledger (idempotent per video_id)."""
        ts = used_ts if used_ts is not None else now_utc7().timestamp()
        already = video_id in self.data["videos"]

        self.data["videos"][video_id] = {
            "video_id": video_id,
            "framework": framework,
            "shop": shop,
            "shot_sequence": list(shot_sequence),
            "used_ts": ts,
            "used_at": fmt_ts(ts),
            "bgm_track_id": bgm_track_id or "none",
            "title_vi": title_vi,
        }

        for sid in dict.fromkeys(shot_sequence):
            r = (shot_roles or {}).get(sid, "")
            entry = self._ensure_shot_entry(sid, role=r)
            if video_id not in entry["videos_used"]:
                entry["videos_used"].append(video_id)
            if framework and framework not in entry["frameworks_used"]:
                entry["frameworks_used"].append(framework)
            if shop and shop not in entry["shops_used"]:
                entry["shops_used"].append(shop)
            if entry["last_used_ts"] is None or ts > float(entry["last_used_ts"]):
                entry["last_used_ts"] = ts
            self._recompute_effective(entry)

        for a, b in zip(shot_sequence[:-1], shot_sequence[1:]):
            pk = f"{a}->{b}"
            vids = self.data["adjacent_pairs"].setdefault(pk, [])
            if video_id not in vids:
                vids.append(video_id)

        if bgm_track_id and bgm_track_id.lower() != "none" and not already:
            self.data["bgm_history"].append(
                {"track_id": bgm_track_id, "video_id": video_id, "used_ts": ts, "used_at": fmt_ts(ts)}
            )

        hk = _norm_text_key(hook_sentence)
        if hk:
            self.data["hook_sentences"][hk] = video_id
        tk = _norm_text_key(title_vi)
        if tk:
            self.data["titles"][tk] = video_id

        if save:
            self.save()
