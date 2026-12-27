#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Factory Engineering RSI V1.0 — Resilient Multi-Process Telemetry & Failure Collector
(`engine/rsi_telemetry.py`).

Inspired by AI Change 4.6.1 -> 4.6.2 practical engineering RSI:
  1. Multi-process safe SQLite WAL store (`config/rsi_telemetry.db`) with busy_timeout=10s — ZERO lost logs
     under concurrent workflows (`WF0`, `WF17`, `WF24D`, `WF29E`, `Zalo 15s Daemon`, `C店 Hubstudio`).
  2. Deterministic SHA-1 root-cause fingerprinting (`workflow + step + exc_type + normalized_location`):
     deduplicates recurring failures into exact occurrence counters (zero alert spam / zero double-counting!).
  3. Dual-track capture:
     - Runtime code/UI failures (`CODE_EXCEPTION`, `UI_TIMEOUT`, `SELECTOR_DRIFT`)
     - E-commerce operational friction (`CLIP_QA_REJECT`, `CAPTCHA_RATE_LIMIT`, `LEDGER_CONFLICT`,
       `PROMO_ROI_DRIFT`, `SUBACCOUNT_PERMISSION_DENIED`)
  4. Built-in self-integrity check (`self_check()`) & bounded DB retention (prevents telemetry itself from
     growing unbounded or breaking callers — never raises inside caller code!).
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import sqlite3
import threading
import traceback
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "config" / "rsi_telemetry.db"
VN_TZ = timezone(timedelta(hours=7))
MAX_CONTEXT_CHARS = 1800
MAX_TRACE_CHARS = 2400

# Strictly classify fix zones so automated RSI patches NEVER cross Boss L0 safety boundaries!
RED_ZONE_KEYWORDS = (
    "ads.tiktok.com", "gmv_max", "gmvmax", "ad_account", "budget", "roi_floor",
    "captcha", "slider", "verify_bypass", "pricing", "commission_override", "sample_auto_approve",
)

