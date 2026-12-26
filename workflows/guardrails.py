"""Money-action guardrails: mandatory approval-ID gate, emergency alert-only stop-loss, change log, hard rules."""
from datetime import date
import json
import re
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import codex_isolation_guard as codex_guard  # noqa: E402
CFG = ROOT / "config" / "guardrails.json"
PENDING = ROOT / "config" / "approvals_pending.json"
CHANGELOG = ROOT / "config" / "ops_change_log.json"
ALERTS_LOG = ROOT / "config" / "guardrails_emergency_alerts.json"

DEFAULTS = {
    "autonomy_mode": "approval_required",
    "require_approval_id": True,
    "emergency_stop_loss_alert_only": True,
    "money_actions": ["budget", "roi", "price", "commission", "delist", "stock"],
    "auto_approve": {"enabled_5d_full_autonomy": False, "roi_abs_delta": 0.0, "budget_pct_delta": 0.0},
    "hard_rules": {"never_delist": ["1738988477305685390"], "max_budget_multiplier": 2.0},
}

_EXPLICIT_APPROVAL_RE = re.compile(r"^(?:ORD_\d{8}_\d{3,}|BOSS_[A-Za-z0-9_-]{4,})$")


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def config():
    c = dict(DEFAULTS)
    c.update(_load(CFG, {}))
    return c


def _num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except Exception:
        return None


def is_5d_autonomy_active(cfg=None) -> bool:
    """Return True ONLY if 5-day sprint autonomy is enabled AND today <= sprint_end_date."""
    c = cfg if cfg is not None else config()
    aa = c.get("auto_approve") or {}
    if not aa.get("enabled_5d_full_autonomy"):
        return False
    end_s = str(c.get("sprint_end_date") or "").strip()
    if not end_s:
        return False
    return date.today().isoformat() <= end_s


def is_valid_approval_id(approval_id) -> bool:
    """Verify explicit Boss/HQ order approval ID (`ORD_YYYYMMDD_NNN` / `BOSS_...`) or an approved pending ID."""
    if not approval_id or not isinstance(approval_id, str):
        return False
    aid = approval_id.strip()
    if not aid:
        return False
    if _EXPLICIT_APPROVAL_RE.match(aid):
        return True
    for it in _load(PENDING, []):
        if str(it.get("id") or "") == aid and it.get("status") == "approved":
            return True
    return False


def evaluate(action, target, before, after, approval_id=None, is_emergency_stop_loss=False):
    """Return ('deny'|'allow'|'alert_only'|'pending', reason).

    ORD_20261226_010 ③ hard policy:
      - 5-day full autonomy expired (2026-12-14) and is permanently closed.
      - Any money_action (budget/roi/price/stock/commission/delist) WITHOUT a valid approval_id is DENIED.
      - Emergency stop-loss without explicit approval_id returns 'alert_only' (alerts Boss first, zero auto-mutation).
    """
    blocked_cx, why_cx = codex_guard.is_codex_protected(
        target,
        include_active_members=(action in ("price", "stock", "delist", "commission", "promo")),
    )
    if blocked_cx:
        return "deny", f"hard rule: {why_cx}"
    blocked_tr, why_tr = codex_guard.is_in_transit_protected(target)
    if blocked_tr and action in ("price", "stock", "commission", "sample", "promo", "budget", "roi"):
        return "deny", f"hard rule: {why_tr}"
    c = config()
    hr = c["hard_rules"]
    if action not in c["money_actions"]:
        return "allow", "non-money action"
    if action == "delist" and str(target) in [str(x) for x in hr.get("never_delist", [])]:
        return "deny", f"hard rule: never delist {target}"
    b, a = _num(before), _num(after)
    if action == "budget":
        max_day = _num(hr.get("max_daily_ad_spend_vnd"))
        if max_day and a is not None and a > max_day:
            return "deny", f"hard rule: daily budget {int(a)} exceeds cap {int(max_day)}"
        if b and a and a > b * hr.get("max_budget_multiplier", 2.0):
            return "deny", f"hard rule: budget increase >{hr.get('max_budget_multiplier')}x in one step"
    if action == "roi":
        min_roi = _num(hr.get("min_target_roi_floor")) or 2.0
        if a is not None and a < min_roi:
            return "deny", f"hard rule: ROI {a} below Boss floor {min_roi}"

    has_approval = is_valid_approval_id(approval_id)
    if is_emergency_stop_loss and c.get("emergency_stop_loss_alert_only", True) and not has_approval:
        return "alert_only", f"emergency stop-loss alert-only: notify Boss before mutating {action} on {target}"

    if c.get("require_approval_id", True):
        if has_approval:
            return "allow", f"explicit approval_id verified ({str(approval_id).strip()})"
        return "deny", f"approval_id required for money action '{action}' (5d autonomy closed; no auto-mutation)"

    if is_5d_autonomy_active(c):
        return "allow", f"active 5d autonomy ({action})"
    return "deny", f"approval_id required for money action '{action}'"


