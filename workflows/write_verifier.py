"""Unified Refresh-After-Write Re-Read Verification Gate (ORD_20261226_010 ⑤).

Enforces the Iron Law across all high-risk browser write classes:
  NEVER mark a write successful based on "button clicked" or transient toast alone.
  ALWAYS hard-reload the page, re-read persisted server state, and verify the delta/value matches expected!

Covers:
  1. Sample Approval (`verify_sample_approval_after_reload`)
  2. Budget / Target ROI Mutation (`verify_budget_or_roi_after_reload`)
  3. Product Listing Update (`verify_listing_after_reload`)
"""
from __future__ import annotations

import re
from typing import Any


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = re.sub(r"[^\d.\-]", "", str(val).replace(",", ""))
    if not s:
        return None
    try:
        return float(s)
    except Exception:
        return None


def verify_sample_approval_after_reload(
    before_tabs: dict[str, int | None],
    after_tabs: dict[str, int | None],
    claimed_approved: list[str],
    claimed_rejected: list[str] | None = None,
    remaining_pending_handles: set[str] | list[str] | None = None,
) -> tuple[bool, list[str], str]:
    """Verify sample approvals/rejections ACTUALLY persisted after hard reload.

    Returns (verified_ok, verified_approved_handles, reason):
      - If `remaining_pending_handles` is provided, any handle still sitting in pending after reload
        is REMOVED from verified_approved_handles; if zero handles actually left pending when approvals
        were claimed -> returns `(False, [], ...)`.
      - If `before_tabs['待审核']` and `after_tabs['待审核']` are both known and `claimed_approved`
        is non-empty, yet `待审核` did NOT decrease AND `待发货` did NOT increase -> returns
        `(False, [], 'pending count unchanged after reload (e.g. 92 -> 92)')`!
    """
    claimed = [str(h).strip() for h in (claimed_approved or []) if str(h).strip()]
    claimed_rej = [str(h).strip() for h in (claimed_rejected or []) if str(h).strip()]
    if not claimed and not claimed_rej:
        return True, [], "no_mutations_claimed"

    pend_before = before_tabs.get("待审核") if isinstance(before_tabs, dict) else None
    pend_after = after_tabs.get("待审核") if isinstance(after_tabs, dict) else None
    ship_before = before_tabs.get("待发货") if isinstance(before_tabs, dict) else None
    ship_after = after_tabs.get("待发货") if isinstance(after_tabs, dict) else None

    verified_handles = list(claimed)
    if remaining_pending_handles is not None:
        rem_lower = {str(h).strip().lower() for h in remaining_pending_handles if str(h).strip()}
        verified_handles = [h for h in claimed if h.lower() not in rem_lower]
        if claimed and not verified_handles:
            return (
                False,
                [],
                f"reload_verify_failed: all {len(claimed)} claimed approved handles still present in pending list",
            )

    if pend_before is not None and pend_after is not None:
        pending_dropped = int(pend_after) < int(pend_before)
        ship_grew = (ship_before is not None and ship_after is not None and int(ship_after) > int(ship_before))
        if claimed and (not pending_dropped) and (not ship_grew):
            return (
                False,
                [],
                f"reload_verify_failed: 待审核 unchanged ({pend_before} -> {pend_after}) and 待发货 did not grow ({ship_before} -> {ship_after})",
            )
        if claimed_rej and (not claimed) and (not pending_dropped):
            return (
                False,
                [],
                f"reload_verify_failed: rejected {len(claimed_rej)} but 待审核 unchanged ({pend_before} -> {pend_after})",
            )
    elif remaining_pending_handles is None and pend_after is None:
        return False, [], "reload_verify_failed: could not read post-reload tab counts or pending handles"

    return (
        True,
        verified_handles,
        f"reload_verified: approved={len(verified_handles)}/{len(claimed)}, 待审核 {pend_before}->{pend_after}, 待发货 {ship_before}->{ship_after}",
    )


def verify_budget_or_roi_after_reload(
    action: str,
    expected_after: Any,
    reloaded_value: Any,
    reloaded_summary: str = "",
) -> tuple[bool, str]:
    """Verify GMV Max budget or target ROI persisted after hard reload + re-read.

    Returns `(verified_ok, reason)`:
      - For `roi`: numeric abs diff <= 0.02 required.
      - For `budget`: numeric abs diff <= 1.0 VND required.
      - Rejects missing/unreadable post-reload values (fail-closed!).
    """
    act = str(action or "").strip().lower()
    exp = _to_float(expected_after)
    got = _to_float(reloaded_value)
    if exp is None:
        return False, f"reload_verify_failed: invalid expected_after={expected_after!r}"
    if got is None:
        # Fallback: inspect reloaded_summary string only if explicit number matches cleanly
        if act == "budget" and reloaded_summary:
            m = re.search(r"([\d,]+)\s*(?:₫|VND|đ)", reloaded_summary, re.I)
            if m:
                got = _to_float(m.group(1))
        elif act == "roi" and reloaded_summary:
            m = re.search(r"ROI[^\d]{0,12}(\d+(?:\.\d+)?)", reloaded_summary, re.I)
            if m:
                got = _to_float(m.group(1))
    if got is None:
        return False, f"reload_verify_failed: could not re-read persisted {act} after reload"

    tol = 0.02 if act == "roi" else 1.0
    if abs(got - exp) > tol:
        return (
            False,
            f"reload_verify_failed: persisted {act}={got} != expected {exp} (diff={abs(got - exp):.2f})",
        )
    return True, f"reload_verified: {act} persisted={got} matches expected={exp}"


def verify_listing_after_reload(
    verify_info: dict[str, Any] | None,
    *,
    min_main_imgs: int = 1,
    min_desc_imgs: int = 0,
    require_live_or_review: bool = True,
    expected_title_substr: str = "",
) -> tuple[bool, str]:
    """Verify product listing edit persisted after hard reload of the product edit page."""
    if not isinstance(verify_info, dict) or not verify_info:
        return False, "reload_verify_failed: empty verify_info after reload"

    errs: list[str] = []
    main_n = int(verify_info.get("mainThumbs") or 0)
    desc_n = int(verify_info.get("descImgs") or 0)
    is_live = bool(verify_info.get("isLive"))
    page_errors = verify_info.get("errors") or []

    if main_n < int(min_main_imgs):
        errs.append(f"mainThumbs={main_n} < required {min_main_imgs}")
    if desc_n < int(min_desc_imgs):
        errs.append(f"descImgs={desc_n} < required {min_desc_imgs}")
    if require_live_or_review and not is_live:
        errs.append("listing status is neither 在售 nor 审核中 after reload")
    if page_errors:
        errs.append(f"page_errors={page_errors[:3]}")
    if expected_title_substr:
        title_got = str(verify_info.get("title") or "")
        if expected_title_substr.lower() not in title_got.lower():
            errs.append(f"title mismatch after reload (missing {expected_title_substr!r})")

    if errs:
        return False, "reload_verify_failed: " + "; ".join(errs)
    return True, f"reload_verified: mainThumbs={main_n}, descImgs={desc_n}, isLive={is_live}"
