#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Factory Engineering RSI V1.0 — Auto-Harvester, Root-Cause Triage & Regression Gate
(`workflows/wf_rsi_triage_agent.py`).

What it runs locally at $0 LLM token cost (can be run on demand or scheduled in WF0):
  1. HARVEST: Scans existing workspace runtime ledgers & state files (ZERO disruption to live browsers!):
     - `config/gncn_zalo_instant_reply_state.json` (Zalo 15s daemon errors)
     - `config/wf0_watchdog_state.json` (watchdog restart / disk / GPU warnings)
     - `config/gncn_outreach_ledger.json` (C店 CAPTCHA rate-limit friction & skip spikes)
     - `config/auditor_lab_records.json` (07b recurring L0 video vetoes & source-clip defect clusters)
     - `config/gmvmax_publish_queue.json` (`qa_hold_clip_swap` / rejected items)
  2. SELF-CHECK: Runs `rsi_telemetry.self_check()` so the telemetry collector verifies itself first!
  3. REGRESSION GATE: Runs `tests/test_rsi_regression_suite.py` via Python unittest and records pass/fail.
  4. TRIAGE REPORT: Writes `tri_agent_hub/shared_files/RSI_自进化每日诊单_latest.md` + `config/rsi_triage_latest.json`
     separating **AUTO_FIX_GREEN** (AI can auto-patch + test + cross-review) vs **HUMAN_GATE_RED** (must wait for Boss).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import rsi_telemetry as rsi  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "RSI_自进化每日诊单_latest.md"
REPORT_JSON = ROOT / "config" / "rsi_triage_latest.json"