def record_emergency_alert(shop, action, target, before, after, reason=""):
    alerts = _load(ALERTS_LOG, [])
    rec = {
        "ts": _now(),
        "shop": shop,
        "action": action,
        "target": str(target),
        "before": before,
        "after": after,
        "reason": reason,
        "mode": "alert_only_no_mutation",
    }
    alerts.append(rec)
    _save(ALERTS_LOG, alerts[-200:])
    return rec


def check_action(
    shop,
    action,
    target,
    before,
    after,
    reason="",
    create=True,
    approval_id=None,
    is_emergency_stop_loss=False,
):
    """Returns ('allow', approval_id) | ('alert_only', None) | ('deny', queued_proposal_id_or_None).

    Strictly rejects any money action lacking an explicit valid approval_id (or matching approved pending entry).
    """
    # Check if caller did not pass approval_id, whether an explicitly approved pending record matches
    effective_aid = approval_id
    if not effective_aid:
        items = _load(PENDING, [])
        for it in items:
            if (it["shop"], it["action"], str(it["target"]), str(it["after"])) == (shop, action, str(target), str(after)):
                if it["status"] == "approved":
                    effective_aid = it["id"]
                    break

    verdict, why = evaluate(
        action,
        target,
        before,
        after,
        approval_id=effective_aid,
        is_emergency_stop_loss=is_emergency_stop_loss,
    )
    if verdict == "allow":
        return "allow", effective_aid
    if verdict == "alert_only":
        record_emergency_alert(shop, action, target, before, after, reason=reason or why)
        return "alert_only", None

    # Denied due to missing approval_id: optionally record a pending proposal (still returns 'deny' so caller NEVER mutates!)
    if create and "approval_id required" in why:
        items = _load(PENDING, [])
        for it in items:
            if (it["shop"], it["action"], str(it["target"]), str(it["after"])) == (shop, action, str(target), str(after)):
                if it["status"] == "pending":
                    return "deny", it["id"]
        aid = uuid.uuid4().hex[:10]
        items.append({"id": aid, "created_at": _now(), "shop": shop, "action": action, "target": str(target),
                      "before": before, "after": after, "reason": reason or why, "status": "pending", "decided_at": None})
        _save(PENDING, items)
        return "deny", aid
    return "deny", None


def _set_status(aid, status):
    items = _load(PENDING, [])
    for it in items:
        if it["id"] == aid:
            it["status"] = status
            it["decided_at"] = _now()
            _save(PENDING, items)
            return it
    return None


def approve(aid):
    return _set_status(aid, "approved")


def reject(aid):
    return _set_status(aid, "rejected")


def mark_executed(aid):
    return _set_status(aid, "executed") if aid else None


def list_pending():
    return [x for x in _load(PENDING, []) if x["status"] == "pending"]


def log_change(actor, shop, action, target, before, after, approval_id=None):
    log = _load(CHANGELOG, [])
    log.append({"ts": _now(), "actor": actor, "shop": shop, "action": action, "target": str(target),
                "before": before, "after": after, "approval_id": approval_id})
    _save(CHANGELOG, log)
    mark_executed(approval_id)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "approve", "reject"])
    ap.add_argument("id", nargs="?")
    a = ap.parse_args()
    if a.cmd == "list":
        print(json.dumps(list_pending(), ensure_ascii=False, indent=1))
    else:
        print(json.dumps((approve if a.cmd == "approve" else reject)(a.id), ensure_ascii=False))
