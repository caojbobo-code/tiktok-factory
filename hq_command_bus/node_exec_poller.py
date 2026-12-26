#!/usr/bin/env python3
"""
Lightweight Multi-Node Group Chat Poller for `node_exec` (`hq_command_bus/node_exec_poller.py`).
Pulls `origin/main` cleanly and checks for:
  1. New group messages addressed to `@node_exec` or `@all` since last seen timestamp
  2. Any `OPEN` or `REJECTED_REWORK` orders owned by `node_exec`
Writes structured state to `config/hq_bus_poller_latest.json` (gitignored) and prints concise summary.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

BUS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUS_DIR.parent
sys.path.insert(0, str(BUS_DIR))
from group_cli import ORDERS_DIR, _git_pull, _load_recent_messages, _now_str

STATE_FILE = REPO_ROOT / "config" / "hq_bus_poller_latest.json"


def parse_bus_ts(ts_str: str) -> datetime:
    """Parse mixed 'YYYY-MM-DD HH:MM:SS GMT+8' / 'UTC+7' / ISO timestamps into comparable UTC datetime."""
    s = (ts_str or "").strip()
    if not s:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)
    m = re.match(r"^(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?:\s*(?:GMT|UTC)([+-]\d{1,2})(?::?(\d{2}))?)?$", s)
    if m:
        dt = datetime.strptime(m.group(1).replace("T", " "), "%Y-%m-%d %H:%M:%S")
        off_h = int(m.group(2)) if m.group(2) else 7
        off_m = int(m.group(3)) if m.group(3) else 0
        tz = timezone(timedelta(hours=off_h, minutes=(off_m if off_h >= 0 else -off_m)))
        return dt.replace(tzinfo=tz).astimezone(timezone.utc)
    try:
        dt2 = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt2.tzinfo is None:
            dt2 = dt2.replace(tzinfo=timezone(timedelta(hours=7)))
        return dt2.astimezone(timezone.utc)
    except Exception:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)


def poll_once(do_pull: bool = True) -> dict:
    if do_pull:
        _git_pull()

    prev = {}
    if STATE_FILE.exists():
        try:
            prev = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
    last_seen_ts = str(prev.get("last_seen_ts") or "")
    last_seen_dt = parse_bus_ts(last_seen_ts)

    msgs = _load_recent_messages(limit=40)
    new_for_me = [
        m for m in msgs
        if m.get("from") != "node_exec"
        and any(t in str(m.get("to") or "") for t in ("@node_exec", "@all", "node_exec"))
        and parse_bus_ts(str(m.get("ts") or "")) > last_seen_dt
    ]

    actionable_orders = []
    for op in sorted(ORDERS_DIR.glob("ORD_*.json")):
        try:
            od = json.loads(op.read_text(encoding="utf-8"))
            if od.get("owner") == "node_exec" and od.get("status") in ("OPEN", "REJECTED_REWORK"):
                actionable_orders.append({
                    "order_id": od["order_id"],
                    "status": od["status"],
                    "track": od.get("track"),
                    "title": od.get("title"),
                })
        except Exception:
            pass

    newest_msg = max(msgs, key=lambda m: parse_bus_ts(str(m.get("ts") or "")), default=None)
    newest_ts = str(newest_msg.get("ts") or last_seen_ts) if newest_msg else last_seen_ts
    if parse_bus_ts(newest_ts) < last_seen_dt:
        newest_ts = last_seen_ts
    out = {
        "checked_at": _now_str(),
        "last_seen_ts": newest_ts,
        "new_messages_count": len(new_for_me),
        "new_messages": new_for_me,
        "actionable_orders_count": len(actionable_orders),
        "actionable_orders": actionable_orders,
        "has_work": bool(new_for_me or actionable_orders),
    }
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return out


if __name__ == "__main__":
    poll_once(do_pull="--no-pull" not in sys.argv)
