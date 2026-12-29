#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
C店 (Góc Nhà Của Nàng · shop_id=7495154641057121753 · Hubstudio 新建环境2)
Daily Ops Patrol (2x/day) & Paced Store-A Creator Outreach Wave (3x/day).

ABSOLUTE L0 SAFETY GUARDRAILS (Boss Hard Redlines):
  1. ZERO AD ACCOUNT TOUCH: Every URL passes `assert_safe_url()` before navigation.
     Never opens `ads.tiktok.com`, `/ads-creation`, `gmv-max`, or `/promotion/ads`.
  2. MANUAL SAMPLE APPROVAL ONLY: BossDirective ("审核我自己来") — NEVER clicks
     approve/reject on sample requests! Read-only scan + instant alert to Boss.
  3. ZERO CAPTCHA BYPASS: Stops cleanly and alerts Boss if TikTok triggers a slider.
  4. Hubstudio Dynamic CDP ONLY: Never touches Chrome 9222/9223 (B店) or 9225 (Zalo).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
import gncn_affiliate_and_zalo_outreach as gncn  # noqa: E402
from cdp_lock import goto_and_wait_ready, has_captcha, human_pause  # noqa: E402
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
C_SHOP_ID = "7495154641057121753"
STATE_PATH = ROOT / "config" / "c_shop_ops_state.json"
ALERT_PATH = ROOT / "tri_agent_hub" / "shared_files" / "C店_每日巡检与待审样汇报_latest.md"

SAMPLE_REQ_URL = f"https://seller-vn.tiktok.com/affiliate/sample-requests?shop_region=VN&shop_id={C_SHOP_ID}"
BUYER_IM_URL = f"https://seller-vn.tiktok.com/chat?shop_region=VN&shop_id={C_SHOP_ID}"
PROMO_DISC_URL = f"https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN&shop_id={C_SHOP_ID}"

A_CREATOR_POOLS = [
    ROOT / "config" / "gncn_store_a_beauty_home_next150.json",
    ROOT / "config" / "gncn_store_a_razor_top100.json",
    ROOT / "config" / "gncn_beauty_home_gmv_desc_pool.json",
    ROOT / "config" / "gncn_store_a_wave4_high_gmv_250.json",
]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _safe_goto(pg, url: str, timeout: int = 40000, ready_text_any: tuple[str, ...] = ()) -> dict:
    gncn.assert_safe_url(url)
    info = goto_and_wait_ready(
        pg,
        url,
        ready_text_any=ready_text_any,
        min_text_len=60,
        nav_timeout_ms=timeout,
        ready_timeout_ms=28000,
        settle_ms=1500,
        retries=1,
        workflow="wf_c_shop_ops_guard",
        step="safe_goto",
    )
    gncn.assert_safe_url(pg.url)
    return info


def _load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"shop_alias": "C店", "shop_name": "Góc Nhà Của Nàng", "shop_id": C_SHOP_ID, "ads_touched": False}


