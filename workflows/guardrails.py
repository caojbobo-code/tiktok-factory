"""Money-action guardrails: auto-approve band, pending approvals, change log, hard rules."""
import json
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

DEFAULTS = {
    "money_actions": ["budget", "roi", "price", "commission", "delist", "stock"],
    "auto_approve": {"roi_abs_delta": 0.3, "budget_pct_delta": 0.20},
    "hard_rules": {"never_delist": ["1738988477305685390"], "max_budget_multiplier": 2.0},
}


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


def evaluate(action, target, before, after):
    """Return ('deny'|'allow'|'pending', reason)."""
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
    aa = c.get("auto_approve") or {}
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
        if b and a is not None and abs(a - b) / b <= aa.get("budget_pct_delta", 0.20):
            return "allow", "within budget auto band"
        if aa.get("enabled_5d_full_autonomy"):
            return "allow", "5d full autonomy mandate (within daily cap)"
        return "pending", "budget change outside auto band"
    if action == "roi":
        min_roi = _num(hr.get("min_target_roi_floor")) or 2.0
        if a is not None and a < min_roi:
            return "deny", f"hard rule: ROI {a} below Boss floor {min_roi}"
        if b is not None and a is not None and abs(a - b) <= aa.get("roi_abs_delta", 0.3) + 1e-9:
            return "allow", "within ROI auto band"
        if aa.get("enabled_5d_full_autonomy"):
            return "allow", "5d full autonomy mandate (ROI >= floor)"
        return "pending", "ROI change outside auto band"
    if aa.get("enabled_5d_full_autonomy") and action in ("price", "stock", "commission"):
        return "allow", f"5d full autonomy mandate ({action})"
    return "pending", f"{action} always needs approval"


def check_action(shop, action, target, before, after, reason="", create=True):
    """Returns ('allow', None) | ('pending', approval_id) | ('deny', None).
    If an approved (not yet executed) matching approval exists, returns ('allow', id)."""
    verdict, why = evaluate(action, target, before, after)
    if verdict != "pending":
        return verdict, None
    items = _load(PENDING, [])
    for it in items:
        if (it["shop"], it["action"], str(it["target"]), str(it["after"])) == (shop, action, str(target), str(after)):
            if it["status"] == "approved":
                return "allow", it["id"]
            if it["status"] == "pending":
                return "pending", it["id"]
    if not create:
        return "pending", None
    aid = uuid.uuid4().hex[:10]
    items.append({"id": aid, "created_at": _now(), "shop": shop, "action": action, "target": str(target),
                  "before": before, "after": after, "reason": reason or why, "status": "pending", "decided_at": None})
    _save(PENDING, items)
    return "pending", aid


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