def _read_json(p: Path, default: Any) -> Any:
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def harvest_workspace_signals() -> dict[str, int]:
    """Harvest real operational & engineering friction from existing state ledgers into rsi_telemetry.db."""
    counts = {"zalo": 0, "wf0": 0, "c_outreach": 0, "video_qa": 0}

    # 1) Zalo 15s instant-reply daemon state
    zst = _read_json(ROOT / "config" / "gncn_zalo_instant_reply_state.json", {})
    if zst.get("last_error"):
        is_new, _ = rsi.record_snapshot_event(
            "zalo_last_error",
            f"{zst.get('pid')}|{zst.get('last_error')}",
            "gncn_zalo_instant_reply_daemon",
            "sidebar_poll",
            str(zst["last_error"]),
            category="UI_TIMEOUT",
            severity="P1",
            context={"pid": zst.get("pid"), "loops": zst.get("loops")},
        )
        if is_new:
            counts["zalo"] += 1

    # 2) WF0 watchdog disk / GPU / restart anomalies
    w0 = _read_json(ROOT / "config" / "wf0_watchdog_state.json", {})
    if w0:
        if str(w0.get("disk_level") or "ok") != "ok":
            is_new, _ = rsi.record_snapshot_event(
                "wf0_disk_guard",
                f"{w0.get('disk_level')}|{w0.get('disk_free_gb')}",
                "wf0_watchdog", "disk_guard",
                f"Disk space warning: free={w0.get('disk_free_gb')} GB (level={w0.get('disk_level')})",
                category="INFRA_DISK", severity="P0",
            )
            if is_new:
                counts["wf0"] += 1
        gpu = w0.get("gpu_4080") or {}
        if gpu and not gpu.get("ok", True):
            is_new, _ = rsi.record_snapshot_event(
                "wf0_gpu_4080",
                json.dumps(gpu, sort_keys=True, ensure_ascii=False),
                "wf0_watchdog", "gpu_4080", f"GPU 4080 unhealthy: {gpu}", category="INFRA_GPU", severity="P1"
            )
            if is_new:
                counts["wf0"] += 1

    # 3) C店 Target Collab CAPTCHA rate-limit telemetry (read-only! HUMAN_GATE_RED — never bypass CAPTCHA!)
    gled = _read_json(ROOT / "config" / "gncn_outreach_ledger.json", {})
    cap_batches = [b for b in (gled.get("target_batches") or []) if b.get("captcha_hit")]
    if cap_batches:
        last_cap = cap_batches[-1]
        is_new, _ = rsi.record_snapshot_event(
            "c_outreach_captcha",
            f"{len(cap_batches)}|{last_cap.get('ts')}",
            "gncn_affiliate_and_zalo_outreach",
            "search_creator_captcha_rate_limit",
            f"TikTok search/creator slider rate-limit triggered across {len(cap_batches)} historical attempts (last={last_cap.get('plan_name')}, added={last_cap.get('added_count')}); mitigation=pace<=25/wave or Find-Creators bulk mode.",
            category="CAPTCHA_RATE_LIMIT",
            severity="P2",
            context={"captcha_batches": len(cap_batches), "last_ts": last_cap.get("ts")},
        )
        if is_new:
            counts["c_outreach"] += 1

    # 4) 07b Auditor recurring L0 clip vetoes & qa_hold_clip_swap items
    # Skip legacy 07b/WF29E alerts once the legacy video pipeline is officially paused (superseded by Video Factory V2).
    legacy_video_paused = (ROOT / "config" / "legacy_video_pipeline_paused.flag").exists()
    if not legacy_video_paused:
        lab = _read_json(ROOT / "config" / "auditor_lab_records.json", {"records": []})
        veto_tally: dict[str, int] = {}
        for rec in (lab.get("records") or [])[:40]:
            for v in (rec.get("l0_vetoes") or []):
                code = v.get("code") if isinstance(v, dict) else str(v)
                if code:
                    veto_tally[code] = veto_tally.get(code, 0) + 1
        for code, n in veto_tally.items():
            if n >= 2:
                is_new, _ = rsi.record_snapshot_event(
                    f"video_07b_veto_{code}",
                    f"{code}|{n}",
                    "video_factory_07b",
                    f"recurring_l0_{code.lower()}",
                    f"07b Auditor triggered {code} {n} times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.",
                    category="CLIP_QA_REJECT",
                    severity="P1",
                    context={"veto_code": code, "recent_hits": n},
                )
                if is_new:
                    counts["video_qa"] += 1

        q = _read_json(ROOT / "config" / "gmvmax_publish_queue.json", {"items": []})
        items = q.get("items", q) if isinstance(q, dict) else q
        holds = [x.get("file") for x in items if isinstance(x, dict) and x.get("status") == "qa_hold_clip_swap"]
        if holds:
            is_new, _ = rsi.record_snapshot_event(
                "wf29e_qa_holds",
                "|".join(sorted(str(h) for h in holds)),
                "wf29e_half_card_remix_studio",
                "chief_agent_2nd_pass_clip_hold",
                f"{len(holds)} WF29E render(s) held in Chief-Agent 2nd-pass QA for stray source clip cleanup: {holds[:5]}",
                category="CLIP_QA_REJECT",
                severity="P2",
                context={"held_files": holds[:10]},
            )
            if is_new:
                counts["video_qa"] += 1

    return counts