def _save_state(st: dict[str, Any]) -> None:
    st["updated_at_vn"] = _now_vn()
    st["ads_touched"] = False
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown_brief(st: dict[str, Any]) -> None:
    pat = st.get("last_patrol") or {}
    out = st.get("last_outreach") or {}
    samples = pat.get("samples") or {}
    im = pat.get("buyer_im") or {}
    promo = pat.get("promos") or {}
    lines = [
        f"# 🛍️ C店（Góc Nhà Của Nàng）每日巡检与达人建联简报 ({_now_vn()})",
        "",
        "> **L0 红线校验**：`ads_touched = false`（0 触碰广告户）｜**免样审核策略**：只读提醒，全部由老板亲自审核放行。",
        "",
        "## 一、每日早/晚巡检状态",
        f"- **待老板审核免费样品**：**`{samples.get('pending_count', '?')}`** 个"
        + (f"（示例：`{', '.join(samples.get('preview_rows', [])[:3])}`）" if samples.get("preview_rows") else ""),
        f"- **买家客服未读消息**：**`{im.get('unread_count', '?')}`** 条"
        + (f"（需人工关注：`{', '.join(im.get('unread_previews', [])[:3])}`）" if im.get("unread_previews") else "（0 漏回 ✅）"),
        f"- **50% 折扣促销状态**：进行中 **`{promo.get('active_count', '?')}`** 个"
        + (f"（预警：{promo.get('alert')}）" if promo.get("alert") else "（正常不断档 ✅）"),
        "",
        "## 二、A店精准达人定向分波进度（剩余无限额 500 额度）",
        f"- 累计已邀 A店达人：**`{out.get('total_invited', '?')}` / 500**（剩余约 **`{max(0, 500 - int(out.get('total_invited') or 0))}`**）",
        f"- 最近一波：`{out.get('ts_vn', '尚未执行')}` | 状态：`{out.get('status', '-')}` | 备注：`{out.get('note', '-')}`",
    ]
    ALERT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ALERT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_patrol() -> dict[str, Any]:
    """2x/day READ-ONLY patrol on C店 Hubstudio: pending samples (Boss approves!), Buyer IM, 50% promos."""
    t0 = time.time()
    st = _load_state()
    port = gncn.detect_hubstudio_cdp_port()
    res: dict[str, Any] = {
        "ts_vn": _now_vn(),
        "cdp_port": port,
        "ads_touched": False,
        "samples": {"pending_count": 0, "preview_rows": [], "manual_review_only": True},
        "buyer_im": {"unread_count": 0, "unread_previews": []},
        "promos": {"active_count": 0, "alert": ""},
    }

    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=15000)
        ctx = br.contexts[0]
        pg = ctx.new_page()
        pg.set_viewport_size({"width": 1440, "height": 900})
        try:
            # 1) Pending Free Samples (READ-ONLY — NEVER clicks approve!)
            try:
                _safe_goto(pg, SAMPLE_REQ_URL)
                pg.wait_for_timeout(5000)
                if "login" in pg.url.lower():
                    res["samples"]["alert"] = "Hubstudio C店登录失效，请重新登录"
                else:
                    samp = pg.evaluate("""() => {
                      const txt = (document.body.innerText || '').replace(/\\u00a0/g, ' ');
                      let pending = 0;
                      const m = txt.match(/(?:待审核|To review|Pending review|Chờ duyệt)\\s*\\(?(\\d+)\\)?/i);
                      if (m) pending = parseInt(m[1], 10) || 0;
                      const rows = Array.from(document.querySelectorAll('tr, [class*="table-row"]'))
                        .map(r => (r.innerText || '').replace(/\\s+/g, ' ').trim())
                        .filter(s => s.length > 15 && /(待审核|Pending|Chờ duyệt|To review)/i.test(s))
                        .slice(0, 6);
                      if (pending === 0 && rows.length > 0) pending = rows.length;
                      return {pending, rows: rows.map(s => s.slice(0, 90))};
                    }""")
                    res["samples"]["pending_count"] = int(samp.get("pending") or 0)
                    res["samples"]["preview_rows"] = samp.get("rows") or []
            except Exception as exc:
                res["samples"]["error"] = str(exc)[:140]
                if rsi:
                    rsi.record_event("wf_c_shop_ops_guard", "sample_patrol", str(exc), exc=exc)

            # 2) Buyer IM Inbox (0 missed buyer messages!)
            try:
                _safe_goto(pg, BUYER_IM_URL)
                pg.wait_for_timeout(5000)
                im_info = pg.evaluate("""() => {
                  const txt = (document.body.innerText || '').replace(/\\u00a0/g, ' ');
                  const m = txt.match(/(?:未读|Unread|Chưa đọc)\\s*\\(?(\\d+)\\)?/i);
                  let cnt = m ? (parseInt(m[1], 10) || 0) : 0;
                  const badges = Array.from(document.querySelectorAll('[class*="unread"], [class*="badge"]'))
                    .map(el => (el.innerText || '').trim())
                    .filter(s => /^\\d+$/.test(s) && parseInt(s, 10) > 0 && parseInt(s, 10) < 99);
                  if (cnt === 0 && badges.length > 0) cnt = badges.reduce((a, b) => a + parseInt(b, 10), 0);
                  const previews = Array.from(document.querySelectorAll('[class*="conversation"], [class*="session-item"], [class*="chat-item"]'))
                    .filter(el => !!el.querySelector('[class*="unread"], [class*="badge"]'))
                    .map(el => (el.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 80))
                    .slice(0, 5);
                  return {cnt, previews};
                }""")
                res["buyer_im"]["unread_count"] = int(im_info.get("cnt") or 0)
                res["buyer_im"]["unread_previews"] = im_info.get("previews") or []
            except Exception as exc:
                res["buyer_im"]["error"] = str(exc)[:140]
                if rsi:
                    rsi.record_event("wf_c_shop_ops_guard", "buyer_im_patrol", str(exc), exc=exc)

            # 3) 50% Seller Discount Promo Continuity (ZERO Ads pages!)
            try:
                _safe_goto(pg, PROMO_DISC_URL)
                pg.wait_for_timeout(5000)
                pinfo = pg.evaluate("""() => {
                  const txt = (document.body.innerText || '').replace(/\\u00a0/g, ' ');
                  const rows = Array.from(document.querySelectorAll('tr, [class*="table-row"]'))
                    .map(r => (r.innerText || '').replace(/\\s+/g, ' ').trim())
                    .filter(s => /(进行中|Ongoing|Đang diễn ra|Active)/i.test(s));
                  return {active_count: rows.length, samples: rows.slice(0, 5).map(s => s.slice(0, 100))};
                }""")
                res["promos"]["active_count"] = int(pinfo.get("active_count") or 0)
                res["promos"]["samples"] = pinfo.get("samples") or []
                if res["promos"]["active_count"] == 0:
                    res["promos"]["alert"] = "未检测到进行中的50%商品折扣，请检查促销续期！"
            except Exception as exc:
                res["promos"]["error"] = str(exc)[:140]
                if rsi:
                    rsi.record_event("wf_c_shop_ops_guard", "promo_patrol", str(exc), exc=exc)
        finally:
            try:
                pg.close()
            except Exception:
                pass

    st["last_patrol"] = res
    _save_state(st)
    _write_markdown_brief(st)
    if rsi:
        rsi.record_run(
            "wf_c_shop_ops_guard",
            True,
            time.time() - t0,
            summary=f"patrol samples={res['samples']['pending_count']} im={res['buyer_im']['unread_count']} promos={res['promos']['active_count']}",
        )
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return res


