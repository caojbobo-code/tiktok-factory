"""Cross-Product 30-Day Creator Outreach Deduplication Guard (ORD_20261226_010 ⑥).

Enforces the hard rule:
  The same creator handle MUST NOT be invited more than ONCE within 30 days on the same shop,
  regardless of how many different products/SKUs are in rotation.

Persists atomic JSON state at `config/creator_outreach_30d_dedup.json` (can be overridden in tests).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER_PATH = ROOT / "config" / "creator_outreach_30d_dedup.json"
VN_TZ = timezone(timedelta(hours=7))
DEFAULT_COOLDOWN_DAYS = 30


def _norm_handle(handle: str) -> str:
    return str(handle or "").strip().lstrip("@").lower()


def _norm_shop(shop: str) -> str:
    return str(shop or "default").strip().lower()


def load_dedup_ledger(path: Path | None = None) -> dict:
    p = path or DEFAULT_LEDGER_PATH
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("shops", {})
                return data
        except Exception:
            pass
    return {"schema_version": 1, "cooldown_days": DEFAULT_COOLDOWN_DAYS, "shops": {}}


def save_dedup_ledger(data: dict, path: Path | None = None) -> None:
    p = path or DEFAULT_LEDGER_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at_utc7"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+7")
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def is_blocked_within_days(
    shop: str,
    handle: str,
    *,
    cooldown_days: int = DEFAULT_COOLDOWN_DAYS,
    now_ts: float | None = None,
    ledger_path: Path | None = None,
) -> tuple[bool, dict | None]:
    """Return `(True, record)` if `handle` was already invited on `shop` within `cooldown_days`."""
    h = _norm_handle(handle)
    if not h:
        return False, None
    data = load_dedup_ledger(ledger_path)
    rec = (data.get("shops") or {}).get(_norm_shop(shop), {}).get(h)
    if not isinstance(rec, dict):
        return False, None
    cur = time.time() if now_ts is None else float(now_ts)
    last_ts = float(rec.get("last_invited_ts") or 0.0)
    if last_ts > 0 and (cur - last_ts) < float(cooldown_days) * 86400.0:
        return True, rec
    return False, rec


def get_blocked_handles_30d(
    shop: str,
    *,
    cooldown_days: int = DEFAULT_COOLDOWN_DAYS,
    now_ts: float | None = None,
    ledger_path: Path | None = None,
) -> set[str]:
    """Return set of lowercase creator handles invited on `shop` within the last `cooldown_days`."""
    data = load_dedup_ledger(ledger_path)
    shop_map = (data.get("shops") or {}).get(_norm_shop(shop)) or {}
    cur = time.time() if now_ts is None else float(now_ts)
    cutoff = cur - float(cooldown_days) * 86400.0
    blocked: set[str] = set()
    for h, rec in shop_map.items():
        if isinstance(rec, dict) and float(rec.get("last_invited_ts") or 0.0) > cutoff:
            blocked.add(_norm_handle(h))
    return blocked


def filter_eligible_handles(
    shop: str,
    handles: Iterable[str],
    *,
    cooldown_days: int = DEFAULT_COOLDOWN_DAYS,
    now_ts: float | None = None,
    ledger_path: Path | None = None,
) -> tuple[list[str], list[str]]:
    """Split `handles` into `(eligible, skipped_30d)` enforcing max 1 invite per creator per 30 days."""
    blocked = get_blocked_handles_30d(shop, cooldown_days=cooldown_days, now_ts=now_ts, ledger_path=ledger_path)
    eligible: list[str] = []
    skipped: list[str] = []
    seen_in_batch: set[str] = set()
    for raw_h in handles:
        h = _norm_handle(raw_h)
        if not h:
            continue
        if h in blocked or h in seen_in_batch:
            skipped.append(str(raw_h).strip())
            continue
        seen_in_batch.add(h)
        eligible.append(str(raw_h).strip())
    return eligible, skipped


def record_invited_handles(
    shop: str,
    handles: Iterable[str],
    *,
    product_id: str = "",
    invitation_id: str = "",
    now_ts: float | None = None,
    ledger_path: Path | None = None,
) -> int:
    """Persist successfully invited creator handles into the 30-day cross-product dedup ledger."""
    cur = time.time() if now_ts is None else float(now_ts)
    ts_str = datetime.fromtimestamp(cur, VN_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+7")
    data = load_dedup_ledger(ledger_path)
    s_key = _norm_shop(shop)
    shop_map = data.setdefault("shops", {}).setdefault(s_key, {})
    count = 0
    for raw_h in handles:
        h = _norm_handle(raw_h)
        if not h:
            continue
        prev = shop_map.get(h) if isinstance(shop_map.get(h), dict) else {}
        shop_map[h] = {
            "handle": str(raw_h).strip().lstrip("@"),
            "last_invited_ts": round(cur, 1),
            "last_invited_at": ts_str,
            "product_id": str(product_id or ""),
            "invitation_id": str(invitation_id or ""),
            "invite_count": int(prev.get("invite_count") or 0) + 1,
        }
        count += 1
    if count > 0:
        save_dedup_ledger(data, ledger_path)
    return count
