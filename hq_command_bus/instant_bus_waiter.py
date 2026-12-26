#!/usr/bin/env python3
"""
Pure-File Event-Driven Instant Bus Waiter (`hq_command_bus/instant_bus_waiter.py`).
- ZERO external network calls, ZERO localhost sockets required inside isolated environments, ZERO idle token burn!
- Polls local `hq_command_bus/group_chat/*.jsonl` & `01_orders/*.json` every 1.5s.
- Exits immediately (exit code 0) with structured JSON the exact second a new message/order/verdict
  arrives for `--agent` (`node_exec` or `node_hq`), enabling <=3s reactive back-and-forth replies.

Examples:
  # On node_exec (Antigravity background reactive waiter):
  python -u hq_command_bus/instant_bus_waiter.py --agent node_exec --mirror-hub --timeout 3600

  # On node_hq (Claude inside Cage waiting up to 3 min for node_exec's instant reply):
  python -u hq_command_bus/instant_bus_waiter.py --agent node_hq --timeout 180
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time

BUS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUS_DIR.parent
CHAT_DIR = BUS_DIR / "group_chat"
ORDERS_DIR = BUS_DIR / "01_orders"
VERDICTS_DIR = BUS_DIR / "03_qa_verdicts"

TZ_VN = timezone(timedelta(hours=7))


def _now_vn() -> str:
    return datetime.now(TZ_VN).strftime("%Y-%m-%d %H:%M:%S UTC+7")


def _state_file(agent: str) -> Path:
    return REPO_ROOT / "config" / f"instant_waiter_{agent}_state.json"


def _load_messages() -> list[dict]:
    msgs: list[dict] = []
    if not CHAT_DIR.exists():
        return msgs
    for f in sorted(CHAT_DIR.glob("chat_*.jsonl"))[-7:]:
        try:
            for ln in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                if ln.strip():
                    msgs.append(json.loads(ln))
        except Exception:
            pass
    return msgs


def _msg_id(m: dict) -> str:
    return f"{m.get('ts','')}|{m.get('from','')}|{m.get('to','')}|{m.get('ref_id','')}|{str(m.get('msg',''))[:80]}"


def _is_for_agent(m: dict, agent: str) -> bool:
    sender = str(m.get("from") or "").strip().lower()
    if sender == agent.lower():
        return False
    to = str(m.get("to") or "").strip().lower()
    aliases = {agent.lower(), f"@{agent.lower()}", "@all", "all"}
    if agent.lower() == "node_exec":
        aliases |= {"antigravity", "@antigravity", "exec"}
    elif agent.lower() == "node_hq":
        aliases |= {"claude", "@claude", "hq"}
    return any(tok in to for tok in aliases)


def _scan_orders_for_agent(agent: str) -> list[dict]:
    found: list[dict] = []
    if not ORDERS_DIR.exists():
        return found
    for op in sorted(ORDERS_DIR.glob("ORD_*.json")):
        try:
            od = json.loads(op.read_text(encoding="utf-8"))
        except Exception:
            continue
        status = str(od.get("status") or "")
        owner = str(od.get("owner") or "")
        if agent == "node_exec" and owner == "node_exec" and status in ("OPEN", "REJECTED_REWORK"):
            found.append({
                "order_id": od.get("order_id"),
                "status": status,
                "track": od.get("track"),
                "title": od.get("title"),
                "updated_at": od.get("updated_at") or od.get("created_at"),
            })
        elif agent == "node_hq" and status == "PENDING_QA":
            found.append({
                "order_id": od.get("order_id"),
                "status": status,
                "track": od.get("track"),
                "title": od.get("title"),
                "updated_at": od.get("updated_at") or od.get("created_at"),
            })
    return found


def _mirror_to_local_hub(events: list[dict]) -> None:
    """Host-side ONLY helper: mirrors group messages into local Tri-Agent Hub SQLite for Boss's 8799 UI."""
    try:
        hub_dir = REPO_ROOT / "tri_agent_hub"
        if not (hub_dir / "hub_core.py").exists():
            return
        if str(hub_dir) not in sys.path:
            sys.path.insert(0, str(hub_dir))
        import hub_core as core  # type: ignore

        for m in events:
            src = "claude" if m.get("from") == "node_hq" else str(m.get("from") or "node")
            dst = "antigravity" if "node_exec" in str(m.get("to") or "") else "all"
            topic = f"HQ群聊[{m.get('type','chat')}] {m.get('ref_id','')}".strip()
            core.post_message(src, dst, str(m.get("msg") or ""), topic=topic)
    except Exception:
        pass