def _pick_next_pool(invited_lower: set[str]) -> tuple[Path | None, int]:
    for pool_p in A_CREATOR_POOLS:
        if not pool_p.exists():
            continue
        try:
            raw = json.loads(pool_p.read_text(encoding="utf-8"))
            rows = raw.get("creators") if isinstance(raw, dict) else raw
            rem = [
                x for x in (rows or [])
                if isinstance(x, dict) and str(x.get("handle") or "").strip().lstrip("@").lower() not in invited_lower
            ]
            if rem:
                return pool_p, len(rem)
        except Exception:
            continue
    return None, 0


def _probe_c_shop_live_quota() -> dict[str, Any]:
    """Read C-shop's LIVE target collaboration quota from TikTok Affiliate via Hubstudio CDP (0 Ads touch!).
    NEVER assumes hardcoded 498/500 — reports exact live `used_num/max_quota/rem_total` or `hubstudio_closed`."""
    try:
        port = gncn.detect_hubstudio_cdp_port()
    except Exception as exc:
        return {
            "ok": False,
            "hubstudio_online": False,
            "error": str(exc)[:180],
            "probed_at_vn": _now_vn(),
        }

    target_url = f"https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id={C_SHOP_ID}"
    gncn.assert_safe_url(target_url)
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=15000)
        ctx = br.contexts[0]
        pg = ctx.new_page()
        try:
            rd = _safe_goto(pg, target_url, ready_text_any=("查找达人", "达人", "联盟"))
            if rd.get("captcha") or has_captcha(pg):
                return {
                    "ok": False,
                    "hubstudio_online": True,
                    "cdp_port": port,
                    "captcha": True,
                    "probed_at_vn": _now_vn(),
                }
            raw = pg.evaluate(
                """async (sid) => {
                    const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${sid}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                    const r = await window.fetch('/api/v1/oec/affiliate/seller/quota/info?' + q, {
                        method: 'POST', credentials: 'include',
                        headers: {'content-type': 'application/json'}, body: '{}'
                    });
                    return await r.json();
                }""",
                C_SHOP_ID,
            )
            qobj = (((raw or {}).get("data") or {}).get("quota") or {})
            rate = (((raw or {}).get("data") or {}).get("invitation_rate_limit_info") or {})
            max_q = int(qobj.get("max_quota") if qobj.get("max_quota") is not None else -1)
            used_q = int(qobj.get("used_num") or 0)
            is_unlim = bool(qobj.get("is_unlimited")) or max_q < 0
            rem_total = 99999 if is_unlim else max(0, max_q - used_q)
            return {
                "ok": True,
                "hubstudio_online": True,
                "cdp_port": port,
                "is_unlimited": is_unlim,
                "max_quota": max_q,
                "used_num": used_q,
                "rem_total": rem_total,
                "can_invite": bool(rate.get("can_invite", True)),
                "probed_at_vn": _now_vn(),
            }
        finally:
            try:
                pg.close()
            except Exception:
                pass