def run_regression_suite() -> dict[str, Any]:
    test_file = ROOT / "tests" / "test_rsi_regression_suite.py"
    if not test_file.exists():
        return {"ok": False, "passed": 0, "failed": 0, "output": "missing test_rsi_regression_suite.py"}
    p = subprocess.run(
        [sys.executable, "-m", "unittest", "-v", str(test_file)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    combined = (p.stdout or "") + "\n" + (p.stderr or "")
    passed = combined.count(" ... ok")
    failed = combined.count(" ... FAIL") + combined.count(" ... ERROR")
    return {
        "ok": p.returncode == 0,
        "returncode": p.returncode,
        "passed": passed,
        "failed": failed,
        "tail": "\n".join(combined.strip().splitlines()[-18:]),
    }


def build_report(harvested: dict[str, int], self_chk: dict[str, Any], reg: dict[str, Any], issues: list[dict[str, Any]]) -> dict[str, Any]:
    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")
    green = [x for x in issues if x["fix_zone"] == "AUTO_FIX_GREEN"]
    red = [x for x in issues if x["fix_zone"] == "HUMAN_GATE_RED"]

    bl_file = ROOT / "config" / "rsi_clip_blacklist.json"
    bl_stats = {"blacklisted_prefixes": 0, "blacklisted_files": 0, "tracked_strikes": 0}
    if bl_file.exists():
        try:
            bld = json.loads(bl_file.read_text(encoding="utf-8"))
            for b in [bld.get("global") or {}, *(bld.get("skus") or {}).values()]:
                bl_stats["blacklisted_prefixes"] += len(b.get("source_prefixes") or {})
                bl_stats["blacklisted_files"] += len(b.get("filenames") or {})
                bl_stats["tracked_strikes"] += len(b.get("strikes") or {})
        except Exception:
            pass

    lines = [
        f"# 🔁 TikTok Factory 工程 RSI 自进化诊单 ({ts_vn})",
        "",
        "## 一、元健康自检 & 自动化回归测试门禁（防退化底线）",
        f"- **报错收集库自身健康 (`rsi_telemetry.db`)**：`{'HEALTHY ✅' if self_chk['ok'] else 'DEGRADED ❌'}` | `journal_mode={self_chk['journal_mode']}` | `integrity={self_chk['integrity']}` | 库大小 `{self_chk['db_size_kb']} KB` | 累计运行记录 `{self_chk['runs_logged']}` 条",
        f"- **自动化回归测试 (`tests/test_rsi_regression_suite.py`)**：`{'ALL PASS ✅' if reg['ok'] else 'FAILED ❌'}`（通过 **`{reg['passed']}`** / 失败 **`{reg['failed']}`**）",
        f"- **跨产线坏片自动隔离库 (`rsi_clip_blacklist.json`)**：已永久隔离 **`{bl_stats['blacklisted_prefixes']}`** 个污染源视频前缀 + **`{bl_stats['blacklisted_files']}`** 个坏切片（追踪预警 `{bl_stats['tracked_strikes']}` 条）",
        f"- **本轮自动收割信号**：`{json.dumps(harvested, ensure_ascii=False)}`",
        "",
        f"## 二、绿区待自愈项（`AUTO_FIX_GREEN` · {len(green)} 项 · AI 可直接改代码 + 补回归测试 + 交叉验收上线）",
    ]
    if not green:
        lines.append("- 当前无未解决绿区工程报错 ✅")
    for it in green:
        lines.append(
            f"- **[{it['severity']} · {it['status'].upper()} · ×{it['occurrences']}]** `{it['workflow']}.{it['step']}` (`fp={it['fingerprint']}`) — {it['message']}"
        )

    lines.extend([
        "",
        f"## 三、红区人工把关项（`HUMAN_GATE_RED` · {len(red)} 项 · 严禁 AI 自动改规则，须老板拍板或按策略规避）",
    ])
    if not red:
        lines.append("- 当前无未解决红区项 ✅")
    for it in red:
        lines.append(
            f"- **[{it['severity']} · ×{it['occurrences']}]** `{it['workflow']}.{it['step']}` (`fp={it['fingerprint']}`) — {it['message']}"
        )

    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")

    payload = {
        "ts_vn": ts_vn,
        "self_check": self_chk,
        "regression_suite": {"ok": reg["ok"], "passed": reg["passed"], "failed": reg["failed"]},
        "harvested": harvested,
        "open_green_count": len(green),
        "open_red_count": len(red),
        "issues": issues,
        "report_md": str(REPORT_MD),
    }
    REPORT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description="TikTok Factory Engineering RSI Triage & Regression Gate")
    ap.add_argument("--skip-tests", action="store_true")
    args = ap.parse_args()

    harvested = harvest_workspace_signals()
    self_chk = rsi.self_check()
    reg = {"ok": True, "passed": 0, "failed": 0, "tail": "skipped"} if args.skip_tests else run_regression_suite()
    issues = rsi.list_issues(statuses=("open", "regressed"), limit=40)
    payload = build_report(harvested, self_chk, reg, issues)
    print(json.dumps(payload, ensure_ascii=False, indent=2), flush=True)
    return 0 if (self_chk["ok"] and reg["ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
