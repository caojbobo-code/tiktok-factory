#!/usr/bin/env python3
"""Shared Code-Level Isolation Guard for Dual-Agent Race (`[Codex]` vs `[AG]`) & In-Transit SKUs.

Every write workflow (`guardrails`, `wf12`, `wf9g`, `wf9i`, `wf19d`, `wf6c`, `wf5`, `wf3`) imports
this module so Codex's registered bundles, promotions, new links, and active-race member products
(plus in-transit SKUs like `#14` `1739046797641680270`) are strictly excluded at runtime.

FAIL-CLOSED POLICY:
If `config/new_link_horse_race.json` or `config/in_transit_preorder_skus.json` cannot be read or
parsed (e.g., partial write / transient I/O error), guards FAIL CLOSED (return True + explicit
error reason + stderr warning) so write workflows pause safely instead of leaking past isolation.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RACE_CFG_PATH = ROOT / "config" / "new_link_horse_race.json"
IN_TRANSIT_CFG_PATH = ROOT / "config" / "in_transit_preorder_skus.json"
VN_TZ = timezone(timedelta(hours=7))

# Baseline fallback IDs in case JSON is temporarily unreadable mid-write
FALLBACK_CODEX_IDS = {
    "1739153086755603854",  # C02 Bundle ID
    "7720186255975204616",  # [Codex] C02 Clean 7D Promotion ID
}
FALLBACK_CODEX_MEMBER_PIDS = {
    "1738679748299097486",  # C02 Dishcloth member
    "1739046218178463118",  # C02 Magic Eraser member
}
FALLBACK_CODEX_TOKENS = (
    "[codex]",
    "c02 clean 7d",
    "miếng chà kính c02",
)
FALLBACK_IN_TRANSIT_PIDS = {
    "1739046797641680270",  # #14 Crevice Brush
    "1739046736000812430",  # #04 PU Lotion Puff
    "1739046700630050190",  # #07 Y Peeler
    "1739046694427854222",  # #06 Volume Comb
}


def _read_json_strict(path: Path) -> tuple[dict | None, str | None]:
    """Return (dict, None) on valid JSON object, or (None, error_msg) on missing/corrupt/unreadable file."""
    if not path.exists():
        return None, f"missing:{path.name}"
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None, f"invalid_root_type:{path.name}"
        return data, None
    except Exception as exc:
        return None, f"read_error:{path.name}:{exc}"


def _serialize_target(target: Any) -> str:
    """Safely normalize any target (str, int, dict, list, tuple, set) into lowercase search text."""
    if target is None:
        return ""
    if isinstance(target, (set, frozenset)):
        norm = sorted(_serialize_target(x) for x in target)
        return json.dumps(norm, ensure_ascii=False).lower()
    if isinstance(target, (dict, list, tuple)):
        def _default(obj: Any):
            if isinstance(obj, (set, frozenset)):
                return sorted(str(x) for x in obj)
            return str(obj)
        return json.dumps(target, ensure_ascii=False, default=_default).lower()
    return str(target).strip().lower()


def _parse_vn_dt(s: str | None) -> datetime | None:
    raw = str(s or "").strip()[:16]
    if not raw:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:len(fmt) + 2], fmt).replace(tzinfo=VN_TZ)
        except Exception:
            continue
    return None


def _bundle_is_active_or_scheduled(bundle: dict, now_vn: datetime | None = None) -> bool:
    st = str(bundle.get("status") or "").lower()
    if st in ("ended", "cancelled", "retired"):
        return False
    now_vn = now_vn or datetime.now(VN_TZ)
    end_dt = _parse_vn_dt(bundle.get("end_vn"))
    if end_dt is not None and now_vn > end_dt + timedelta(hours=1):
        return False
    return True


def load_codex_exclusions(now_vn: datetime | None = None) -> dict[str, Any]:
    """Dynamically load all Codex-owned asset IDs, tokens, and active-race member product IDs."""
    cfg, err = _read_json_strict(RACE_CFG_PATH)
    direct_ids: set[str] = set(FALLBACK_CODEX_IDS)
    tokens: set[str] = {t.lower() for t in FALLBACK_CODEX_TOKENS}
    active_member_pids: set[str] = set()

    if cfg is None:
        print(f"[CODEX_GUARD FAIL-CLOSED] Cannot read {RACE_CFG_PATH}: {err}", file=sys.stderr, flush=True)
        active_member_pids.update(FALLBACK_CODEX_MEMBER_PIDS)
        return {
            "direct_ids": direct_ids,
            "tokens": tokens,
            "active_member_pids": active_member_pids,
            "config_error": err,
        }

    codex_lane = ((cfg.get("lanes") or {}).get("codex") or {})
    prefix = str(codex_lane.get("campaign_prefix") or "[Codex]").strip().lower()
    if prefix:
        tokens.add(prefix)

    for b in (codex_lane.get("bundles") or []):
        if not isinstance(b, dict):
            continue
        for k in ("bundle_id", "promotion_id", "campaign_id", "product_id"):
            v = str(b.get(k) or "").strip()
            if v:
                direct_ids.add(v)
        for k in ("name", "promotion_name", "campaign_name"):
            v = str(b.get(k) or "").strip().lower()
            if v:
                tokens.add(v)
        if _bundle_is_active_or_scheduled(b, now_vn=now_vn):
            for mp in (b.get("member_product_ids") or []):
                mps = str(mp or "").strip()
                if mps:
                    active_member_pids.add(mps)

    for nl in (codex_lane.get("new_links") or []):
        if not isinstance(nl, dict):
            continue
        for k in ("product_id", "promotion_id", "campaign_id", "bundle_id"):
            v = str(nl.get(k) or "").strip()
            if v:
                direct_ids.add(v)
        for k in ("campaign_name", "promotion_name", "title_vi", "name"):
            v = str(nl.get(k) or "").strip().lower()
            if v:
                tokens.add(v)

    return {
        "direct_ids": direct_ids,
        "tokens": tokens,
        "active_member_pids": active_member_pids,
        "config_error": None,
    }


def is_codex_protected(
    target: Any,
    *,
    include_active_members: bool = False,
    now_vn: datetime | None = None,
) -> tuple[bool, str]:
    """Return (True, reason) if `target` belongs to Codex OR if isolation config cannot be read (fail-closed)."""
    if target is None:
        return False, ""
    blob = _serialize_target(target)
    if not blob:
        return False, ""

    excl = load_codex_exclusions(now_vn=now_vn)
    if excl.get("config_error"):
        return True, f"codex_guard_fail_closed:{excl['config_error']}"
    for did in sorted(excl["direct_ids"]):
        if did and did.lower() in blob:
            return True, f"codex_isolated_id:{did}"
    for tok in sorted(excl["tokens"]):
        if tok and tok in blob:
            return True, f"codex_isolated_token:{tok}"
    if include_active_members:
        for mpid in sorted(excl["active_member_pids"]):
            if mpid and mpid.lower() in blob:
                return True, f"codex_active_bundle_member_pid:{mpid}"
    return False, ""


def is_in_transit_protected(target: Any) -> tuple[bool, str]:
    """Return (True, reason) if `target` references any in-transit SKU OR if config is unreadable (fail-closed)."""
    if target is None:
        return False, ""
    blob = _serialize_target(target)
    if not blob:
        return False, ""

    cfg, err = _read_json_strict(IN_TRANSIT_CFG_PATH)
    if cfg is None:
        print(f"[IN_TRANSIT_GUARD FAIL-CLOSED] Cannot read {IN_TRANSIT_CFG_PATH}: {err}", file=sys.stderr, flush=True)
        return True, f"in_transit_guard_fail_closed:{err}"

    pids: set[str] = set(FALLBACK_IN_TRANSIT_PIDS)
    for pid in (cfg.get("hold_sample_product_ids") or []):
        if pid:
            pids.add(str(pid).strip())
    for item in (cfg.get("in_transit_hold_sample") or []):
        if isinstance(item, dict) and item.get("product_id"):
            pids.add(str(item["product_id"]).strip())
    for pid in sorted(pids):
        if pid and pid.lower() in blob:
            return True, f"in_transit_sku_protected:{pid}"
    return False, ""


def assert_not_codex_protected(
    target: Any,
    *,
    action: str = "write",
    include_active_members: bool = False,
) -> None:
    blocked, reason = is_codex_protected(target, include_active_members=include_active_members)
    if blocked:
        raise PermissionError(f"[CODEX ISOLATION GUARD] Blocked {action} on {target!r}: {reason}")
