#!/usr/bin/env python3
"""
Multi-Node AI Group Chat & Command Bus CLI (`hq_command_bus/group_cli.py`).
Zero third-party dependencies — works identically across all 3 computers via shared GitHub repo,
with optional outbound webhook bridge (Feishu / Telegram / Discord) so Boss can watch live on phone!

Usage examples:
  # 1) One-command full briefing (Project brief + latest group chat + open orders/deliveries)
  python hq_command_bus/group_cli.py brief --sync

  # 2) Post a message in the group chat (supports @node_exec, @node_hq, @node_3, @all)
  python hq_command_bus/group_cli.py say --from node_hq --to @node_exec --msg "请启动 #04 PU涂抹扑 V2 3条样片并交验" --sync

  # 3) Read recent group chat messages
  python hq_command_bus/group_cli.py read --last 20 --sync

  # 4) Issue a structured work order (node_hq -> execution nodes)
  python hq_command_bus/group_cli.py order --from node_hq --owner node_exec --track video_v2 --title "#04 PU涂抹扑 V2 3条精工样片" --spec "按 SOP 0->5 步交付 3 条样片及 UI 遮罩终审图" --sync

  # 5) Submit a delivery for independent QA (execution node -> node_hq)
  python hq_command_bus/group_cli.py deliver --order ORD_20261226_001 --from node_exec --summary "3条样片已过Step5自检" --evidence "hq_command_bus/02_deliveries/proof.jpg" --sync

  # 6) Issue independent QA verdict: PASS or REJECT (node_hq -> execution node)
  python hq_command_bus/group_cli.py verdict --order ORD_20261226_001 --from node_hq --decision REJECT --reason "Pilot02 右下角水印未裁净" --require-rsi --sync

  # 7) Log RSI self-evolution after fixing a REJECT
  python hq_command_bus/group_cli.py evolve --order ORD_20261226_001 --from node_exec --root-cause "边缘裁切比例不足" --code-fix "step4_render_v2.py" --test-name "test_51_edge_crop" --sync
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

BUS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUS_DIR.parent
CHAT_DIR = BUS_DIR / "group_chat"
ORDERS_DIR = BUS_DIR / "01_orders"
DELIVERIES_DIR = BUS_DIR / "02_deliveries"
VERDICTS_DIR = BUS_DIR / "03_qa_verdicts"
EVOLUTION_DIR = BUS_DIR / "05_evolution_log"
BRIDGE_CFG = REPO_ROOT / "config" / "hq_group_webhook.json"  # gitignored optional phone bridge

TZ_VN = timezone(timedelta(hours=7))


def _now_str() -> str:
    return datetime.now(TZ_VN).strftime("%Y-%m-%d %H:%M:%S UTC+7")


def _today_str() -> str:
    return datetime.now(TZ_VN).strftime("%Y-%m-%d")


def _ensure_dirs() -> None:
    for d in (CHAT_DIR, ORDERS_DIR, DELIVERIES_DIR, VERDICTS_DIR, EVOLUTION_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _git_pull() -> bool:
    r = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "pull", "--rebase", "--autostash", "origin", "main"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r.returncode != 0:
        print(f"[warn] git pull failed: {r.stderr.strip()[:200]}", file=sys.stderr)
        return False
    return True


def _git_push(commit_msg: str) -> bool:
    subprocess.run(["git", "-C", str(REPO_ROOT), "add", "hq_command_bus/"], check=False)
    st = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "status", "--porcelain", "hq_command_bus/"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if not st.stdout.strip():
        return True
    c = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "commit", "-m", commit_msg],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if c.returncode != 0:
        print(f"[warn] git commit failed: {c.stderr.strip()[:200]}", file=sys.stderr)
        return False
    p = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "push", "origin", "main"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if p.returncode != 0:
        # Retry once after pull --rebase in case another node pushed at the same second
        _git_pull()
        p2 = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "push", "origin", "main"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if p2.returncode != 0:
            print(f"[warn] git push failed: {p2.stderr.strip()[:200]}", file=sys.stderr)
            return False
    return True


def _notify_phone_bridge(text: str) -> None:
    """Optional phone group mirror (Feishu / Telegram / Discord) if gitignored config exists."""
    if not BRIDGE_CFG.exists():
        return
    try:
        cfg = json.loads(BRIDGE_CFG.read_text(encoding="utf-8"))
        kind = str(cfg.get("type") or "").lower()
        if kind == "feishu" and cfg.get("webhook_url"):
            body = json.dumps({"msg_type": "text", "content": {"text": text}}).encode("utf-8")
            req = urllib.request.Request(cfg["webhook_url"], data=body, headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=8).read()
        elif kind == "telegram" and cfg.get("bot_token") and cfg.get("chat_id"):
            url = f"https://api.telegram.org/bot{cfg['bot_token']}/sendMessage"
            body = json.dumps({"chat_id": cfg["chat_id"], "text": text}).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=8).read()
    except Exception:
        pass


def _append_chat(sender: str, to: str, msg_type: str, msg: str, ref_id: str = "") -> dict:
    _ensure_dirs()
    day = _today_str()
    jsonl_p = CHAT_DIR / f"chat_{day}.jsonl"
    rec = {
        "ts": _now_str(),
        "from": sender,
        "to": to,
        "type": msg_type,
        "ref_id": ref_id,
        "msg": msg,
    }
    with jsonl_p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Regenerate human-readable GROUP_CHAT_LATEST.md (last 50 messages across recent days)
    all_msgs = _load_recent_messages(limit=50)
    md_lines = [
        "# 💬 多机 AI 协作群聊室（实时同步日志）",
        "",
        f"> 最后刷新：`{_now_str()}` ｜ 群成员：`node_hq` (总指挥/总验收)、`node_exec` (执行工厂)、`node_3` (协同节点)",
        "",
    ]
    for m in all_msgs:
        tag = f" `[{m['type']}]`" if m.get("type") and m["type"] != "chat" else ""
        ref = f" `{m['ref_id']}`" if m.get("ref_id") else ""
        md_lines.append(f"- **`{m['ts']}` | `{m['from']}` → `{m['to']}`**{tag}{ref}: {m['msg']}")
    (CHAT_DIR / "GROUP_CHAT_LATEST.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    _notify_phone_bridge(f"[{sender} -> {to}]{' ['+ref_id+']' if ref_id else ''}: {msg}")
    return rec


def _load_recent_messages(limit: int = 20) -> list[dict]:
    _ensure_dirs()
    msgs: list[dict] = []
    for f in sorted(CHAT_DIR.glob("chat_*.jsonl"))[-7:]:
        for ln in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if ln.strip():
                try:
                    msgs.append(json.loads(ln))
                except Exception:
                    pass
    return msgs[-limit:]


def _next_order_id() -> str:
    _ensure_dirs()
    day_compact = datetime.now(TZ_VN).strftime("%Y%m%d")
    existing = sorted(ORDERS_DIR.glob(f"ORD_{day_compact}_*.json"))
    seq = len(existing) + 1
    return f"ORD_{day_compact}_{seq:03d}"


def cmd_say(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    rec = _append_chat(args.sender, args.to, "chat", args.msg, ref_id=args.ref_id)
    print(f"[GROUP SAY] {rec['ts']} | {rec['from']} -> {rec['to']}: {rec['msg']}")
    if args.sync:
        _git_push(f"chat({args.sender}): {args.msg[:50]}")


def cmd_read(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    msgs = _load_recent_messages(limit=args.last)
    if args.mention:
        msgs = [m for m in msgs if args.mention in str(m.get("to", "")) or "@all" in str(m.get("to", ""))]
    print(f"=== GROUP CHAT (showing {len(msgs)} msgs) ===")
    for m in msgs:
        ref = f" [{m['ref_id']}]" if m.get("ref_id") else ""
        print(f"  {m['ts']} | {m['from']} -> {m['to']}{ref} ({m.get('type','chat')}): {m['msg']}")


def cmd_order(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    _ensure_dirs()
    oid = args.order_id or _next_order_id()
    order = {
        "order_id": oid,
        "created_at": _now_str(),
        "created_by": args.sender,
        "owner": args.owner,
        "track": args.track,
        "priority": args.priority,
        "title": args.title,
        "spec": args.spec,
        "acceptance_criteria": [x.strip() for x in args.criteria.split("|") if x.strip()],
        "status": "OPEN",
    }
    (ORDERS_DIR / f"{oid}.json").write_text(json.dumps(order, ensure_ascii=False, indent=2), encoding="utf-8")
    _append_chat(args.sender, f"@{args.owner}", "ORDER", f"下发新工单 [{args.track}] {args.title} — {args.spec}", ref_id=oid)
    print(f"[ORDER CREATED] {oid} -> {ORDERS_DIR / (oid + '.json')}")
    if args.sync:
        _git_push(f"order({oid}): {args.title[:50]}")


def validate_delivery_evidence(
    order_id: str,
    evidence_files: list[str],
    track: str = "",
    summary: str = "",
    repo_root: Path = REPO_ROOT,
) -> list[str]:
    """Hard delivery evidence gate (rejects empty/missing files or incomplete video_v2 QA packs)."""
    errors: list[str] = []
    if not evidence_files:
        errors.append("Missing required --evidence files (at least 1 existing proof file is mandatory)")
        return errors

    resolved: list[tuple[str, Path]] = []
    for raw in evidence_files:
        p = Path(raw)
        full = p if p.is_absolute() else (repo_root / p)
        if not full.exists():
            errors.append(f"Evidence file not found: {raw}")
        elif full.is_file() and full.stat().st_size == 0:
            errors.append(f"Evidence file is empty (0 bytes): {raw}")
        resolved.append((raw, full))

    if track == "video_v2":
        sum_low = (summary or "").lower()
        is_plan_only = (
            any(k in summary for k in ("第一步", "盘点", "不渲染", "计划"))
            or any(k in sum_low for k in ("step 1", "step1", "inventory", "plan_only", "plan only"))
        ) and not any("audit_" in p.name.lower() for _, p in resolved)
        if not is_plan_only:
            names = [p.name.lower() for _, p in resolved]
            full_strs = [str(raw).replace("\\", "/").lower() for raw, _ in resolved]
            has_ref = any(
                (n.endswith((".jpg", ".jpeg", ".png", ".webp")) and any(k in s for k in ("ref", "listing", "product", "1688", "实物", "商品图")))
                for n, s in zip(names, full_strs)
            )
            has_step2 = any(any(k in n for k in ("step2", "intake")) for n in names)
            has_ui_audit = any(
                (n.endswith((".jpg", ".jpeg", ".png")) and ("audit_" in n or "ui_mask" in n or "ui遮罩" in n))
                for n in names
            )
            has_render_json = any(
                (n.endswith(".json") and not any(k in n for k in ("step2", "intake", "plan")))
                for n in names
            )
            if not has_ref:
                errors.append("video_v2 QA delivery missing product reference image (listing/1688 ref .jpg/.png)")
            if not has_step2:
                errors.append("video_v2 QA delivery missing Step 2 intake audit summary (step2/intake .json/.md)")
            if not has_ui_audit:
                errors.append("video_v2 QA delivery missing Step 5 UI-masked 6-frame audit sheet (audit_*.jpg)")
            if not has_render_json:
                errors.append("video_v2 QA delivery missing render telemetry JSON (Pilot/render *.json)")
    return errors


def cmd_deliver(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    _ensure_dirs()
    oid = args.order
    ev_list = [x.strip() for x in args.evidence.split("|") if x.strip()]
    op = ORDERS_DIR / f"{oid}.json"
    order_track = ""
    if op.exists():
        od_chk = json.loads(op.read_text(encoding="utf-8"))
        order_track = str(od_chk.get("track") or "")
    gate_errors = validate_delivery_evidence(oid, ev_list, track=order_track, summary=args.summary)
    if gate_errors:
        msg = "DELIVERY GATE REJECTED:\n  - " + "\n  - ".join(gate_errors)
        raise SystemExit(msg)
    delivery = {
        "order_id": oid,
        "delivered_at": _now_str(),
        "delivered_by": args.sender,
        "summary": args.summary,
        "evidence_files": ev_list,
        "rsi_evolution_ref": args.rsi_ref,
        "status": "PENDING_QA",
    }
    out_p = DELIVERIES_DIR / f"DEL_{oid}.json"
    out_p.write_text(json.dumps(delivery, ensure_ascii=False, indent=2), encoding="utf-8")
    if op.exists():
        od = json.loads(op.read_text(encoding="utf-8"))
        od["status"] = "PENDING_QA"
        op.write_text(json.dumps(od, ensure_ascii=False, indent=2), encoding="utf-8")
    _append_chat(args.sender, "@node_hq", "DELIVERY", f"提交验收：{args.summary} | 证据: {', '.join(ev_list) or '见交卷单'}", ref_id=oid)
    print(f"[DELIVERED] {out_p}")
    if args.sync:
        _git_push(f"deliver({oid}): {args.summary[:50]}")


def cmd_verdict(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    _ensure_dirs()
    oid = args.order
    decision = args.decision.upper().strip()
    if decision not in ("PASS", "REJECT"):
        raise SystemExit("decision must be PASS or REJECT")
    verdict = {
        "order_id": oid,
        "reviewed_at": _now_str(),
        "reviewer": args.sender,
        "decision": decision,
        "reason": args.reason,
        "require_rsi_evolution": bool(args.require_rsi or decision == "REJECT"),
    }
    vp = VERDICTS_DIR / f"QA_{oid}.json"
    vp.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8")
    op = ORDERS_DIR / f"{oid}.json"
    owner = "node_exec"
    if op.exists():
        od = json.loads(op.read_text(encoding="utf-8"))
        owner = od.get("owner") or "node_exec"
        od["status"] = "DONE" if decision == "PASS" else "REJECTED_REWORK"
        op.write_text(json.dumps(od, ensure_ascii=False, indent=2), encoding="utf-8")
    tag = "QA_PASS" if decision == "PASS" else "QA_REJECT"
    extra = "（必须同步修代码+补永久回归测试+记错题进化后再复验！）" if decision == "REJECT" else ""
    _append_chat(args.sender, f"@{owner}", tag, f"验收结果 {decision}：{args.reason}{extra}", ref_id=oid)
    print(f"[VERDICT {decision}] {vp}")
    if args.sync:
        _git_push(f"qa({oid}): {decision} - {args.reason[:45]}")


def cmd_evolve(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    _ensure_dirs()
    eid = f"RSI_{datetime.now(TZ_VN).strftime('%Y%m%d_%H%M%S')}"
    rec = {
        "evolution_id": eid,
        "order_id": args.order,
        "logged_at": _now_str(),
        "actor": args.sender,
        "root_cause": args.root_cause,
        "code_fix": args.code_fix,
        "regression_test": args.test_name,
    }
    ep = EVOLUTION_DIR / f"{eid}.json"
    ep.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    _append_chat(args.sender, "@node_hq", "RSI_EVOLVED", f"错题进化完成：根因={args.root_cause} | 堵漏={args.code_fix} | 新增回归测试={args.test_name}", ref_id=args.order)
    print(f"[RSI LOGGED] {ep}")
    if args.sync:
        _git_push(f"rsi({eid}): {args.test_name}")


def cmd_brief(args: argparse.Namespace) -> None:
    if args.sync:
        _git_pull()
    _ensure_dirs()
    print("=== 1. OPEN / PENDING_QA / REJECTED ORDERS ===")
    orders = sorted(ORDERS_DIR.glob("ORD_*.json"))
    active = []
    for op in orders:
        d = json.loads(op.read_text(encoding="utf-8"))
        if d.get("status") != "DONE":
            active.append(d)
    if not active:
        print("  (none)")
    for d in active:
        print(f"  [{d['status']:<15}] {d['order_id']} | owner={d['owner']} | track={d['track']} | {d['title']}")

    print("\n=== 2. RECENT GROUP CHAT (LAST 15) ===")
    for m in _load_recent_messages(limit=15):
        ref = f" [{m['ref_id']}]" if m.get("ref_id") else ""
        print(f"  {m['ts']} | {m['from']} -> {m['to']}{ref} ({m.get('type','chat')}): {m['msg']}")

    print(f"\n=== 3. KEY DOCS ===")
    print(f"  Project Brief : {BUS_DIR / 'PROJECT_BRIEF_FOR_CLAUDE.md'}")
    print(f"  QA Standards  : {BUS_DIR / 'standards_v1.json'}")
    print(f"  Group Chat MD : {CHAT_DIR / 'GROUP_CHAT_LATEST.md'}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-Node AI Group Chat & Command Bus CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("brief", help="One-command context & open orders brief")
    p_b.add_argument("--sync", action="store_true")
    p_b.set_defaults(func=cmd_brief)

    p_s = sub.add_parser("say", help="Post message to group chat")
    p_s.add_argument("--from", dest="sender", required=True)
    p_s.add_argument("--to", default="@all")
    p_s.add_argument("--msg", required=True)
    p_s.add_argument("--ref-id", default="")
    p_s.add_argument("--sync", action="store_true")
    p_s.set_defaults(func=cmd_say)

    p_r = sub.add_parser("read", help="Read recent group chat messages")
    p_r.add_argument("--last", type=int, default=20)
    p_r.add_argument("--mention", default="")
    p_r.add_argument("--sync", action="store_true")
    p_r.set_defaults(func=cmd_read)

    p_o = sub.add_parser("order", help="Issue work order")
    p_o.add_argument("--from", dest="sender", default="node_hq")
    p_o.add_argument("--owner", default="node_exec")
    p_o.add_argument("--track", required=True, choices=["video_v2", "affiliate_and_zalo", "product_and_listing", "ads_and_profit"])
    p_o.add_argument("--title", required=True)
    p_o.add_argument("--spec", required=True)
    p_o.add_argument("--criteria", default="")
    p_o.add_argument("--priority", default="P1")
    p_o.add_argument("--order-id", default="")
    p_o.add_argument("--sync", action="store_true")
    p_o.set_defaults(func=cmd_order)

    p_d = sub.add_parser("deliver", help="Submit delivery for QA")
    p_d.add_argument("--order", required=True)
    p_d.add_argument("--from", dest="sender", default="node_exec")
    p_d.add_argument("--summary", required=True)
    p_d.add_argument("--evidence", default="")
    p_d.add_argument("--rsi-ref", default="")
    p_d.add_argument("--sync", action="store_true")
    p_d.set_defaults(func=cmd_deliver)

    p_v = sub.add_parser("verdict", help="Issue QA verdict (PASS/REJECT)")
    p_v.add_argument("--order", required=True)
    p_v.add_argument("--from", dest="sender", default="node_hq")
    p_v.add_argument("--decision", required=True, choices=["PASS", "REJECT", "pass", "reject"])
    p_v.add_argument("--reason", required=True)
    p_v.add_argument("--require-rsi", action="store_true")
    p_v.add_argument("--sync", action="store_true")
    p_v.set_defaults(func=cmd_verdict)

    p_e = sub.add_parser("evolve", help="Log RSI evolution after REJECT fix")
    p_e.add_argument("--order", required=True)
    p_e.add_argument("--from", dest="sender", default="node_exec")
    p_e.add_argument("--root-cause", required=True)
    p_e.add_argument("--code-fix", required=True)
    p_e.add_argument("--test-name", required=True)
    p_e.add_argument("--sync", action="store_true")
    p_e.set_defaults(func=cmd_evolve)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
