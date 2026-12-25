#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF3H-Clean: B店 (`Kim Cát Tâm Điện`, 7494953502464379278) Pure-Zombie Target-Invitation Auto-Cleaner.

Why this exists (Boss approved 2026-12-25 15:44 CST):
  TikTok Shop VN caps concurrent active target invitations (`group_status == 1`) at `1,000`
  (`effective_group_cnt_limit: 1000`). At 36 plans/day (1,800 creators/day), B-shop would hit
  1,000 active plans in ~4-5 days unless old 0-accept zombie plans are cleaned automatically.

5-Lock Ironclad Safety Guarantees:
  1. Hard-locked to B-shop `7494953502464379278` (hard-rejects C-shop `7495154641057121753`, 0 C-shop/Ads touch).
  2. Triggers ONLY when active plans >= `trigger_threshold` (default 880) unless `--force` is passed.
  3. Local 6-field Pure-Zombie filter: `group_status == 1`, `age_days >= min_age_days` (default 14.0),
     `creator_added_cnt == 0`, `creator_posted_cnt == 0`, `sample_detail` all 0, `item_sold` all 0.
  4. Official Server-Side Pre-Flight Verification (`invitation_group/product_creator_relation`):
     ONLY terminates if TikTok's own server confirms `has_bind_relation == False`,
     `has_active_sample_request == False`, `impact_creator_cnt == 0`, `impact_product_cnt == 0`.
  5. Gentle pacing (0.9-1.5s/plan) + instant CAPTCHA/risk circuit-breaker + full audit ledger.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
import silent_win  # noqa: F401
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, goto_and_wait_ready, has_captcha
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
B_SHOP_ID = "7494953502464379278"
C_SHOP_ID = "7495154641057121753"
TARGET_INV_URL = f"https://affiliate.tiktok.com/affiliate/collaboration/target-invitation?shop_region=VN&shop_id={B_SHOP_ID}"
LEDGER_PATH = ROOT / "config" / "wf3h_b_zombie_clean_ledger.json"
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"

DEFAULT_TRIGGER_THRESHOLD = 880
DEFAULT_TARGET_ACTIVE = 760
DEFAULT_MIN_AGE_DAYS = 14.0
DEFAULT_MAX_CLOSE = 80


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def validate_b_shop_only(shop_id: str) -> tuple[bool, str]:
    sid = str(shop_id or "").strip()
    if sid == C_SHOP_ID:
        return False, "L0_FORBIDDEN_C_SHOP"
    if sid != B_SHOP_ID:
        return False, f"ONLY_B_SHOP_ALLOWED(got={sid})"
    return True, "ok"


def is_pure_zombie_plan(item: dict[str, Any], now_ms: float, min_age_days: float = DEFAULT_MIN_AGE_DAYS) -> tuple[bool, str]:
    """Pure deterministic safety filter. Returns (eligible, reason)."""
    if not isinstance(item, dict):
        return False, "invalid_item"
    sid = str(item.get("shop_id") or B_SHOP_ID)
    if sid == C_SHOP_ID:
        return False, "forbidden_c_shop"
    if int(item.get("group_status") or 0) != 1:
        return False, "not_active"
    added = int(item.get("creator_added_cnt") or 0)
    posted = int(item.get("creator_posted_cnt") or 0)
    if added > 0:
        return False, f"has_accepted_creators({added})"
    if posted > 0:
        return False, f"has_posted_creators({posted})"
    sd = item.get("sample_detail") or {}
    samp_total = (
        int(sd.get("apply_total") or 0)
        + int(sd.get("approve_cnt") or 0)
        + int(sd.get("wait_approve_cnt") or 0)
    )
    if samp_total > 0:
        return False, f"has_sample_activity({samp_total})"
    sold_total = sum(int(p.get("item_sold") or 0) for p in (item.get("product_list") or []) if isinstance(p, dict))
    if sold_total > 0:
        return False, f"has_sales({sold_total})"
    start_ms = float(item.get("start_time") or item.get("update_time") or 0)
    if start_ms <= 0:
        return False, "missing_timestamp"
    age_days = (float(now_ms) - start_ms) / 86_400_000.0
    if age_days < float(min_age_days):
        return False, f"too_young({age_days:.1f}d<{min_age_days}d)"
    return True, f"pure_zombie({age_days:.1f}d)"


