#!/usr/bin/env python3
"""
Global Cross-Lane SHA-256 Clip Usage Ledger, Anti-Dedup Policy Gate,
Physical Micro-Variation Engine, and Ammo-Linked Auto-Brake
(`engine/clip_usage_ledger.py`).

Boss-Approved TikTok Shop VN / Douyin E-Commerce Anti-Deduplication Rules (2026-12-22):
  1. Per-Slot Lifetime Usage Caps & Cooldowns (weighted by platform dedup risk):
     - S1 `01_hook_pain`       (0-4s, ~60% weight): max 2 uses lifetime, >= 7d cooldown
     - S2 `02_action_demo`     (mid proof, ~15%)  : max 3 uses lifetime, >= 3d cooldown
     - S3 `03_proof_result`    (result, ~10%)     : max 3 uses lifetime, >= 3d cooldown
     - S4 `04_product_closeup` (B-roll, ~10%)     : max 4 uses lifetime, >= 2d cooldown
     - S5 `05_ending_packshot` (ending, ~5-15%)   : max 3 uses lifetime, >= 3d cooldown
       * Static 1-file packshots (`packshot_vn.mp4`) are HARD-BANNED; S5 uses dynamic
         handheld shots from S4/S3/S2 + live native product card overlay.
  2. Global Per-Clip Lifetime Ceiling: max 4 total uses across ALL slots combined.
  3. Whole-Video Combo Uniqueness (Cross-Lane A + B):
     - Any 2 videos of the same SKU may share AT MOST 1 clip (<= 20% overlap on 5 slots).
     - Adjacent ordered clip pairs (A -> B) may NEVER repeat within the same SKU.
  4. Physical Anti-Dedup Micro-Variation on Reuse (use_index >= 1):
     - Start-offset shift (>= 1.2s on S1 or climax-tail window when borrowing S2/S3 -> S1)
     - Imperceptible speed jitter (0.97x / 1.04x / 1.07x), crop-zoom (106-112%),
       off-center crop anchor, subtle RGB/hue shift, 100% original audio strip, and
       `-map_metadata -1`.
  5. Ammo-Linked Auto-Brake:
     - Tracks live eligible clips & remaining safe videos per SKU; automatically brakes
       production and flags `WF24B` harvesting when clean ammo runs low.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import time
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
LEDGER_PATH = ROOT / "config" / "clip_usage_ledger.json"
LOCK_PATH = ROOT / "config" / "clip_usage_ledger.lock"
RSI_BLACKLIST_PATH = ROOT / "config" / "rsi_clip_blacklist.json"

VN_TZ = timezone(timedelta(hours=7))

SLOT_KEYS: tuple[str, ...] = (
    "01_hook_pain",
    "02_action_demo",
    "03_proof_result",
    "04_product_closeup",
    "05_ending_packshot",
)

SLOT_LIMITS: dict[str, dict[str, float | int]] = {
    "01_hook_pain": {"max_uses": 2, "cooldown_days": 7.0},
    "02_action_demo": {"max_uses": 3, "cooldown_days": 3.0},
    "03_proof_result": {"max_uses": 3, "cooldown_days": 3.0},
    "04_product_closeup": {"max_uses": 4, "cooldown_days": 2.0},
    "05_ending_packshot": {"max_uses": 3, "cooldown_days": 3.0},
}

MAX_LIFETIME_TOTAL_USES: int = 4
MAX_SHARED_CLIPS_PER_VIDEO: int = 1
BANNED_STATIC_CLIP_NAMES: frozenset[str] = frozenset({
    "packshot_vn.mp4",
    "packshot_static.mp4",
    "static_packshot.mp4",
})

# Slot borrowing order (unlocks S1 Result-First hooks from S2/S3 & dynamic handheld endings for S5)
ALLOWED_SOURCE_SLOTS: dict[str, tuple[str, ...]] = {
    "01_hook_pain": ("01_hook_pain", "02_action_demo", "03_proof_result"),
    "02_action_demo": ("02_action_demo", "03_proof_result", "04_product_closeup"),
    "03_proof_result": ("03_proof_result", "02_action_demo", "04_product_closeup"),
    "04_product_closeup": ("04_product_closeup", "03_proof_result", "02_action_demo"),
    "05_ending_packshot": ("04_product_closeup", "03_proof_result", "02_action_demo", "05_ending_packshot"),
}

_HASH_CACHE: dict[tuple[str, int, int], str] = {}


def normalize_slot(slot: str) -> str:
    s = str(slot or "").strip().lower()
    if s in ("05_cta_final", "05_ending", "cta", "ending", "packshot"):
        return "05_ending_packshot"
    if s in ("01_hook", "hook", "s1"):
        return "01_hook_pain"
    if s in ("02_demo", "demo", "s2"):
        return "02_action_demo"
    if s in ("03_proof", "proof", "s3"):
        return "03_proof_result"
    if s in ("04_closeup", "closeup", "s4"):
        return "04_product_closeup"
    return slot if slot in SLOT_LIMITS else "02_action_demo"


def is_banned_static_clip(clip_path: str | Path) -> bool:
    return Path(clip_path).name.lower() in BANNED_STATIC_CLIP_NAMES


# ---------------------------------------------------------------------------
# Engineering RSI Persistent Cross-Factory Clip Quarantine & Auto-Blacklist
# ---------------------------------------------------------------------------
SEVERE_CLIP_VETO_CODES: frozenset[str] = frozenset({
    "WRONG_PRODUCT",
    "PRICE_MISMATCH",
    "THIRD_PARTY_WATERMARK_OR_PHONE",
    "AI_GENERATED_CLIP",
})


def load_rsi_blacklist(path: Path | None = None) -> dict[str, Any]:
    p = path or RSI_BLACKLIST_PATH
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("skus", {})
                d.setdefault("global", {"sha256s": {}, "filenames": {}, "source_prefixes": {}})
                return d
        except Exception:
            pass
    return {
        "version": "1.0",
        "updated_at": "",
        "global": {"sha256s": {}, "filenames": {}, "source_prefixes": {}},
        "skus": {},
    }


def _save_rsi_blacklist(data: dict[str, Any], path: Path | None = None) -> None:
    p = path or RSI_BLACKLIST_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN")
    tmp = p.with_name(f"{p.stem}.{os.getpid()}.{uuid4().hex[:6]}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(p)
    finally:
        tmp.unlink(missing_ok=True)


def _ensure_bl_bucket(data: dict[str, Any], sku: str) -> dict[str, Any]:
    if sku == "*":
        b = data.setdefault("global", {})
    else:
        b = data.setdefault("skus", {}).setdefault(sku, {})
    b.setdefault("sha256s", {})
    b.setdefault("filenames", {})
    b.setdefault("source_prefixes", {})
    b.setdefault("strikes", {})
    return b


def is_rsi_blacklisted_clip(
    sku: str,
    clip_path: str | Path,
    sha256: str = "",
    blacklist_data: dict[str, Any] | None = None,
    path: Path | None = None,
) -> tuple[bool, str]:
    """Check persistent RSI clip quarantine across sha256, filename, and contaminated source-video prefix."""
    data = blacklist_data if blacklist_data is not None else load_rsi_blacklist(path)
    nm = Path(clip_path).name.lower()
    buckets = [data.get("global") or {}, (data.get("skus") or {}).get(sku) or {}]
    for b in buckets:
        if sha256 and sha256 in (b.get("sha256s") or {}):
            info = b["sha256s"][sha256]
            return True, f"sha:{info.get('reason', 'quarantined') if isinstance(info, dict) else info}"
        if nm in (b.get("filenames") or {}):
            info = b["filenames"][nm]
            return True, f"file:{info.get('reason', 'quarantined') if isinstance(info, dict) else info}"
        for pref, info in (b.get("source_prefixes") or {}).items():
            if pref and pref.lower() in nm:
                why = info.get("reason", "quarantined") if isinstance(info, dict) else info
                return True, f"prefix({pref}):{why}"
    return False, ""


def blacklist_clip(
    sku: str,
    *,
    clip_path: str | Path = "",
    sha256: str = "",
    source_prefix: str = "",
    reason: str = "rsi_quarantine",
    actor: str = "rsi_auto",
    path: Path | None = None,
) -> dict[str, Any]:
    """Permanently quarantine a bad clip or contaminated raw-video prefix across all factories."""
    data = load_rsi_blacklist(path)
    b = _ensure_bl_bucket(data, sku)
    entry = {
        "reason": reason[:220],
        "actor": actor,
        "ts_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN"),
    }
    if sha256:
        b["sha256s"][sha256] = entry
    if clip_path:
        nm = Path(clip_path).name.lower()
        if nm:
            b["filenames"][nm] = entry
        if not sha256 and Path(clip_path).exists():
            try:
                b["sha256s"][clip_sha256(clip_path)] = entry
            except Exception:
                pass
    if source_prefix:
        b["source_prefixes"][source_prefix.lower().strip()] = entry
    _save_rsi_blacklist(data, path)
    return entry


def record_audit_veto_strike(
    sku: str,
    clips: list[Any],
    l0_vetoes: list[Any],
    *,
    bad_frames: list[int] | set[int] | None = None,
    summary_text: str = "",
    video_file: str = "",
    strike_threshold: int = 2,
    path: Path | None = None,
) -> list[str]:
    """Record persistent L0 audit strikes for suspect source clips and auto-quarantine repeat offenders.
    Returns list of newly quarantined clip filenames.
    """
    codes: list[str] = []
    for v in (l0_vetoes or []):
        c = (v.get("code") if isinstance(v, dict) else str(v)) or ""
        if c:
            codes.append(str(c).upper())
    severe = [c for c in codes if c in SEVERE_CLIP_VETO_CODES]
    if not severe or not clips:
        return []

    # Map bad_frames (1..12) to clip indices; also parse frame hints from VLM summary_text (e.g. 尾帧#12 / 第9帧)
    n_clips = len(clips)
    inferred_frames: list[int] = list(bad_frames or [])
    if not inferred_frames and summary_text:
        for m in re.findall(r"(?:尾帧|第|帧)\s*#?\s*(\d{1,2})", str(summary_text)):
            fi = int(m)
            if 1 <= fi <= 12:
                inferred_frames.append(fi)
        if not inferred_frames and any(k in str(summary_text) for k in ("尾帧", "末尾", "最后1帧", "最后一帧")):
            inferred_frames.append(12)

    target_indices: set[int] = set()
    if inferred_frames:
        for bf in inferred_frames:
            try:
                f_i = max(1, min(12, int(bf)))
                ci = min(n_clips - 1, int((f_i - 1) * n_clips / 12.0))
                target_indices.add(ci)
            except Exception:
                pass
    if not target_indices:
        if any(c in ("PRICE_MISMATCH", "PERSISTENT_CORNER_CARD_OCCLUSION") for c in severe):
            target_indices = {n_clips - 1} if n_clips >= 1 else {0}
        else:
            target_indices = {0, 1} if n_clips >= 2 else {0}

    data = load_rsi_blacklist(path)
    b = _ensure_bl_bucket(data, sku)
    newly_banned: list[str] = []
    reason = f"auto_strike({','.join(sorted(set(severe)))})"
    now_s = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN")

    for idx in sorted(target_indices):
        item = clips[idx]
        cpath = Path(item["path"]) if isinstance(item, dict) and item.get("path") else Path(str(item))
        nm = cpath.name.lower()
        if not nm:
            continue
        st = b["strikes"].get(nm) or {"count": 0, "codes": [], "videos": []}
        st["count"] = int(st.get("count") or 0) + 1
        st["codes"] = sorted(set(st.get("codes") or []) | set(severe))
        if video_file and video_file not in (st.get("videos") or []):
            st["videos"] = (st.get("videos") or [])[-9:] + [video_file]
        st["last_ts_vn"] = now_s
        b["strikes"][nm] = st
        if st["count"] >= max(1, int(strike_threshold)) and nm not in b["filenames"]:
            entry = {"reason": f"{reason} x{st['count']}", "actor": "rsi_auto_strike", "ts_vn": now_s}
            b["filenames"][nm] = entry
            if cpath.exists():
                try:
                    b["sha256s"][clip_sha256(cpath)] = entry
                except Exception:
                    pass
            newly_banned.append(nm)

    _save_rsi_blacklist(data, path)
    return newly_banned


def clip_sha256(clip_path: str | Path) -> str:
    """Fast deterministic content SHA-256 fingerprint (<1ms/file even for large MP4s).
    Hashes full bytes for files <= 512KB, or exact byte size + head/mid/tail 128KB slices
    for larger MP4s — 100% invariant to renaming/copying and instant across 2,500+ clips.
    """
    p = Path(clip_path)
    st = p.stat()
    key = (str(p.resolve()), st.st_size, st.st_mtime_ns)
    cached = _HASH_CACHE.get(key)
    if cached:
        return cached
    h = hashlib.sha256()
    size = st.st_size
    chunk = 131072  # 128 KB
    with p.open("rb") as fh:
        if size <= chunk * 4:
            h.update(fh.read())
        else:
            h.update(f"fp3:{size}:".encode("ascii"))
            h.update(fh.read(chunk))
            fh.seek(max(0, (size // 2) - (chunk // 2)))
            h.update(fh.read(chunk))
            fh.seek(max(0, size - chunk))
            h.update(fh.read(chunk))
    digest = h.hexdigest()
    _HASH_CACHE[key] = digest
    return digest


@contextmanager
def _ledger_lock(timeout_s: float = 15.0):
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fh = LOCK_PATH.open("a+b")
    locked = False
    deadline = time.time() + timeout_s
    try:
        if os.name == "nt":
            import msvcrt

            while True:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.time() >= deadline:
                        raise TimeoutError(f"Could not acquire lock on {LOCK_PATH}")
                    time.sleep(0.05)
        yield
    finally:
        if locked and os.name == "nt":
            import msvcrt

            try:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        fh.close()


def _empty_ledger() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "updated_at": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN"),
        "rules": {
            "slot_limits": SLOT_LIMITS,
            "max_lifetime_total_uses": MAX_LIFETIME_TOTAL_USES,
            "max_shared_clips_per_video": MAX_SHARED_CLIPS_PER_VIDEO,
            "banned_static_clip_names": sorted(BANNED_STATIC_CLIP_NAMES),
        },
        "skus": {},
    }


def load_ledger() -> dict[str, Any]:
    if not LEDGER_PATH.exists():
        return _empty_ledger()
    try:
        data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "skus" in data:
            return data
    except Exception:
        pass
    return _empty_ledger()


def _save_ledger_unlocked(data: dict[str, Any]) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN")
    data["rules"] = {
        "slot_limits": SLOT_LIMITS,
        "max_lifetime_total_uses": MAX_LIFETIME_TOTAL_USES,
        "max_shared_clips_per_video": MAX_SHARED_CLIPS_PER_VIDEO,
        "banned_static_clip_names": sorted(BANNED_STATIC_CLIP_NAMES),
    }
    tmp = LEDGER_PATH.with_suffix(f".{uuid4().hex}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(LEDGER_PATH)
    finally:
        tmp.unlink(missing_ok=True)


def check_clip_eligibility(
    sku: str,
    clip_path: str | Path,
    target_slot: str,
    ledger_data: dict[str, Any] | None = None,
    now_ts: float | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """Return (eligible, reason, info_dict) enforcing per-slot cap, total cap, static ban & cooldown."""
    slot = normalize_slot(target_slot)
    p = Path(clip_path)
    if is_banned_static_clip(p):
        return False, "banned_static_packshot", {"sha256": "", "total_uses": 999, "slot_uses": 999, "days_since": 0.0}
    bl_hit, bl_why = is_rsi_blacklisted_clip(sku, p)
    if bl_hit:
        return False, f"rsi_blacklisted:{bl_why}", {"sha256": "", "total_uses": 999, "slot_uses": 999, "days_since": 0.0}
    if not p.exists():
        return False, "missing_file", {"sha256": "", "total_uses": 0, "slot_uses": 0, "days_since": 999.0}

    h = clip_sha256(p)
    bl_hit2, bl_why2 = is_rsi_blacklisted_clip(sku, p, sha256=h)
    if bl_hit2:
        return False, f"rsi_blacklisted:{bl_why2}", {"sha256": h, "total_uses": 999, "slot_uses": 999, "days_since": 0.0}
    data = ledger_data if ledger_data is not None else load_ledger()
    sku_rec = (data.get("skus") or {}).get(sku) or {}
    rec = (sku_rec.get("clips") or {}).get(h)
    now_t = time.time() if now_ts is None else float(now_ts)

    if not rec:
        return True, "virgin", {"sha256": h, "total_uses": 0, "slot_uses": 0, "days_since": 999.0}

    total_uses = int(rec.get("total_uses") or 0)
    slot_uses = int((rec.get("slot_uses") or {}).get(slot) or 0)
    last_ts = float(rec.get("last_used_ts") or 0.0)
    days_since = (now_t - last_ts) / 86400.0 if last_ts > 0 else 999.0
    lim = SLOT_LIMITS[slot]
    info = {
        "sha256": h,
        "total_uses": total_uses,
        "slot_uses": slot_uses,
        "days_since": round(days_since, 2),
    }

    if total_uses >= MAX_LIFETIME_TOTAL_USES:
        return False, f"retired_total_cap({total_uses}/{MAX_LIFETIME_TOTAL_USES})", info
    if slot_uses >= int(lim["max_uses"]):
        return False, f"retired_{slot}_cap({slot_uses}/{lim['max_uses']})", info
    if total_uses >= 1 and days_since < float(lim["cooldown_days"]):
        return False, f"cooldown({days_since:.1f}d<{lim['cooldown_days']:.0f}d)", info
    return True, "eligible_reusable", info


def check_video_combo_dedup(
    sku: str,
    clip_hashes: list[str],
    ledger_data: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Ensure a 5-slot clip combination has:
    - zero duplicate clips inside the same video
    - <= MAX_SHARED_CLIPS_PER_VIDEO (1) shared clip with ANY historical video of the same SKU
    - zero repeated adjacent ordered pairs (A -> B) across historical videos of the same SKU.
    """
    if len(set(clip_hashes)) != len(clip_hashes):
        return False, "duplicate_clip_within_video"
    data = ledger_data if ledger_data is not None else load_ledger()
    videos = ((data.get("skus") or {}).get(sku) or {}).get("videos") or []
    cand_set = set(clip_hashes)
    cand_pairs = set(zip(clip_hashes, clip_hashes[1:]))
    for v in videos:
        vh = v.get("clip_hashes") or []
        if not vh:
            continue
        shared = len(cand_set & set(vh))
        if shared > MAX_SHARED_CLIPS_PER_VIDEO:
            return False, f"overlap={shared}>{MAX_SHARED_CLIPS_PER_VIDEO} with {v.get('video_file', '?')}"
        hist_pairs = set(zip(vh, vh[1:]))
        if cand_pairs & hist_pairs:
            return False, f"repeated_adjacent_pair with {v.get('video_file', '?')}"
    return True, "combo_unique"