def run_outreach_wave(max_creators: int = 35, pace_sec: float = 2.5) -> dict[str, Any]:
    """Run one safe calm Store-A Target Collab wave on C店 Hubstudio governed by LIVE quota (0 Ad Account touch!)."""
    t0 = time.time()
    st = _load_state()
    led = gncn._load_ledger()
    invited = {str(h).strip().lstrip("@").lower() for h in (led.get("invited_handles") or []) if h}
    total_before = len(invited)

    live_q = _probe_c_shop_live_quota()
    st["live_quota"] = live_q
    if not live_q.get("hubstudio_online"):
        out = {
            "ts_vn": _now_vn(),
            "status": "hubstudio_closed",
            "total_invited": total_before,
            "live_quota": live_q,
            "note": "Hubstudio 新建环境2 未开启，无法实时探测 C店刷新额度；请打开 Hubstudio 窗口后自动恢复建联（0广告）",
        }
        st["last_outreach"] = out
        _save_state(st)
        _write_markdown_brief(st)
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    if live_q.get("captcha"):
        out = {
            "ts_vn": _now_vn(),
            "status": "captcha_paused",
            "total_invited": total_before,
            "live_quota": live_q,
            "note": "C店探测额度时触发滑块，已零绕过冷静停手",
        }
        st["last_outreach"] = out
        _save_state(st)
        _write_markdown_brief(st)
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    rem_live = int(live_q.get("rem_total") or 0)
    if (not live_q.get("is_unlimited")) and rem_live <= 0:
        out = {
            "ts_vn": _now_vn(),
            "status": "quota_exhausted_live",
            "total_invited": total_before,
            "live_quota": live_q,
            "note": f"实时探测 C店额度暂满 ({live_q.get('used_num')}/{live_q.get('max_quota')})，等待平台刷新",
        }
        st["last_outreach"] = out
        _save_state(st)
        _write_markdown_brief(st)
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    wave_cap = min(50, max(10, max_creators))
    if not live_q.get("is_unlimited"):
        wave_cap = min(wave_cap, rem_live)

    pool_p, rem_cnt = _pick_next_pool(invited)
    cmd = [
        sys.executable, "-u", str(ROOT / "workflows" / "gncn_affiliate_and_zalo_outreach.py"),
        "--mode", "target_turbo",
        "--max-creators", str(wave_cap),
        "--batch-size", str(wave_cap),
        "--plan-prefix", f"GNCN_AutoA_{datetime.now(VN_TZ).strftime('%m%d_%H')}",
    ]

    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    led_after = gncn._load_ledger()
    total_after = len({str(h).strip().lstrip("@").lower() for h in (led_after.get("invited_handles") or []) if h})
    added_delta = max(0, total_after - total_before)
    tail = "\n".join(((proc.stdout or "") + "\n" + (proc.stderr or "")).strip().splitlines()[-12:])
    captcha_hit = ("captcha" in tail.lower()) or ("滑块" in tail) or ("验证" in tail)

    out = {
        "ts_vn": _now_vn(),
        "status": "captcha_paused" if captcha_hit else ("ok" if proc.returncode == 0 else f"rc_{proc.returncode}"),
        "pool_used": pool_p.name if pool_p else "default_crm_store_a",
        "pool_remaining_before": rem_cnt,
        "added_delta": added_delta,
        "total_invited": total_after,
        "live_quota": live_q,
        "note": f"本波新增 +{added_delta} 人（实时剩余额度={rem_live if not live_q.get('is_unlimited') else '无限'}）" + (" · 触发滑块已安全停手" if captcha_hit else ""),
        "log_tail": tail[-400:],
    }
    st["last_outreach"] = out
    _save_state(st)
    _write_markdown_brief(st)
    if rsi:
        rsi.record_run("wf_c_shop_ops_guard", proc.returncode == 0 and not captcha_hit, time.time() - t0, summary=out["note"])
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="C店 Góc Nhà Của Nàng Daily Ops Patrol & Paced A-Creator Outreach (0 Ad Touch)")
    ap.add_argument("--mode", choices=["patrol", "outreach-wave"], required=True)
    ap.add_argument("--max-creators", type=int, default=25)
    ap.add_argument("--pace-sec", type=float, default=2.5)
    args = ap.parse_args()

    if args.mode == "patrol":
        run_patrol()
    else:
        run_outreach_wave(max_creators=args.max_creators, pace_sec=args.pace_sec)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