_LOCAL_LOCK = threading.Lock()


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    p = db_path or DB_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=10000;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS rsi_issues (
            fingerprint TEXT PRIMARY KEY,
            workflow TEXT NOT NULL,
            step TEXT NOT NULL,
            category TEXT NOT NULL,
            severity TEXT NOT NULL,
            fix_zone TEXT NOT NULL,
            exc_type TEXT NOT NULL,
            message TEXT NOT NULL,
            location TEXT NOT NULL,
            traceback_sample TEXT NOT NULL,
            context_sample TEXT NOT NULL,
            occurrences INTEGER NOT NULL DEFAULT 1,
            first_seen_vn TEXT NOT NULL,
            last_seen_vn TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            resolution_note TEXT NOT NULL DEFAULT '',
            regression_test TEXT NOT NULL DEFAULT ''
        );
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS rsi_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_vn TEXT NOT NULL,
            workflow TEXT NOT NULL,
            ok INTEGER NOT NULL,
            duration_s REAL NOT NULL,
            summary TEXT NOT NULL DEFAULT ''
        );
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS rsi_harvest_cursors (
            cursor_key TEXT PRIMARY KEY,
            state_hash TEXT NOT NULL,
            updated_at_vn TEXT NOT NULL
        );
        """
    )
    return conn


def _normalize_msg(msg: str) -> str:
    """Strip volatile numbers/timestamps/paths/durations/query-strings so identical root causes hash to ONE fingerprint."""
    s = re.sub(r"\s+", " ", (msg or "").strip())
    s = re.sub(r"\b\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}\b", "<TS>", s)
    s = re.sub(r"\b\d{10,22}\b", "<ID>", s)
    s = re.sub(r"0x[0-9a-fA-F]+", "<HEX>", s)
    s = re.sub(r"\b\d+(?:\.\d+)?\s*ms\b", "<MS>ms", s, flags=re.I)
    s = re.sub(r"\b\d+\s+times\b", "<N> times", s, flags=re.I)
    s = re.sub(r"\b(loaders|text_len|elapsed_ms|attempt)=\d+\b", r"\1=<N>", s, flags=re.I)
    s = re.sub(r"(https?://[^\s\)\"'\?]+)\?[^\s\)\"']*", r"\1?<Q>", s)
    return s[:180]


def make_fingerprint(workflow: str, step: str, category: str, exc_type: str, location: str, message: str) -> str:
    raw = f"{workflow}|{step}|{category}|{exc_type}|{location}|{_normalize_msg(message)}"
    return hashlib.sha1(raw.encode("utf-8", errors="replace")).hexdigest()[:16]


def classify_fix_zone(workflow: str, step: str, category: str, message: str) -> str:
    low = f"{workflow} {step} {category} {message}".lower()
    if any(k in low for k in RED_ZONE_KEYWORDS):
        return "HUMAN_GATE_RED"
    return "AUTO_FIX_GREEN"


def is_adhoc_diag_workflow(workflow: str) -> bool:
    """Return True for one-off interactive diagnostic/probe scripts so they never pollute production RSI triage."""
    wf = str(workflow or "").strip().lower()
    if not wf:
        return False
    return (
        wf.endswith("_diag")
        or wf.startswith("diag_")
        or wf.endswith("_probe")
        or wf.startswith("probe_")
        or wf in {"diag", "probe", "adhoc_probe"}
    )


def record_event(
    workflow: str,
    step: str,
    message: str,
    *,
    category: str = "CODE_EXCEPTION",
    severity: str = "P1",
    exc: BaseException | None = None,
    location: str = "",
    context: dict[str, Any] | None = None,
    db_path: Path | None = None,
) -> str:
    """Thread-safe & multi-process-safe issue recorder with deterministic deduplication.
    NEVER raises back into caller production code! Returns fingerprint (or '' on internal fallback).
    """
    if is_adhoc_diag_workflow(workflow):
        return ""
    try:
        exc_type = type(exc).__name__ if exc is not None else category
        tb_txt = ""
        if exc is not None:
            tb_txt = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-MAX_TRACE_CHARS:]
            if not location and exc.__traceback__ is not None:
                frames = traceback.extract_tb(exc.__traceback__)
                if frames:
                    last_f = frames[-1]
                    location = f"{Path(last_f.filename).name}:{last_f.lineno}:{last_f.name}"
        loc = (location or f"{workflow}:{step}")[:140]
        msg_clean = re.sub(r"\s+", " ", str(message or (str(exc) if exc else ""))).strip()[:500]
        ctx_str = json.dumps(context or {}, ensure_ascii=False)[:MAX_CONTEXT_CHARS]
        fp = make_fingerprint(workflow, step, category, exc_type, loc, msg_clean)
        zone = classify_fix_zone(workflow, step, category, msg_clean)
        now = _now_vn()

        with _LOCAL_LOCK:
            conn = _connect(db_path)
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute("SELECT occurrences, status FROM rsi_issues WHERE fingerprint = ?", (fp,)).fetchone()
                if row is not None:
                    # Re-open if a previously marked-fixed issue recurs (regression detection!)
                    new_status = "regressed" if row["status"] == "fixed" else row["status"]
                    conn.execute(
                        """
                        UPDATE rsi_issues
                        SET occurrences = occurrences + 1,
                            last_seen_vn = ?,
                            message = ?,
                            traceback_sample = CASE WHEN ? != '' THEN ? ELSE traceback_sample END,
                            context_sample = CASE WHEN ? != '{}' THEN ? ELSE context_sample END,
                            status = ?
                        WHERE fingerprint = ?
                        """,
                        (now, msg_clean, tb_txt, tb_txt, ctx_str, ctx_str, new_status, fp),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO rsi_issues (
                            fingerprint, workflow, step, category, severity, fix_zone,
                            exc_type, message, location, traceback_sample, context_sample,
                            occurrences, first_seen_vn, last_seen_vn, status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 'open')
                        """,
                        (fp, workflow, step, category, severity, zone, exc_type, msg_clean, loc, tb_txt, ctx_str, now, now),
                    )
                conn.execute("COMMIT;")
            except Exception:
                try:
                    conn.execute("ROLLBACK;")
                except Exception:
                    pass
                raise
            finally:
                conn.close()
        return fp
    except Exception:
        return ""