def compute_physical_dedup_spec(
    clip_hash: str,
    use_index: int,
    target_slot: str,
    src_dur: float,
    target_dur: float,
    borrowed_from_slot: str = "",
) -> dict[str, Any]:
    """Build deterministic physical anti-dedup FFmpeg transform parameters for a clip.
    - use_index == 0 (virgin): raw clean framing (or climax-tail offset if borrowed S2/S3 -> S1)
    - use_index >= 1 (reused after cooldown): start-offset shift (>=1.2s on S1), micro speed
      jitter, 106-112% dynamic crop-zoom, off-center crop anchor, and subtle RGB/hue shift.
    """
    slot = normalize_slot(target_slot)
    u = max(0, int(use_index))
    h_int = int(clip_hash[:8], 16) if len(clip_hash) >= 8 else 12345
    seed = h_int + u * 7919
    headroom = max(0.0, float(src_dur) - float(target_dur) - 0.15)

    # 1) Start offset: shift timeline sampling point so keyframe pHashes never align
    if borrowed_from_slot in ("02_action_demo", "03_proof_result") and slot == "01_hook_pain" and headroom >= 1.2:
        # Result-First Hook: jump straight into the payoff/climax portion of the demo/proof clip!
        base_ss = max(1.2, headroom * (0.65 if u == 0 else 0.25))
    elif u == 0:
        base_ss = 0.12 if src_dur > target_dur + 0.35 else (0.05 if src_dur > 1.5 else 0.0)
    else:
        min_shift = 1.25 if slot == "01_hook_pain" else 0.85
        desired = min_shift * u + ((seed % 7) * 0.11)
        base_ss = min(headroom, desired) if headroom > 0.25 else (0.18 if src_dur > 1.5 else 0.0)

    # 2) Micro speed jitter (imperceptible to viewers, breaks fixed-interval frame sampling!)
    speed_choices = (1.0, 1.04, 1.07, 0.97, 1.05)
    speed_factor = 1.0 if u == 0 else speed_choices[(u + (seed % 4)) % len(speed_choices)]
    if speed_factor == 1.0 and u >= 1:
        speed_factor = 1.04

    # 3) Dynamic crop-zoom (106-112% on reuse) + off-center crop anchor
    zoom_scale = 1.03 if u == 0 else round(1.06 + ((seed % 7) * 0.01), 2)  # 1.06 .. 1.12
    crop_x_frac = 0.50 if u == 0 else round(0.42 + ((seed % 9) * 0.02), 2)  # 0.42 .. 0.58
    crop_y_frac = 0.50 if u == 0 else round(0.44 + (((seed >> 3) % 7) * 0.02), 2)

    # 4) Subtle RGB/hue micro-grading (breaks pixel-level MD5/pHash without looking filtered)
    contrast = 1.02 if u == 0 else round(1.03 + ((seed % 4) * 0.01), 2)
    saturation = 1.04 if u == 0 else round(1.04 + (((seed >> 2) % 5) * 0.015), 3)
    brightness = 0.0 if u == 0 else round((((seed >> 4) % 5) - 2) * 0.008, 3)
    hue_deg = 0.0 if u == 0 else round((((seed >> 6) % 7) - 3) * 0.85, 2)

    return {
        "use_index": u,
        "is_reused": u >= 1,
        "start_offset_s": round(max(0.0, base_ss), 2),
        "speed_factor": speed_factor,
        "zoom_scale": zoom_scale,
        "crop_x_frac": crop_x_frac,
        "crop_y_frac": crop_y_frac,
        "contrast": contrast,
        "saturation": saturation,
        "brightness": brightness,
        "hue_deg": hue_deg,
        "strip_audio": True,
        "strip_metadata": True,
    }


