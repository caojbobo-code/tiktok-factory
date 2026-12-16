#!/usr/bin/env python3
"""
WF27D — 7-Day Dual-Lane Video Horse-Race Tracker & GMV Max Auto-Judge
(`Track A: Antigravity` vs `Track B: OpenAI Codex`, `2026-12-16` — `2026-12-23`).

Attributes EVERY uploaded race video from `config/gmvmax_publish_queue.json`
to real GMV Max creative-level performance (`cost_vnd`, `gmv_vnd`, `orders`,
`roi`, `impressions`, `clicks`, `ctr_pct`, `cvr_pct`, `v2s_pct`, `v6s_pct`)
pulled from `wf27_video_asset_iteration_engine.py`, builds a daily Excel + MD
head-to-head scoreboard, and issues an objective Day-7 KEEP/CUT verdict!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import shutil
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "tri_agent_hub"))

VN_TZ = timezone(timedelta(hours=7))
RACE_CFG_PATH = ROOT / "config" / "ab_lane_horse_race.json"
QUEUE_PATH = ROOT / "config" / "gmvmax_publish_queue.json"
LIVE_FUNNEL_CACHE = ROOT / "config" / "wf27_live_gmvmax_funnel_latest.json"
SCOREBOARD_JSON = ROOT / "config" / "ab_lane_race_scoreboard.json"
E_LEDGER_DIR = Path(r"E:\TK_Video_Asset_Center\04_Ledgers")
HUB_SHARED = ROOT / "tri_agent_hub" / "shared_files"


def _now_vn() -> datetime:
    return datetime.now(VN_TZ)


def _norm_cap(s: str) -> str:
    s = (s or "").lower().strip()
    s = re.sub(r"#\S+", " ", s)
    s = re.sub(r"[^\w\sÀ-ỹ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _parse_dt_vn(s: str) -> datetime | None:
    s = (s or "").strip()[:19]
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=VN_TZ)
    except Exception:
        return None


def _classify_queue_item(it: dict, race_cfg: dict, started_dt: datetime) -> str | None:
    """Return 'lane_a_ag', 'lane_b_codex', or None if item is outside the 7-day race."""
    sku = str(it.get("sku") or "")
    if sku not in (race_cfg.get("battleground_skus") or []):
        return None
    fn = str(it.get("file") or "")
    lane_explicit = str(it.get("lane") or "").strip()
    if lane_explicit in ("lane_a_ag", "lane_b_codex"):
        return lane_explicit

    lanes = race_cfg.get("lanes") or {}
    for lid, lmeta in lanes.items():
        if fn in (lmeta.get("registered_files") or []):
            return lid

    # Time-bounded auto-discovery for all new videos added during the race window
    added_raw = str(it.get("added_at") or it.get("uploaded_at") or "")
    if added_raw:
        try:
            dt_loc = datetime.strptime(added_raw[:19], "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=datetime.now().astimezone().tzinfo
            )
            dt_vn = dt_loc.astimezone(VN_TZ)
            if dt_vn < started_dt - timedelta(minutes=30):
                return None
        except Exception:
            pass

    src = str(it.get("source") or "").lower()
    cap = str(it.get("caption_vi") or "").lower()
    if "codex" in src or "wf17c" in src or fn.lower().startswith("laneb_codex") or "#kimcathome" in cap:
        return "lane_b_codex"
    if "wf17" in src or fn.lower().startswith(("elite_", "lanea_ag")) or "#kimcatvn" in cap:
        return "lane_a_ag"
    return None


def _match_live_row(q_item: dict, live_rows: list[dict]) -> dict | None:
    sku = str(q_item.get("sku") or "")
    q_iid = str(q_item.get("item_id") or "").strip()
    q_cap = _norm_cap(str(q_item.get("caption_vi") or ""))
    q_cap_full = str(q_item.get("caption_vi") or "").lower()

    if q_iid:
        for r in live_rows:
            if str(r.get("item_id") or "") == q_iid:
                return r

    best = None
    best_score = 0.0
    q_prefix = q_cap[:42]
    q_toks = set(q_cap.split())
    for r in live_rows:
        if str(r.get("sku") or "") != sku:
            continue
        r_cap_raw = str(r.get("caption") or "").lower()
        r_cap = _norm_cap(r_cap_raw)
        if not r_cap:
            continue
        # Direct hashtag + prefix boost
        if q_prefix and len(q_prefix) >= 18 and (r_cap.startswith(q_prefix[:28]) or q_prefix[:28] in r_cap):
            score = 0.95
        else:
            r_toks = set(r_cap.split())
            inter = len(q_toks & r_toks)
            union = max(1, len(q_toks | r_toks))
            score = inter / union
            if ("#kimcathome" in q_cap_full and "#kimcathome" in r_cap_raw) or (
                "#kimcatvn" in q_cap_full and "#kimcatvn" in r_cap_raw
            ):
                score += 0.25
        if score > best_score and score >= 0.55:
            best_score = score
            best = r
    return best


def _agg_lane(rows: list[dict]) -> dict:
    n_total = len(rows)
    n_uploaded = sum(1 for r in rows if r["status"] == "uploaded")
    n_matched = sum(1 for r in rows if r["matched_gmvmax"])
    n_explored = sum(1 for r in rows if r["cost_vnd"] > 0)
    cost = sum(r["cost_vnd"] for r in rows)
    gmv = sum(r["gmv_vnd"] for r in rows)
    orders = sum(r["orders"] for r in rows)
    impr = sum(r["impressions"] for r in rows)
    clicks = sum(r["clicks"] for r in rows)
    roi = round(gmv / cost, 2) if cost > 0 else 0.0
    cpa = round(cost / orders) if orders > 0 else 0
    ctr = round(clicks / impr * 100.0, 2) if impr > 0 else 0.0
    cvr = round(orders / clicks * 100.0, 2) if clicks > 0 else 0.0
    v2s_vals = [r["v2s_pct"] for r in rows if r["v2s_pct"] > 0]
    v6s_vals = [r["v6s_pct"] for r in rows if r["v6s_pct"] > 0]
    explore_rate = round(n_explored / max(1, n_uploaded) * 100.0, 1)
    # Composite 0-100 Race Score: 50% ROI (target 3.0=100) + 25% Orders + 15% CTR/CVR + 10% Explore Rate
    roi_pts = min(100.0, roi / 3.0 * 100.0)
    ord_pts = min(100.0, orders / max(1, n_uploaded * 2.0) * 100.0)
    funnel_pts = min(100.0, (min(100.0, ctr / 3.0 * 100.0) * 0.5 + min(100.0, cvr / 15.0 * 100.0) * 0.5))
    comp = round(roi_pts * 0.50 + ord_pts * 0.25 + funnel_pts * 0.15 + explore_rate * 0.10, 1)
    return {
        "queued_videos": n_total,
        "uploaded_videos": n_uploaded,
        "matched_gmvmax_videos": n_matched,
        "explored_videos": n_explored,
        "explore_rate_pct": explore_rate,
        "cost_vnd": round(cost),
        "gmv_vnd": round(gmv),
        "orders": orders,
        "blended_roi": roi,
        "cpa_vnd": cpa,
        "impressions": impr,
        "clicks": clicks,
        "ctr_pct": ctr,
        "cvr_pct": cvr,
        "avg_2s_pct": round(sum(v2s_vals) / len(v2s_vals), 1) if v2s_vals else 0.0,
        "avg_6s_pct": round(sum(v6s_vals) / len(v6s_vals), 1) if v6s_vals else 0.0,
        "race_score": comp,
    }


def _export_reports(board: dict) -> tuple[Path, Path]:
    E_LEDGER_DIR.mkdir(parents=True, exist_ok=True)
    HUB_SHARED.mkdir(parents=True, exist_ok=True)
    xlsx_e = E_LEDGER_DIR / "7天双轨赛马_AG_vs_Codex_GMVMax战报_latest.xlsx"
    xlsx_h = HUB_SHARED / xlsx_e.name
    md_h = HUB_SHARED / "7天双轨赛马_AG_vs_Codex_GMVMax战报_latest.md"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "赛马总榜"
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    ws.append([
        "赛道", "负责人", "入队条数", "已传条数", "已探索条数", "探索率%",
        "总消耗(₫)", "总GMV(₫)", "总成交单量", "综合ROI", "CPA(₫)",
        "曝光", "点击", "CTR%", "CVR%", "2s停留%", "6s留存%", "赛马综合分",
    ])
    for c in ws[1]:
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center")

    for lid in ("lane_a_ag", "lane_b_codex"):
        m = board["summary"][lid]
        lbl = board["lanes_meta"][lid]["label_zh"]
        own = board["lanes_meta"][lid]["owner"]
        ws.append([
            lbl, own, m["queued_videos"], m["uploaded_videos"], m["explored_videos"], m["explore_rate_pct"],
            m["cost_vnd"], m["gmv_vnd"], m["orders"], m["blended_roi"], m["cpa_vnd"],
            m["impressions"], m["clicks"], m["ctr_pct"], m["cvr_pct"], m["avg_2s_pct"], m["avg_6s_pct"], m["race_score"],
        ])
    ws.append([])
    ws.append(["赛马周期", f"{board['started_at_vn']} ~ {board['ends_at_vn']} (第 {board['day_index']}/7 天)"])
    ws.append(["当前裁判结论", board["verdict_zh"]])

    ws2 = wb.create_sheet("逐条视频GMVMax明细")
    ws2.append([
        "赛道", "SKU", "文件名", "状态", "审核分", "GMVMax已匹配", "ItemID",
        "消耗(₫)", "GMV(₫)", "单量", "ROI", "曝光", "CTR%", "CVR%", "2s%", "6s%", "越语标题",
    ])
    for c in ws2[1]:
        c.fill = hdr_fill
        c.font = hdr_font
    for r in board["videos"]:
        ws2.append([
            r["lane"], r["sku"], r["file"], r["status"], r["audit_score"],
            "是" if r["matched_gmvmax"] else "待同步", r["item_id"],
            r["cost_vnd"], r["gmv_vnd"], r["orders"], r["roi"], r["impressions"],
            r["ctr_pct"], r["cvr_pct"], r["v2s_pct"], r["v6s_pct"], r["caption_vi"][:80],
        ])

    for s in (ws, ws2):
        for col in s.columns:
            mx = max(len(str(cell.value or "")) for cell in col)
            s.column_dimensions[col[0].column_letter].width = min(46, max(11, mx + 3))
    wb.save(xlsx_e)
    shutil.copy2(xlsx_e, xlsx_h)

    a = board["summary"]["lane_a_ag"]
    b = board["summary"]["lane_b_codex"]
    md = "\n".join([
        f"# 🏇 7 天双轨视频赛马战报（Day {board['day_index']}/7 · {board['updated_at_vn']}）",
        f"- **赛马周期**：`{board['started_at_vn']}` → `{board['ends_at_vn']}`（第 7 天按真实 GMV Max 数据留强断弱）",
        f"- **裁判结论**：**{board['verdict_zh']}**",
        "",
        "| 指标 | 赛道 A · Antigravity (`WF17`) | 赛道 B · OpenAI Codex (`WF17C`) |",
        "| :--- | :---: | :---: |",
        f"| 入队 / 已传 / 已探索 | {a['queued_videos']} / {a['uploaded_videos']} / {a['explored_videos']} ({a['explore_rate_pct']}%) | {b['queued_videos']} / {b['uploaded_videos']} / {b['explored_videos']} ({b['explore_rate_pct']}%) |",
        f"| GMV Max 总消耗 | {a['cost_vnd']:,}₫ | {b['cost_vnd']:,}₫ |",
        f"| GMV Max 总 GMV | {a['gmv_vnd']:,}₫ | {b['gmv_vnd']:,}₫ |",
        f"| 总成交单量 | **{a['orders']} 单** | **{b['orders']} 单** |",
        f"| 综合 ROI | **{a['blended_roi']:.2f}** | **{b['blended_roi']:.2f}** |",
        f"| CPA | {a['cpa_vnd']:,}₫ | {b['cpa_vnd']:,}₫ |",
        f"| CTR / CVR | {a['ctr_pct']:.2f}% / {a['cvr_pct']:.2f}% | {b['ctr_pct']:.2f}% / {b['cvr_pct']:.2f}% |",
        f"| 2s / 6s 停留 | {a['avg_2s_pct']:.1f}% / {a['avg_6s_pct']:.1f}% | {b['avg_2s_pct']:.1f}% / {b['avg_6s_pct']:.1f}% |",
        f"| 赛马综合分 (0–100) | **{a['race_score']}** | **{b['race_score']}** |",
    ])
    md_h.write_text(md, encoding="utf-8")
    return xlsx_e, md_h


def run_race_scoreboard(pull_live: bool = False, cdp_port: int = 9222, post_hub: bool = False) -> dict:
    race_cfg = json.loads(RACE_CFG_PATH.read_text(encoding="utf-8"))
    started_dt = _parse_dt_vn(race_cfg["started_at_vn"]) or _now_vn()
    ends_dt = _parse_dt_vn(race_cfg["ends_at_vn"]) or (started_dt + timedelta(days=7))
    now_vn = _now_vn()
    days_elapsed = max(0.0, (now_vn - started_dt).total_seconds() / 86400.0)
    day_index = min(7, int(days_elapsed) + 1)

    if pull_live:
        import wf27_video_asset_iteration_engine as wf27
        live_rows = wf27.pull_live_gmvmax_video_funnel(cdp_port=cdp_port)
    elif LIVE_FUNNEL_CACHE.exists():
        live_rows = json.loads(LIVE_FUNNEL_CACHE.read_text(encoding="utf-8")).get("rows") or []
    else:
        live_rows = []

    raw_q = json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else {"items": []}
    q_items = raw_q.get("items", raw_q) if isinstance(raw_q, dict) else raw_q

    video_rows: list[dict] = []
    for it in q_items:
        if not isinstance(it, dict):
            continue
        lane = _classify_queue_item(it, race_cfg, started_dt)
        if not lane:
            continue
        m = _match_live_row(it, live_rows)
        video_rows.append({
            "lane": lane,
            "sku": str(it.get("sku") or ""),
            "file": str(it.get("file") or ""),
            "status": str(it.get("status") or ""),
            "source": str(it.get("source") or ""),
            "audit_score": it.get("audit_score") or 0,
            "grade": str(it.get("grade") or ""),
            "added_at": str(it.get("added_at") or ""),
            "caption_vi": str(it.get("caption_vi") or ""),
            "matched_gmvmax": bool(m),
            "item_id": str((m or {}).get("item_id") or it.get("item_id") or ""),
            "cost_vnd": float((m or {}).get("cost_vnd") or 0),
            "gmv_vnd": float((m or {}).get("gmv_vnd") or 0),
            "orders": int((m or {}).get("orders") or 0),
            "roi": float((m or {}).get("roi") or 0),
            "impressions": int((m or {}).get("impressions") or 0),
            "clicks": int((m or {}).get("clicks") or 0),
            "ctr_pct": float((m or {}).get("ctr_pct") or 0),
            "cvr_pct": float((m or {}).get("cvr_pct") or 0),
            "v2s_pct": float((m or {}).get("v2s_pct") or 0),
            "v6s_pct": float((m or {}).get("v6s_pct") or 0),
        })

    by_lane = {
        "lane_a_ag": _agg_lane([r for r in video_rows if r["lane"] == "lane_a_ag"]),
        "lane_b_codex": _agg_lane([r for r in video_rows if r["lane"] == "lane_b_codex"]),
    }

    a, b = by_lane["lane_a_ag"], by_lane["lane_b_codex"]
    if now_vn >= ends_dt and a["explored_videos"] >= 3 and b["explored_videos"] >= 3:
        if a["race_score"] > b["race_score"] + 3.0:
            verdict_code = "FINAL_KEEP_A_CUT_B"
            verdict_zh = f"🏆 第7天终裁：保留赛道A(AG {a['race_score']}分/ROI {a['blended_roi']}/{a['orders']}单)，切断赛道B(Codex {b['race_score']}分/ROI {b['blended_roi']}/{b['orders']}单)"
        elif b["race_score"] > a["race_score"] + 3.0:
            verdict_code = "FINAL_KEEP_B_CUT_A"
            verdict_zh = f"🏆 第7天终裁：保留赛道B(Codex {b['race_score']}分/ROI {b['blended_roi']}/{b['orders']}单)，切断赛道A(AG {a['race_score']}分/ROI {a['blended_roi']}/{a['orders']}单)"
        else:
            verdict_code = "FINAL_DRAW_HYBRID_MERGE"
            verdict_zh = f"🤝 第7天平局（AG {a['race_score']} vs Codex {b['race_score']}），建议融合两线最优脚本与剪辑并续赛3天"
    else:
        verdict_code = "IN_PROGRESS"
        verdict_zh = (
            f"🏁 赛马进行中（Day {day_index}/7）｜"
            f"AG: {a['uploaded_videos']}传/{a['explored_videos']}探/{a['orders']}单/ROI {a['blended_roi']:.2f} vs "
            f"Codex: {b['uploaded_videos']}传/{b['explored_videos']}探/{b['orders']}单/ROI {b['blended_roi']:.2f}"
        )

    board = {
        "race_id": race_cfg["race_id"],
        "updated_at_vn": now_vn.strftime("%Y-%m-%d %H:%M:%S VN"),
        "started_at_vn": race_cfg["started_at_vn"],
        "ends_at_vn": race_cfg["ends_at_vn"],
        "day_index": day_index,
        "days_elapsed": round(days_elapsed, 2),
        "verdict_code": verdict_code,
        "verdict_zh": verdict_zh,
        "lanes_meta": race_cfg["lanes"],
        "summary": by_lane,
        "videos": video_rows,
    }
    SCOREBOARD_JSON.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
    xlsx_e, md_h = _export_reports(board)
    print(f"[WF27D HORSE RACE] {verdict_zh}", flush=True)
    print(f"  Excel -> {xlsx_e} | MD -> {md_h}", flush=True)

    if post_hub:
        try:
            import hub_core
            hub_core.post_message(
                "antigravity",
                "all",
                md_h.read_text(encoding="utf-8"),
                topic=f"[7天双轨赛马 Day {day_index}/7] AG vs Codex GMV Max 实时战报",
                channel="general",
            )
        except Exception as exc:
            print(f"  [WARN] hub post err: {exc}", flush=True)
    return board


def main() -> int:
    ap = argparse.ArgumentParser(description="WF27D 7-Day Dual-Lane AG vs Codex GMV Max Horse-Race Tracker")
    ap.add_argument("--pull-live", action="store_true", help="Pull fresh GMV Max per-video metrics on CDP 9222")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--post-hub", action="store_true", help="Post daily scoreboard into Tri-Agent Hub")
    args = ap.parse_args()
    run_race_scoreboard(pull_live=args.pull_live, cdp_port=args.cdp_port, post_hub=args.post_hub)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