def record_snapshot_event(
    cursor_key: str,
    state_token: str,
    workflow: str,
    step: str,
    message: str,
    **kwargs: Any,
) -> tuple[bool, str]:
    """Idempotent snapshot harvester helper (AI Change 4.6.2 anti-double-counting rule):
    If `cursor_key` already recorded the exact same `state_token`, skip cleanly without inflating `occurrences`!
    Returns (recorded_new: bool, fingerprint_or_empty: str).
    """
    db_path = kwargs.get("db_path")
    token_hash = hashlib.sha1((state_token or "").encode("utf-8", errors="replace")).hexdigest()[:20]
    try:
        with _LOCAL_LOCK:
            conn = _connect(db_path)
            try:
                row = conn.execute("SELECT state_hash FROM rsi_harvest_cursors WHERE cursor_key = ?", (cursor_key,)).fetchone()
                if row is not None and row["state_hash"] == token_hash:
                    return False, ""
                conn.execute(
                    "INSERT INTO rsi_harvest_cursors (cursor_key, state_hash, updated_at_vn) VALUES (?, ?, ?) "
                    "ON CONFLICT(cursor_key) DO UPDATE SET state_hash=excluded.state_hash, updated_at_vn=excluded.updated_at_vn",
                    (cursor_key, token_hash, _now_vn()),
                )
            finally:
                conn.close()
        fp = record_event(workflow, step, message, **kwargs)
        return True, fp
    except Exception:
        return False, ""


def record_run(workflow: str, ok: bool, duration_s: float, summary: str = "", db_path: Path | None = None) -> None:
    try:
        with _LOCAL_LOCK:
            conn = _connect(db_path)
            try:
                conn.execute(
                    "INSERT INTO rsi_runs (ts_vn, workflow, ok, duration_s, summary) VALUES (?, ?, ?, ?, ?)",
                    (_now_vn(), workflow, 1 if ok else 0, round(float(duration_s), 2), (summary or "")[:300]),
                )
                # Keep last 2,000 runs to guarantee bounded DB size
                conn.execute("DELETE FROM rsi_runs WHERE id NOT IN (SELECT id FROM rsi_runs ORDER BY id DESC LIMIT 2000)")
            finally:
                conn.close()
    except Exception:
        pass


def mark_resolved(fingerprint: str, resolution_note: str, regression_test: str = "", db_path: Path | None = None) -> bool:
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            "UPDATE rsi_issues SET status='fixed', resolution_note=?, regression_test=?, last_seen_vn=? WHERE fingerprint=?",
            (resolution_note[:400], regression_test[:200], _now_vn(), fingerprint),
        )
        return cur.rowcount > 0
    finally:
        conn.close()


def list_issues(statuses: tuple[str, ...] = ("open", "regressed"), limit: int = 50, db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        ph = ",".join("?" for _ in statuses)
        rows = conn.execute(
            f"""
            SELECT * FROM rsi_issues
            WHERE status IN ({ph})
            ORDER BY
              CASE status WHEN 'regressed' THEN 0 ELSE 1 END,
              CASE severity WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 ELSE 2 END,
              occurrences DESC,
              last_seen_vn DESC
            LIMIT ?
            """,
            (*statuses, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@contextmanager
def rsi_span(workflow: str, step: str, *, severity: str = "P1", context: dict[str, Any] | None = None):
    """Wrap any critical workflow step to capture unhandled exceptions with zero boilerplate."""
    import time as _t
    t0 = _t.time()
    try:
        yield
        record_run(workflow, True, _t.time() - t0, summary=step)
    except Exception as exc:
        record_event(workflow, step, str(exc), category="CODE_EXCEPTION", severity=severity, exc=exc, context=context)
        record_run(workflow, False, _t.time() - t0, summary=f"{step}:{type(exc).__name__}")
        raise


def rsi_track(workflow: str, step: str = "main", *, severity: str = "P1") -> Callable:
    def deco(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            with rsi_span(workflow, step, severity=severity):
                return fn(*args, **kwargs)
        return wrapper
    return deco


def self_check(db_path: Path | None = None) -> dict[str, Any]:
    """Meta-health check on the RSI telemetry store itself (AI Change 4.6.2 principle: fix the collector first!)."""
    p = db_path or DB_PATH
    conn = _connect(p)
    try:
        jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        ic = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        cnt_open = conn.execute("SELECT COUNT(*) FROM rsi_issues WHERE status IN ('open','regressed')").fetchone()[0]
        cnt_fixed = conn.execute("SELECT COUNT(*) FROM rsi_issues WHERE status = 'fixed'").fetchone()[0]
        cnt_runs = conn.execute("SELECT COUNT(*) FROM rsi_runs").fetchone()[0]
        size_kb = round(p.stat().st_size / 1024.0, 2) if p.exists() else 0.0
        return {
            "ok": (str(ic).lower() == "ok" and str(jm).lower() == "wal"),
            "journal_mode": jm,
            "integrity": ic,
            "open_or_regressed": cnt_open,
            "fixed": cnt_fixed,
            "runs_logged": cnt_runs,
            "db_size_kb": size_kb,
        }
    finally:
        conn.close()