def record_video_usage(
    sku: str,
    lane: str,
    video_file: str,
    slot_clip_pairs: list[tuple[str, str | Path]],
    recorded_ts: float | None = None,
) -> dict[str, Any]:
    """Atomically record an APPROVED video's 5 clips into the cross-lane SHA-256 ledger."""
    now_t = time.time() if recorded_ts is None else float(recorded_ts)
    now_str = datetime.fromtimestamp(now_t, VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN")

    resolved: list[tuple[str, str, str]] = []
    for raw_slot, cpath in slot_clip_pairs:
        slot = normalize_slot(raw_slot)
        p = Path(cpath)
        if not p.exists():
            continue
        resolved.append((slot, clip_sha256(p), p.name))

    if not resolved:
        return {"recorded": False, "reason": "no_existing_clips"}

    with _ledger_lock():
        data = load_ledger()
        sku_rec = data.setdefault("skus", {}).setdefault(sku, {"clips": {}, "videos": []})
        # Idempotent guard: never double-record the exact same video filename!
        if any(v.get("video_file") == video_file for v in sku_rec.get("videos") or []):
            return {"recorded": False, "reason": "already_recorded", "video_file": video_file}

        clip_hashes: list[str] = []
        slots: list[str] = []
        clip_names: list[str] = []
        for slot, h, name in resolved:
            clip_hashes.append(h)
            slots.append(slot)
            clip_names.append(name)
            crec = sku_rec.setdefault("clips", {}).setdefault(
                h,
                {
                    "sha256": h,
                    "sample_name": name,
                    "total_uses": 0,
                    "slot_uses": {},
                    "last_used_ts": 0.0,
                    "last_used_at": "",
                    "last_slot_ts": {},
                    "videos": [],
                    "retired": False,
                },
            )
            crec["sample_name"] = name
            crec["total_uses"] = int(crec.get("total_uses") or 0) + 1
            su = crec.setdefault("slot_uses", {})
            su[slot] = int(su.get(slot) or 0) + 1
            if now_t >= float(crec.get("last_used_ts") or 0.0):
                crec["last_used_ts"] = round(now_t, 2)
                crec["last_used_at"] = now_str
            lst = crec.setdefault("last_slot_ts", {})
            lst[slot] = round(max(now_t, float(lst.get(slot) or 0.0)), 2)
            if video_file not in crec.setdefault("videos", []):
                crec["videos"].append(video_file)
            crec["retired"] = crec["total_uses"] >= MAX_LIFETIME_TOTAL_USES

        sku_rec.setdefault("videos", []).append(
            {
                "video_file": video_file,
                "lane": lane,
                "recorded_at": now_str,
                "recorded_ts": round(now_t, 2),
                "clip_hashes": clip_hashes,
                "slots": slots,
                "clip_names": clip_names,
            }
        )
        _save_ledger_unlocked(data)
        return {"recorded": True, "video_file": video_file, "clips_recorded": len(resolved)}


def get_sku_ammo_health(
    sku: str,
    shot_bank_dir: str | Path | None = None,
    ledger_data: dict[str, Any] | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Measure live non-retired, off-cooldown clip ammo & auto-brake verdict for one SKU."""
    sb = Path(shot_bank_dir) if shot_bank_dir else (ROOT / "products" / sku / "shot_bank")
    data = ledger_data if ledger_data is not None else load_ledger()
    now_t = time.time() if now_ts is None else float(now_ts)

    unique_files: dict[str, tuple[str, Path]] = {}
    raw_slot_counts: dict[str, int] = {s: 0 for s in SLOT_KEYS}
    for s in SLOT_KEYS:
        sdir = sb / s
        if not sdir.exists():
            continue
        for f in sorted(sdir.glob("*.mp4")):
            if is_banned_static_clip(f):
                continue
            raw_slot_counts[s] += 1
            try:
                h = clip_sha256(f)
                if h not in unique_files:
                    unique_files[h] = (s, f)
            except Exception:
                continue

    virgin = 0
    retired = 0
    cooldown_wait = 0
    eligible_s1 = 0
    eligible_s5 = 0
    eligible_any = 0
    total_remaining_uses = 0
    s1_remaining_uses = 0

    for h, (src_slot, fpath) in unique_files.items():
        # Check general eligibility in its native slot (or S4 if native is S5)
        ok_native, reason_native, info = check_clip_eligibility(sku, fpath, src_slot, data, now_t)
        tu = int(info["total_uses"])
        if tu == 0:
            virgin += 1
        if tu >= MAX_LIFETIME_TOTAL_USES:
            retired += 1
        else:
            total_remaining_uses += max(0, MAX_LIFETIME_TOTAL_USES - tu)

        if ok_native:
            eligible_any += 1
        elif reason_native.startswith("cooldown"):
            cooldown_wait += 1

        if src_slot in ALLOWED_SOURCE_SLOTS["01_hook_pain"]:
            ok_s1, _, info_s1 = check_clip_eligibility(sku, fpath, "01_hook_pain", data, now_t)
            if ok_s1:
                eligible_s1 += 1
            s1_rem = max(0, min(int(SLOT_LIMITS["01_hook_pain"]["max_uses"]) - int(info_s1["slot_uses"]), MAX_LIFETIME_TOTAL_USES - tu))
            s1_remaining_uses += s1_rem

        if src_slot in ALLOWED_SOURCE_SLOTS["05_ending_packshot"]:
            ok_s5, _, _ = check_clip_eligibility(sku, fpath, "05_ending_packshot", data, now_t)
            if ok_s5:
                eligible_s5 += 1

    safe_now = min(eligible_s1, eligible_s5, eligible_any // 5)
    safe_lifetime = min(s1_remaining_uses, total_remaining_uses // 5)
    return {
        "sku": sku,
        "total_unique_clips": len(unique_files),
        "raw_slot_counts": raw_slot_counts,
        "virgin_clips": virgin,
        "eligible_any_now": eligible_any,
        "eligible_s1_now": eligible_s1,
        "eligible_s5_now": eligible_s5,
        "cooldown_clips": cooldown_wait,
        "retired_clips": retired,
        "safe_videos_now": safe_now,
        "safe_videos_lifetime": safe_lifetime,
        "auto_brake": safe_now < 1,
        "needs_harvest": safe_now < 10,
    }


def _parse_ts(ts_str: str) -> float:
    s = str(ts_str or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(s[:19], fmt)
            return dt.replace(tzinfo=VN_TZ).timestamp()
        except Exception:
            continue
    return time.time()


def _find_clip_in_bank(sku: str, clip_name: str) -> Path | None:
    sb = ROOT / "products" / sku / "shot_bank"
    for s in SLOT_KEYS:
        cand = sb / s / clip_name
        if cand.exists():
            return cand
    return None


def bootstrap_from_existing_outputs() -> dict[str, int]:
    """One-time safe seed from ALREADY-APPROVED Lane A (elite_manifest) & Lane B (wf17c) videos."""
    stats = {"lane_a_seeded": 0, "lane_b_seeded": 0, "skipped_existing": 0}

    # 1) Seed Lane B (WF17C passed JSON records)
    wf17c_root = Path("D:/CodexProjects/ChatGPT/精选/wf17c")
    if wf17c_root.exists():
        for jf in sorted(wf17c_root.rglob("*.json")):
            try:
                d = json.loads(jf.read_text(encoding="utf-8-sig"))
                if not d.get("passed"):
                    continue
                sku = str(d.get("sku") or jf.parent.name)
                vfile = Path(str(d.get("path") or jf.with_suffix(".mp4"))).name
                clips = d.get("clips") or []
                if len(clips) != 5:
                    continue
                pairs = [(SLOT_KEYS[i], clips[i]) for i in range(5)]
                day_s = str(d.get("day") or "")
                ts = (
                    datetime.strptime(day_s, "%Y%m%d").replace(hour=12, tzinfo=VN_TZ).timestamp()
                    if len(day_s) == 8 and day_s.isdigit()
                    else jf.stat().st_mtime
                )
                res = record_video_usage(sku, "lane_b_codex", vfile, pairs, recorded_ts=ts)
                if res.get("recorded"):
                    stats["lane_b_seeded"] += 1
                else:
                    stats["skipped_existing"] += 1
            except Exception:
                continue

    # 2) Seed Lane A (WF17 elite_v3/elite_manifest.json approved items)
    products_dir = ROOT / "products"
    if products_dir.exists():
        for mf in sorted(products_dir.glob("*/elite_v3/elite_manifest.json")):
            try:
                sku = mf.parent.parent.name
                m = json.loads(mf.read_text(encoding="utf-8"))
                ts = _parse_ts(m.get("generated_at") or "")
                for rec in m.get("approved") or []:
                    vfile = str(rec.get("file") or "")
                    cnames = rec.get("clips") or []
                    if not vfile or len(cnames) < 5:
                        continue
                    pairs: list[tuple[str, str | Path]] = []
                    for i, cn in enumerate(cnames[:5]):
                        p = Path(cn) if Path(cn).exists() else _find_clip_in_bank(sku, Path(str(cn)).name)
                        if p and p.exists():
                            pairs.append((SLOT_KEYS[i], p))
                    if len(pairs) == 5:
                        res = record_video_usage(sku, "lane_a_ag", vfile, pairs, recorded_ts=ts)
                        if res.get("recorded"):
                            stats["lane_a_seeded"] += 1
                        else:
                            stats["skipped_existing"] += 1
            except Exception:
                continue

    return stats


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Global Cross-Lane SHA-256 Clip Usage Ledger CLI")
    ap.add_argument("--bootstrap", action="store_true", help="Seed ledger from existing approved Lane A/B videos")
    ap.add_argument("--report", action="store_true", help="Print live ammo health across all SKUs")
    args = ap.parse_args()
    if args.bootstrap:
        print("BOOTSTRAP:", json.dumps(bootstrap_from_existing_outputs(), ensure_ascii=False))
    if args.report or not args.bootstrap:
        data = load_ledger()
        print(f"=== GLOBAL CLIP USAGE LEDGER AMMO REPORT ({LEDGER_PATH}) ===")
        for sku_dir in sorted((ROOT / "products").iterdir()):
            sb = sku_dir / "shot_bank"
            if not sb.exists():
                continue
            h = get_sku_ammo_health(sku_dir.name, sb, data)
            if h["total_unique_clips"] == 0 and sku_dir.name not in ("nano_hair_remover_vn", "volume_magic_comb_vn", "pu_lotion_applicator_vn"):
                continue
            flag = "BRAKE" if h["auto_brake"] else ("LOW_HARVEST" if h["needs_harvest"] else "HEALTHY")
            print(
                f"  {sku_dir.name:26s} | unique={h['total_unique_clips']:4d} virgin={h['virgin_clips']:4d} "
                f"eligS1={h['eligible_s1_now']:3d} eligS5={h['eligible_s5_now']:3d} cd={h['cooldown_clips']:2d} ret={h['retired_clips']:2d} "
                f"| safeNow={h['safe_videos_now']:3d} safeLife={h['safe_videos_lifetime']:3d} [{flag}]"
            )