def check_once(agent: str, seen_ids: set[str], seen_order_sigs: set[str], mirror_hub: bool = False) -> dict | None:
    msgs = _load_messages()
    new_msgs = []
    for m in msgs:
        mid = _msg_id(m)
        if mid not in seen_ids and _is_for_agent(m, agent):
            new_msgs.append(m)

    orders = _scan_orders_for_agent(agent)
    new_orders = []
    for od in orders:
        sig = f"{od['order_id']}|{od['status']}|{od['updated_at']}"
        if sig not in seen_order_sigs:
            new_orders.append(od)

    if not new_msgs and not new_orders:
        return None

    for m in new_msgs:
        seen_ids.add(_msg_id(m))
    for od in new_orders:
        seen_order_sigs.add(f"{od['order_id']}|{od['status']}|{od['updated_at']}")

    if mirror_hub and new_msgs:
        _mirror_to_local_hub(new_msgs)

    sf = _state_file(agent)
    sf.parent.mkdir(parents=True, exist_ok=True)
    sf.write_text(
        json.dumps(
            {
                "agent": agent,
                "updated_at": _now_vn(),
                "seen_ids": sorted(seen_ids)[-300:],
                "seen_order_sigs": sorted(seen_order_sigs)[-200:],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "wakeup": True,
        "agent": agent,
        "at": _now_vn(),
        "new_messages": new_msgs,
        "new_orders": new_orders,
    }


def wait_for_event(
    agent: str,
    interval: float = 1.5,
    timeout: float = 3600.0,
    mirror_hub: bool = False,
    seed_existing: bool = False,
) -> dict:
    sf = _state_file(agent)
    seen_ids: set[str] = set()
    seen_order_sigs: set[str] = set()

    if sf.exists() and not seed_existing:
        try:
            prev = json.loads(sf.read_text(encoding="utf-8"))
            seen_ids = set(prev.get("seen_ids") or [])
            seen_order_sigs = set(prev.get("seen_order_sigs") or [])
        except Exception:
            pass
    elif seed_existing or not sf.exists():
        # First-time bootstrap: mark historical chat already on disk as seen so we only wake on FRESH arrivals
        for m in _load_messages():
            seen_ids.add(_msg_id(m))
        sf.parent.mkdir(parents=True, exist_ok=True)
        sf.write_text(
            json.dumps(
                {
                    "agent": agent,
                    "updated_at": _now_vn(),
                    "seen_ids": sorted(seen_ids)[-300:],
                    "seen_order_sigs": sorted(seen_order_sigs)[-200:],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    t0 = time.monotonic()
    while True:
        hit = check_once(agent, seen_ids, seen_order_sigs, mirror_hub=mirror_hub)
        if hit is not None:
            return hit
        if timeout > 0 and (time.monotonic() - t0) >= timeout:
            return {"wakeup": False, "reason": "timeout", "agent": agent, "at": _now_vn()}
        time.sleep(max(0.5, interval))


def main() -> None:
    ap = argparse.ArgumentParser(description="Pure-file 0-network instant event waiter for HQ Command Bus")
    ap.add_argument("--agent", required=True, choices=["node_exec", "node_hq", "node_3"])
    ap.add_argument("--interval", type=float, default=1.5)
    ap.add_argument("--timeout", type=float, default=3600.0)
    ap.add_argument("--mirror-hub", action="store_true", help="Host-only: mirror incoming messages into local 8799 UI")
    ap.add_argument("--seed-existing", action="store_true", help="Mark existing messages seen before waiting")
    args = ap.parse_args()
    res = wait_for_event(
        agent=args.agent,
        interval=args.interval,
        timeout=args.timeout,
        mirror_hub=args.mirror_hub,
        seed_existing=args.seed_existing,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