def is_server_relation_safe(rel_resp: dict[str, Any]) -> tuple[bool, str]:
    """Verify TikTok's official product_creator_relation pre-flight response confirms 0 impact."""
    if not isinstance(rel_resp, dict) or int(rel_resp.get("code", -1)) != 0:
        return False, f"relation_api_err({rel_resp})"
    if bool(rel_resp.get("has_bind_relation")):
        return False, "server_has_bind_relation"
    if bool(rel_resp.get("has_active_sample_request")):
        return False, "server_has_active_sample_request"
    if int(rel_resp.get("impact_creator_cnt") or 0) > 0:
        return False, f"server_impact_creator({rel_resp.get('impact_creator_cnt')})"
    if int(rel_resp.get("impact_product_cnt") or 0) > 0:
        return False, f"server_impact_product({rel_resp.get('impact_product_cnt')})"
    return True, "zero_impact_verified"


def _load_ledger() -> dict[str, Any]:
    if LEDGER_PATH.exists():
        try:
            return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"shop_id": B_SHOP_ID, "total_closed": 0, "runs": [], "closed_ids": []}


def _save_ledger(d: dict[str, Any]) -> None:
    d["updated_at_vn"] = _now_vn()
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LEDGER_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(LEDGER_PATH)


def _append_ops_log(summary: str, details: dict[str, Any]) -> None:
    try:
        rows = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8")) if OPS_LOG_PATH.exists() else []
        if not isinstance(rows, list):
            rows = []
        rows.append({
            "ts_vn": _now_vn(),
            "actor": "antigravity",
            "shop": "B店(Kim Cát Tâm Điện)",
            "workflow": "wf3h_b_zombie_plan_cleaner",
            "summary": summary,
            "details": details,
        })
        OPS_LOG_PATH.write_text(json.dumps(rows[-300:], ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def run_cleaner(
    cdp_port: int = 9223,
    trigger_threshold: int = DEFAULT_TRIGGER_THRESHOLD,
    target_active: int = DEFAULT_TARGET_ACTIVE,
    min_age_days: float = DEFAULT_MIN_AGE_DAYS,
    max_close: int = DEFAULT_MAX_CLOSE,
    apply: bool = False,
    force: bool = False,
    shop_id: str = B_SHOP_ID,
) -> dict[str, Any]:
    ok_shop, shop_msg = validate_b_shop_only(shop_id)
    if not ok_shop:
        raise ValueError(f"Blocked by L0 guard: {shop_msg}")

    t0 = time.time()
    out: dict[str, Any] = {
        "ts_vn": _now_vn(),
        "shop_id": B_SHOP_ID,
        "apply": bool(apply),
        "force": bool(force),
        "trigger_threshold": int(trigger_threshold),
        "target_active": int(target_active),
        "min_age_days": float(min_age_days),
        "active_before": 0,
        "limit": 1000,
        "zombie_candidates": 0,
        "closed_count": 0,
        "skipped_server_guard": 0,
        "active_after": 0,
        "closed_plans": [],
        "captcha": False,
        "note": "",
    }

    with acquire_cdp_lock("WF3H_B_ZOMBIE_CLEANER", wait_timeout_s=180, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            pg = br.contexts[0].new_page()
            try:
                rd = goto_and_wait_ready(
                    pg,
                    TARGET_INV_URL,
                    ready_text_any=("定向合作", "邀请名称", "Target collaboration"),
                    min_text_len=80,
                    nav_timeout_ms=40000,
                    ready_timeout_ms=25000,
                    settle_ms=1500,
                    retries=1,
                    workflow="wf3h_b_zombie_plan_cleaner",
                    step="load_target_inv",
                )
                if rd.get("captcha") or has_captcha(pg):
                    out["captcha"] = True
                    out["note"] = "captcha_on_load_aborted"
                    return out
                if not rd.get("ready"):
                    out["note"] = f"page_not_ready:{rd.get('reason')}"
                    return out

                # 1) Live active plan count + ceiling check + scan all active pages
                scan = pg.evaluate(
                    """async (shopId) => {
                        const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${shopId}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                        async function post(path, body) {
                            const r = await window.fetch(path + '?' + q, {
                                method: 'POST', credentials: 'include',
                                headers: {'content-type': 'application/json'},
                                body: JSON.stringify(body || {})
                            });
                            return r.json();
                        }
                        const rl = await post('/api/v1/oec/affiliate/seller/invitation_group/rate_limit_info', {});
                        const limit = Number((((rl || {}).data || {}).rule || {}).effective_group_cnt_limit || 1000);
                        const activeItems = [];
                        for (let page = 1; page <= 25; page++) {
                            const sr = await post('/api/v1/oec/affiliate/seller/invitation_group/search', {
                                search_params: {
                                    query_items: [],
                                    filter_accept_status: 3,
                                    search_group_type: [1, 5, 3, 2, 9, 7, 10],
                                    group_status: [1]
                                },
                                page_size: 50,
                                cur_page: page
                            });
                            if (Number((sr || {}).code) === 10000 || /captcha|verify|频繁/i.test(String((sr || {}).message || ''))) {
                                return {captcha: true, msg: (sr || {}).message};
                            }
                            const lst = ((sr || {}).data || {}).invitation_list || [];
                            if (!lst.length) break;
                            for (const it of lst) {
                                if (Number(it.group_status) === 1) activeItems.push(it);
                            }
                            if (lst.length < 50) break;
                        }
                        return {captcha: false, limit, now_ms: Date.now(), active_items: activeItems};
                    }""",
                    B_SHOP_ID,
                )
                if scan.get("captcha"):
                    out["captcha"] = True
                    out["note"] = f"captcha_on_scan:{scan.get('msg')}"
                    return out

                active_items = scan.get("active_items") or []
                now_ms = float(scan.get("now_ms") or time.time() * 1000.0)
                active_before = len(active_items)
                out["active_before"] = active_before
                out["active_after"] = active_before
                out["limit"] = int(scan.get("limit") or 1000)

                zombies: list[dict[str, Any]] = []
                for it in active_items:
                    elig, _ = is_pure_zombie_plan(it, now_ms=now_ms, min_age_days=min_age_days)
                    if elig:
                        start_ms = float(it.get("start_time") or it.get("update_time") or 0)
                        age_d = round((now_ms - start_ms) / 86_400_000.0, 1)
                        zombies.append({
                            "id": str(it.get("id") or ""),
                            "name": str(it.get("name") or ""),
                            "group_type": int(it.get("group_type") or 1),
                            "age_days": age_d,
                            "creator_cnt": int(it.get("creator_cnt") or 0),
                        })
                # Sort oldest first
                zombies.sort(key=lambda x: -x["age_days"])
                out["zombie_candidates"] = len(zombies)

                if (not force) and active_before < int(trigger_threshold):
                    out["note"] = f"healthy_below_threshold({active_before}<{trigger_threshold}; {len(zombies)} pure >{min_age_days:g}d zombies ready)"
                    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
                    return out

                need_close = max(0, active_before - int(target_active)) if not force else min(len(zombies), int(max_close))
                quota_to_close = min(len(zombies), int(max_close), need_close if need_close > 0 else int(max_close))
                plan_batch = zombies[:quota_to_close]

                if not apply:
                    out["note"] = f"dry_run: would close {len(plan_batch)} / {len(zombies)} pure zombies (active {active_before} -> ~{active_before - len(plan_batch)})"
                    out["preview_oldest_10"] = plan_batch[:10]
                    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
                    return out

                # 2) Execute server-verified pre-flight relation check + gentle paced terminate
                exec_res = pg.evaluate(
                    """async (p) => {
                        const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${p.shop_id}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                        const sleep = ms => new Promise(r => setTimeout(r, ms));
                        const hasCap = () => {
                            const t = (document.body && document.body.innerText) || '';
                            return t.includes('请完成下列验证后继续') || t.includes('拖动滑块');
                        };
                        async function post(path, body) {
                            if (hasCap()) return {code: -999, captcha: true, message: 'DOM CAPTCHA'};
                            const r = await window.fetch(path + '?' + q, {
                                method: 'POST', credentials: 'include',
                                headers: {'content-type': 'application/json'},
                                body: JSON.stringify(body || {})
                            });
                            const j = await r.json();
                            const cap = r.status === 429 || Number(j.code) === 10000 || /captcha|verify|risk|频繁/i.test(String(j.message || '')) || hasCap();
                            return {...j, _captcha: cap};
                        }
                        const closed = [];
                        const skipped = [];
                        let captcha = false;
                        for (const z of p.batch) {
                            // Lock 4: Official server-side zero-impact pre-flight verification!
                            const rel = await post('/api/v1/oec/affiliate/seller/invitation_group/product_creator_relation', {
                                invitation_group_id: z.id,
                                sample_request_status: [1, 2, 5, 4],
                                check_type: 1
                            });
                            if (rel._captcha) { captcha = true; break; }
                            const safe = (
                                Number(rel.code) === 0 &&
                                !rel.has_bind_relation &&
                                !rel.has_active_sample_request &&
                                Number(rel.impact_creator_cnt || 0) === 0 &&
                                Number(rel.impact_product_cnt || 0) === 0
                            );
                            if (!safe) {
                                skipped.push({id: z.id, name: z.name, rel_code: rel.code, bind: rel.has_bind_relation, samp: rel.has_active_sample_request, imp_c: rel.impact_creator_cnt});
                                await sleep(600);
                                continue;
                            }
                            const tr = await post('/api/v1/oec/affiliate/seller/invitation_group/terminate', {
                                invitation_group_id: z.id,
                                group_type: z.group_type || 1
                            });
                            if (tr._captcha) { captcha = true; break; }
                            if (Number(tr.code) === 0) {
                                closed.push(z);
                            } else {
                                skipped.push({id: z.id, name: z.name, term_code: tr.code, term_msg: tr.message});
                            }
                            await sleep(900 + Math.floor(Math.random() * 600));
                        }
                        return {closed, skipped, captcha};
                    }""",
                    {"shop_id": B_SHOP_ID, "batch": plan_batch},
                )
                closed_list = exec_res.get("closed") or []
                skipped_list = exec_res.get("skipped") or []
                out["closed_count"] = len(closed_list)
                out["skipped_server_guard"] = len(skipped_list)
                out["closed_plans"] = closed_list
                out["captcha"] = bool(exec_res.get("captcha"))
                out["active_after"] = max(0, active_before - len(closed_list))
                out["note"] = (
                    f"closed={len(closed_list)} pure >{min_age_days:g}d zombies "
                    f"(active {active_before} -> {out['active_after']} / {out['limit']})"
                )

                if closed_list:
                    led = _load_ledger()
                    led["total_closed"] = int(led.get("total_closed") or 0) + len(closed_list)
                    existing_ids = set(led.get("closed_ids") or [])
                    existing_ids.update(x["id"] for x in closed_list)
                    led["closed_ids"] = sorted(existing_ids)[-2000:]
                    led.setdefault("runs", []).append({
                        "ts_vn": out["ts_vn"],
                        "active_before": active_before,
                        "active_after": out["active_after"],
                        "closed_count": len(closed_list),
                        "skipped_server_guard": len(skipped_list),
                        "sample_ids": [x["id"] for x in closed_list[:5]],
                    })
                    led["runs"] = led["runs"][-60:]
                    _save_ledger(led)
                    _append_ops_log(out["note"], {"closed_count": len(closed_list), "active_before": active_before, "active_after": out["active_after"]})
            finally:
                try:
                    pg.close()
                except Exception:
                    pass

    if rsi is not None:
        rsi.record_run("wf3h_b_zombie_plan_cleaner", not out["captcha"], time.time() - t0, summary=out["note"])
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="B店 Pure-Zombie Target-Invitation Auto-Cleaner (5-Lock Zero-Impact Guard)")
    ap.add_argument("--cdp-port", type=int, default=9223)
    ap.add_argument("--trigger-threshold", type=int, default=DEFAULT_TRIGGER_THRESHOLD)
    ap.add_argument("--target-active", type=int, default=DEFAULT_TARGET_ACTIVE)
    ap.add_argument("--min-age-days", type=float, default=DEFAULT_MIN_AGE_DAYS)
    ap.add_argument("--max-close", type=int, default=DEFAULT_MAX_CLOSE)
    ap.add_argument("--apply", action="store_true", help="Actually terminate verified 0-impact >14d zombies")
    ap.add_argument("--force", action="store_true", help="Run even if active count < trigger_threshold")
    args = ap.parse_args()
    run_cleaner(
        cdp_port=args.cdp_port,
        trigger_threshold=args.trigger_threshold,
        target_active=args.target_active,
        min_age_days=args.min_age_days,
        max_close=args.max_close,
        apply=args.apply,
        force=args.force,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
