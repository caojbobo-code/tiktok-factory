#!/usr/bin/env python3
"""
WF30: Kim Cát Vietnam KOC & Zalo Digital Asset CRM (`config/koc_zalo_crm.db`)

Capabilities:
  1. SQLite WAL multi-process-safe KOC Digital Asset Database (`creators` + `zalo_interactions`).
  2. `--sync-kimcat`: Harvests ALL real cooperated creators from Kim Cát Tâm Điện Seller Center
     Affiliate Sample tabs (`待发货`, `已发货`, `处理中`, `已完成`, `待审核`) via CDP 9222 (read-only).
  3. `--import-excel <path>`: Imports ANY external Excel/CSV creator list (e.g., local-shop top-selling
     affiliates Excel) with auto-column detection (`handle`/`username`/`tiktok`, `gmv`, `orders`, `zalo`).
  4. `--scan-bios`: Politely fetches public TikTok profile JSON (`__UNIVERSAL_DATA_FOR_REHYDRATION__`)
     to extract publicly listed business Zalo phone numbers, `zalo.me` links, emails, Instagram/FB/Linktree.
     (Strictly public profile metadata only; never bypasses CAPTCHAs or private access controls.)
  5. `--export-excel`: Generates formatted 3-sheet Excel asset workbook in
     `tri_agent_hub/shared_files/KimCat_越南达人Zalo数字资产库_KOC_CRM_latest.xlsx`.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))

DB_PATH = ROOT / "config" / "koc_zalo_crm.db"
EXPORT_XLSX = ROOT / "tri_agent_hub" / "shared_files" / "KimCat_越南达人Zalo数字资产库_KOC_CRM_latest.xlsx"
SUMMARY_JSON = ROOT / "config" / "koc_zalo_crm_summary.json"
VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
SAMPLE_URL = f"https://affiliate.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={SHOP_ID}"


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def init_db(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS creators (
            handle_lower TEXT PRIMARY KEY,
            handle TEXT NOT NULL,
            nick TEXT DEFAULT '',
            source TEXT DEFAULT 'kimcat_sample',
            sample_stage TEXT DEFAULT '',
            tier TEXT DEFAULT 'B',
            gmv_vnd INTEGER DEFAULT 0,
            units_sold INTEGER DEFAULT 0,
            followers INTEGER DEFAULT 0,
            credit_score INTEGER DEFAULT 0,
            fulfillment_rate REAL,
            ecom_level INTEGER DEFAULT 0,
            is_star INTEGER DEFAULT 0,
            avg_views INTEGER DEFAULT 0,
            zalo_phone TEXT DEFAULT '',
            zalo_link TEXT DEFAULT '',
            zalo_status TEXT DEFAULT '未建联',
            email TEXT DEFAULT '',
            bio_link TEXT DEFAULT '',
            bio_text TEXT DEFAULT '',
            products_cooperated TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            bio_scanned_at TEXT DEFAULT '',
            created_at TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS zalo_interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            handle_lower TEXT DEFAULT '',
            zalo_name TEXT DEFAULT '',
            direction TEXT NOT NULL,
            intent TEXT DEFAULT '',
            message_text TEXT DEFAULT '',
            reply_text TEXT DEFAULT '',
            needs_boss INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_creators_zalo ON creators(zalo_phone);
        CREATE INDEX IF NOT EXISTS idx_creators_tier ON creators(tier, gmv_vnd DESC);
        """
    )
    # Safe additive column migrations for existing DBs
    existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(creators)").fetchall()}
    for col_name, col_def in [
        ("creator_oec_id", "TEXT DEFAULT ''"),
        ("whatsapp", "TEXT DEFAULT ''"),
        ("contact_source", "TEXT DEFAULT ''"),
        ("backend_checked_at", "TEXT DEFAULT ''"),
    ]:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE creators ADD COLUMN {col_name} {col_def};")
    # Tag previously bio-extracted Zalo rows with source if blank
    conn.execute(
        "UPDATE creators SET contact_source='公开主页Bio' WHERE (contact_source='' OR contact_source IS NULL) AND (zalo_phone!='' OR zalo_link!='')"
    )
    conn.commit()
    return conn


def _parse_int(val) -> int:
    if val is None:
        return 0
    s = str(val).strip()
    if not s or s in ("-", "None", "未授权"):
        return 0
    m = re.search(r"([\d.,]+)\s*([KkMm万])", s)
    if m:
        num = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u in ("K", "k"):
            return int(round(num * 1000))
        if u in ("M", "m"):
            return int(round(num * 1_000_000))
        if u == "万":
            return int(round(num * 10_000))
    d = re.sub(r"[^\d]", "", s)
    return int(d) if d else 0


def _parse_vnd(val) -> int:
    if val is None:
        return 0
    s = str(val).strip()
    if not s or "未" in s or s == "-":
        return 0
    m = re.search(r"([\d.,]+)\s*(Tr|tr|M|m|K|k|万)", s)
    if m:
        num = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u in ("Tr", "tr", "M", "m"):
            return int(round(num * 1_000_000))
        if u in ("K", "k"):
            return int(round(num * 1_000))
        if u == "万":
            return int(round(num * 10_000))
    d = re.sub(r"[^\d]", "", s)
    return int(d) if d else 0


def _parse_pct(val) -> float | None:
    if val is None:
        return None
    s = str(val).strip().replace("%", "")
    if not s or "未" in s or s in ("-", "None"):
        return None
    try:
        v = float(s)
        return round(v * 100, 2) if 0 < v <= 1.0 else round(v, 2)
    except Exception:
        return None


def _compute_tier(gmv: int, units: int, score: int, fulfill: float | None, is_star: int) -> str:
    if fulfill is not None and fulfill < 40.0 and gmv < 2_000_000:
        return "BLACKLIST"
    if gmv >= 20_000_000 or units >= 200 or (is_star == 1 and gmv >= 5_000_000):
        return "S"
    if gmv >= 5_000_000 or units >= 50 or score >= 78:
        return "A"
    if score >= 68 or units >= 15 or gmv >= 1_000_000:
        return "B"
    return "C"


def _clean_handle(raw: str) -> str:
    s = str(raw or "").strip()
    m = re.search(r"tiktok\.com/@([A-Za-z0-9._]+)", s, re.I)
    if m:
        s = m.group(1)
    s = s.lstrip("@").strip()
    s = re.split(r"[\s/?#]", s)[0]
    return s


def upsert_creator(conn: sqlite3.Connection, rec: dict) -> bool:
    handle = _clean_handle(rec.get("handle") or "")
    if not handle or len(handle) < 2:
        return False
    hl = handle.lower()
    now = _now_vn()
    cur = conn.execute(
        "SELECT handle, nick, source, sample_stage, gmv_vnd, units_sold, followers, credit_score, "
        "fulfillment_rate, ecom_level, is_star, avg_views, zalo_phone, zalo_link, zalo_status, "
        "email, bio_link, bio_text, products_cooperated, notes FROM creators WHERE handle_lower=?",
        (hl,),
    ).fetchone()

    gmv = max(_parse_vnd(rec.get("gmv_vnd")), cur[4] if cur else 0)
    units = max(_parse_int(rec.get("units_sold")), cur[5] if cur else 0)
    followers = max(_parse_int(rec.get("followers")), cur[6] if cur else 0)
    score = max(_parse_int(rec.get("credit_score")), cur[7] if cur else 0)
    ful = rec.get("fulfillment_rate")
    if ful is None and cur:
        ful = cur[8]
    level = max(_parse_int(rec.get("ecom_level")), cur[9] if cur else 0)
    star = max(_parse_int(rec.get("is_star")), cur[10] if cur else 0)
    views = max(_parse_int(rec.get("avg_views")), cur[11] if cur else 0)
    tier = _compute_tier(gmv, units, score, ful, star)

    # Merge sources & stages without losing priority stage
    stage_rank = {"": 0, "外部出单表": 1, "待审核": 2, "待发货": 3, "已发货": 4, "处理中": 5, "已完成": 6}
    old_stage = cur[3] if cur else ""
    new_stage = str(rec.get("sample_stage") or "")
    stage = new_stage if stage_rank.get(new_stage, 0) >= stage_rank.get(old_stage, 0) else old_stage

    old_src = cur[2] if cur else ""
    new_src = str(rec.get("source") or "kimcat_sample")
    srcs = [x for x in dict.fromkeys([s.strip() for s in (old_src + "," + new_src).split(",") if s.strip()])]
    source = ",".join(srcs)

    nick = str(rec.get("nick") or "").strip() or (cur[1] if cur else "")
    zalo_phone = str(rec.get("zalo_phone") or "").strip() or (cur[12] if cur else "")
    zalo_link = str(rec.get("zalo_link") or "").strip() or (cur[13] if cur else "")
    if zalo_phone and not zalo_link:
        zalo_link = f"https://zalo.me/{zalo_phone}"
    zalo_status = (cur[14] if cur and cur[14] else str(rec.get("zalo_status") or "未建联"))
    email = str(rec.get("email") or "").strip() or (cur[15] if cur else "")
    bio_link = str(rec.get("bio_link") or "").strip() or (cur[16] if cur else "")
    bio_text = str(rec.get("bio_text") or "").strip() or (cur[17] if cur else "")
    prods = str(rec.get("products_cooperated") or "").strip() or (cur[18] if cur else "")
    notes = str(rec.get("notes") or "").strip() or (cur[19] if cur else "")
    cid = str(rec.get("creator_oec_id") or "").strip()

    if cur:
        conn.execute(
            """UPDATE creators SET handle=?, nick=?, source=?, sample_stage=?, tier=?, gmv_vnd=?, units_sold=?,
               followers=?, credit_score=?, fulfillment_rate=?, ecom_level=?, is_star=?, avg_views=?,
               zalo_phone=?, zalo_link=?, zalo_status=?, email=?, bio_link=?, bio_text=?,
               products_cooperated=?, notes=?,
               creator_oec_id = CASE WHEN ?!='' THEN ? ELSE creator_oec_id END,
               updated_at=? WHERE handle_lower=?""",
            (
                handle, nick, source, stage, tier, gmv, units, followers, score, ful, level, star, views,
                zalo_phone, zalo_link, zalo_status, email, bio_link, bio_text, prods, notes,
                cid, cid, now, hl,
            ),
        )
    else:
        conn.execute(
            """INSERT INTO creators (
                handle_lower, handle, nick, source, sample_stage, tier, gmv_vnd, units_sold,
                followers, credit_score, fulfillment_rate, ecom_level, is_star, avg_views,
                zalo_phone, zalo_link, zalo_status, email, bio_link, bio_text,
                products_cooperated, notes, creator_oec_id, bio_scanned_at, created_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                hl, handle, nick, source, stage, tier, gmv, units, followers, score, ful, level, star, views,
                zalo_phone, zalo_link, zalo_status, email, bio_link, bio_text, prods, notes, cid, "", now, now,
            ),
        )
    return True


def _extract_group_creator(g: dict, stage_label: str) -> dict | None:
    """Extract creator metrics from TikTok Shop sample group item (supports `apply_deatil` typo & `apply_group`)."""
    ad = g.get("apply_deatil") or g.get("apply_detail") or {}
    ag = g.get("apply_group") or ad.get("apply_info") or g.get("apply_info") or g
    ci = (
        ad.get("creator_info")
        or ag.get("creator_info")
        or g.get("creator_info")
        or (g.get("apply_info") or {}).get("creator_info")
        or {}
    )
    h = str(
        ci.get("name")
        or ci.get("handle")
        or ci.get("unique_id")
        or ci.get("creator_name")
        or ag.get("creator_name")
        or ag.get("creator_handle")
        or ag.get("handle")
        or ""
    ).strip()
    if not h:
        return None
    reqs = g.get("apply_infos") or ad.get("apply_infos") or ag.get("apply_infos") or g.get("samples") or []
    pids: list[str] = []
    if ag.get("product_id"):
        pids.append(str(ag.get("product_id")))
    for r in (reqs if isinstance(reqs, list) else []):
        pid = str(r.get("product_id") or (r.get("product_info") or {}).get("product_id") or "").strip()
        if pid and pid not in pids:
            pids.append(pid)
    cid = str(
        ci.get("creator_oec_id")
        or ci.get("creator_id")
        or ag.get("creator_oec_id")
        or ag.get("creator_id")
        or ag.get("group_id")
        or ""
    ).strip()
    return {
        "handle": h,
        "nick": str(ci.get("nick_name") or ci.get("nickname") or ag.get("creator_nick_name") or "").strip(),
        "source": "kimcat_sample",
        "sample_stage": stage_label,
        "creator_oec_id": cid,
        "gmv_vnd": ci.get("gmv") or ag.get("gmv"),
        "units_sold": ci.get("units_sold") or ci.get("item_sold") or ag.get("units_sold") or ag.get("item_sold"),
        "followers": ci.get("follower_cnt") or ci.get("followers") or ag.get("follower_cnt"),
        "credit_score": ci.get("credit_score_overall") or ag.get("credit_score_overall"),
        "fulfillment_rate": _parse_pct(ci.get("fulfillment_rate") or ag.get("fulfillment_rate")),
        "ecom_level": ci.get("ecom_level") or ag.get("ecom_level"),
        "is_star": int(ci.get("is_star_creator") or 0),
        "avg_views": ci.get("content_video_views") or ag.get("content_video_views"),
        "products_cooperated": ",".join(pids),
    }


def _click_sample_tab_safe(page, tab_label: str) -> bool:
    """Click a TikTok Shop Affiliate Sample top tab (`已完成`/`处理中`/`已发货`/`待发货`/`待审核`)."""
    clicked = page.evaluate(
        """(lbl) => {
            const cands = [];
            for (const el of document.querySelectorAll('div, span, button, a')) {
                const t = (el.innerText || '').trim();
                if (!t || t.length > 26) continue;
                if (t === lbl || t.startsWith(lbl + ' ') || t.startsWith(lbl + '(') || t.startsWith(lbl + '\\n')) {
                    const r = el.getBoundingClientRect();
                    if (r.y > 160 && r.y < 420 && r.width > 24 && r.width < 220 && r.height > 14 && r.height < 64) {
                        cands.push({el, area: r.width * r.height});
                    }
                }
            }
            cands.sort((a, b) => a.area - b.area);
            if (cands.length) {
                cands[0].el.click();
                return true;
            }
            return false;
        }""",
        tab_label,
    )
    if clicked:
        return True
    try:
        loc = page.get_by_text(tab_label, exact=False)
        if loc.count() > 0:
            loc.first.click(force=True, timeout=3000)
            return True
    except Exception:
        pass
    return False


def sync_kimcat_cooperated_creators(conn: sqlite3.Connection, cdp_port: int = 9222) -> dict:
    """Harvest ALL cooperated creators across Kim Cát Seller Center sample tabs (`待发货/已发货/处理中/已完成/待审核`)."""
    from cdp_lock import acquire_cdp_lock, ensure_cdp_browser
    from playwright.sync_api import sync_playwright

    tabs_spec = [
        ("已完成", 100),
        ("处理中", 40),
        ("已发货", 30),
        ("待发货", 20),
        ("待审核", 10),
    ]
    counts_by_tab: dict[str, int] = {}
    total_upserted = 0

    with acquire_cdp_lock("WF30_SYNC_KIMCAT", wait_timeout_s=180, port=cdp_port):
        if int(cdp_port) == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 1000})
            captured: list[tuple[str, dict, dict]] = []

            def on_resp(resp):
                if resp.status == 200 and "affiliate/sample/group/list" in resp.url and resp.request.method == "POST":
                    try:
                        req_body = json.loads(resp.request.post_data or "{}")
                        resp_json = resp.json()
                        captured.append((resp.url, req_body, resp_json))
                    except Exception:
                        pass

            page.on("response", on_resp)
            try:
                page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=45000)
                t0 = time.time()
                while time.time() - t0 < 16.0:
                    page.wait_for_timeout(400)
                    if captured:
                        page.wait_for_timeout(1200)
                        break

                # Dismiss onboarding popup if present
                try:
                    sb = page.get_by_text("开始", exact=True)
                    if sb.count() > 0 and sb.first.is_visible():
                        sb.first.click(force=True)
                        page.wait_for_timeout(800)
                except Exception:
                    pass

                def _ingest_list(lst, stage_label: str) -> int:
                    n = 0
                    for g in (lst or []):
                        rec = _extract_group_creator(g, stage_label)
                        if rec and upsert_creator(conn, rec):
                            n += 1
                    return n

                base_template: tuple[str, dict] | None = (captured[-1][0], captured[-1][1]) if captured else None

                for tname, tab_code in tabs_spec:
                    before_len = len(captured)
                    _click_sample_tab_safe(page, tname)
                    matched = None
                    tw = time.time()
                    while time.time() - tw < 10.0:
                        page.wait_for_timeout(350)
                        if len(captured) > before_len:
                            for item in reversed(captured[before_len:]):
                                if item[1].get("tab") == tab_code:
                                    matched = item
                                    break
                            if matched:
                                page.wait_for_timeout(400)
                                break
                    # If UI click didn't match tab_code (e.g. already on 待审核), check existing captured or direct fetch!
                    if not matched:
                        for item in reversed(captured):
                            if item[1].get("tab") == tab_code:
                                matched = item
                                break
                    if not matched and base_template:
                        u0, b0 = base_template
                        q0 = json.loads(json.dumps(b0))
                        q0["tab"] = tab_code
                        q0["cur_page"] = 1
                        try:
                            j0 = page.evaluate(
                                """async ([u, body]) => {
                                    const r = await fetch(u, {
                                        method: 'POST', credentials: 'include',
                                        headers: {'content-type': 'application/json'},
                                        body: JSON.stringify(body),
                                    });
                                    return await r.json();
                                }""",
                                [u0, q0],
                            )
                            if isinstance(j0, dict):
                                matched = (u0, q0, j0)
                        except Exception:
                            pass

                    if not matched:
                        counts_by_tab[tname] = 0
                        print(f"  [WARN] Tab '{tname}' (code={tab_code}) no API response", flush=True)
                        continue

                    g_url, g_base, first_j = matched
                    base_template = base_template or (g_url, g_base)
                    first_lst = first_j.get("agg_info") or first_j.get("apply_list") or first_j.get("list") or first_j.get("data") or []
                    tab_cnt = _ingest_list(first_lst, tname)
                    has_more = bool(first_j.get("has_more"))
                    pg = 2
                    while has_more and pg <= 30:
                        q = json.loads(json.dumps(g_base))
                        q["cur_page"] = pg
                        try:
                            rj = page.evaluate(
                                """async ([u, body]) => {
                                    const r = await fetch(u, {
                                        method: 'POST', credentials: 'include',
                                        headers: {'content-type': 'application/json'},
                                        body: JSON.stringify(body),
                                    });
                                    return await r.json();
                                }""",
                                [g_url, q],
                            )
                            lst = (rj or {}).get("agg_info") or (rj or {}).get("apply_list") or (rj or {}).get("list") or (rj or {}).get("data") or []
                            if not lst:
                                break
                            tab_cnt += _ingest_list(lst, tname)
                            has_more = bool((rj or {}).get("has_more"))
                            pg += 1
                        except Exception:
                            break
                    conn.commit()
                    counts_by_tab[tname] = tab_cnt
                    total_upserted += tab_cnt
                    print(f"  [SYNC TAB ✅] {tname}: {tab_cnt} rows synced (pages={pg - 1})", flush=True)
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    # Also ingest any local JSON backup handles (`wf6c_sample_approval_latest.json`)
    wf6c_p = ROOT / "config" / "wf6c_sample_approval_latest.json"
    if wf6c_p.exists():
        try:
            d6 = json.loads(wf6c_p.read_text(encoding="utf-8"))
            for x in (d6.get("plan_details") or []):
                if x.get("decision") == "approve":
                    upsert_creator(
                        conn,
                        {
                            "handle": x.get("handle"),
                            "nick": x.get("nick"),
                            "source": "kimcat_wf6c",
                            "sample_stage": "待发货",
                            "gmv_vnd": x.get("gmv"),
                            "units_sold": x.get("units"),
                            "credit_score": x.get("score"),
                            "fulfillment_rate": x.get("fulfill"),
                            "ecom_level": x.get("level"),
                            "is_star": x.get("star"),
                            "avg_views": x.get("views"),
                        },
                    )
            conn.commit()
        except Exception:
            pass

    return {"tabs": counts_by_tab, "total_rows_processed": total_upserted}


def import_external_excel(conn: sqlite3.Connection, file_path: Path, source_tag: str = "local_shop_top_excel") -> int:
    """Import any Excel/CSV list of top-selling affiliates into the CRM with auto-column detection."""
    import openpyxl

    rows: list[list] = []
    if file_path.suffix.lower() == ".csv":
        import csv
        with file_path.open("r", encoding="utf-8-sig", errors="replace") as f:
            rows = list(csv.reader(f))
    else:
        wb = openpyxl.load_workbook(str(file_path), read_only=True, data_only=True)
        for ws in wb.worksheets:
            wrows = list(ws.iter_rows(values_only=True))
            if len(wrows) >= 2:
                rows = [list(r) for r in wrows]
                break

    if len(rows) < 2:
        return 0

    # Find header row within first 5 rows
    hdr_idx = 0
    col_map: dict[str, int] = {}
    for ri in range(min(5, len(rows))):
        r_low = [str(c or "").strip().lower() for c in rows[ri]]
        found = {}
        for ci, cell in enumerate(r_low):
            if any(k in cell for k in ("handle", "username", "creator id", "达人id", "达人账号", "达人名", "tiktok", "account", "账号", "id达人", "creator")):
                found.setdefault("handle", ci)
            elif any(k in cell for k in ("nick", "昵称", "name", "名称")):
                found.setdefault("nick", ci)
            elif any(k in cell for k in ("gmv", "销售额", "成交额", "revenue")):
                found.setdefault("gmv", ci)
            elif any(k in cell for k in ("order", "单量", "订单", "销量", "sold", "件数", "units")):
                found.setdefault("units", ci)
            elif any(k in cell for k in ("follower", "粉丝")):
                found.setdefault("followers", ci)
            elif any(k in cell for k in ("zalo", "phone", "电话", "手机", "联系")):
                found.setdefault("zalo", ci)
            elif any(k in cell for k in ("email", "邮箱")):
                found.setdefault("email", ci)
        if "handle" in found:
            hdr_idx = ri
            col_map = found
            break

    if "handle" not in col_map:
        # Fallback: first column containing @handle or alphanumeric handles
        col_map["handle"] = 0

    imported = 0
    for r in rows[hdr_idx + 1:]:
        if not r or col_map["handle"] >= len(r):
            continue
        raw_h = r[col_map["handle"]]
        h = _clean_handle(raw_h)
        if not h or h.lower() in ("handle", "username", "creator", "达人", "账号", "none"):
            continue
        rec = {
            "handle": h,
            "nick": r[col_map["nick"]] if "nick" in col_map and col_map["nick"] < len(r) else "",
            "source": source_tag,
            "sample_stage": "外部出单表",
            "gmv_vnd": r[col_map["gmv"]] if "gmv" in col_map and col_map["gmv"] < len(r) else 0,
            "units_sold": r[col_map["units"]] if "units" in col_map and col_map["units"] < len(r) else 0,
            "followers": r[col_map["followers"]] if "followers" in col_map and col_map["followers"] < len(r) else 0,
            "zalo_phone": _normalize_vn_phone(str(r[col_map["zalo"]] or "")) if "zalo" in col_map and col_map["zalo"] < len(r) else "",
            "email": str(r[col_map["email"]] or "").strip() if "email" in col_map and col_map["email"] < len(r) else "",
        }
        if upsert_creator(conn, rec):
            imported += 1
    conn.commit()
    print(f"[IMPORT EXCEL ✅] {file_path.name} -> {imported} creators imported (source={source_tag})", flush=True)
    return imported


def _normalize_vn_phone(raw: str) -> str:
    """Normalize Vietnam mobile phone numbers (03x/05x/07x/08x/09x, 9-digit missing leading 0, or +84...) to canonical 10-digit `0xxxxxxxxx`."""
    digits = re.sub(r"[^\d]", "", raw or "")
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    elif len(digits) == 9 and digits[0] in ("3", "5", "7", "8", "9"):
        digits = "0" + digits
    if re.fullmatch(r"0(?:3|5|7|8|9)\d{8}", digits):
        return digits
    return ""


_VN_DIGIT_WORD_RULES = [
    (r"(?<![A-Za-zÀ-ỹ])kh[oô]ng(?![A-Za-zÀ-ỹ])", "0"),
    (r"(?<![A-Za-zÀ-ỹ])m[oộ]t(?![A-Za-zÀ-ỹ])", "1"),
    (r"(?<![A-Za-zÀ-ỹ])hai(?![A-Za-zÀ-ỹ])", "2"),
    (r"(?<![A-Za-zÀ-ỹ])ba(?![A-Za-zÀ-ỹ])", "3"),
    (r"(?<![A-Za-zÀ-ỹ])b[oố]n(?![A-Za-zÀ-ỹ])", "4"),
    (r"(?<![A-Za-zÀ-ỹ])n[aă]m(?![A-Za-zÀ-ỹ])", "5"),
    (r"(?<![A-Za-zÀ-ỹ])s[aá]u(?![A-Za-zÀ-ỹ])", "6"),
    (r"(?<![A-Za-zÀ-ỹ])b[aảẩ]y(?![A-Za-zÀ-ỹ])", "7"),
    (r"(?<![A-Za-zÀ-ỹ])t[aá]m(?![A-Za-zÀ-ỹ])", "8"),
    (r"(?<![A-Za-zÀ-ỹ])ch[ií]n(?![A-Za-zÀ-ỹ])", "9"),
]
# Compact inline word replacements when jammed directly against digits (e.g. `o3hai7hai88o74`, `081năm.283năm.81`, `3bốn8`)
_VN_JAMMED_DIGIT_WORDS = [
    ("không", "0"), ("khong", "0"), ("một", "1"), ("mot", "1"),
    ("hai", "2"), ("bốn", "4"), ("bon", "4"), ("năm", "5"), ("nam", "5"),
    ("sáu", "6"), ("sau", "6"), ("bảy", "7"), ("bẩy", "7"), ("bay", "7"),
    ("tám", "8"), ("tam", "8"), ("chín", "9"), ("chin", "9"), ("ba", "3"),
]


def _deobfuscate_vn_bio_digits(text: str) -> str:
    """Decode Vietnamese TikTok bio phone obfuscations (keycap emojis 3️⃣, circled/math digits, spoken VN words, 🥈/🎱/✌️, @/*/O for 0)."""
    import unicodedata

    if not text:
        return ""
    # Strip combining keycap (\u20e3), variation selectors (\ufe0e/\ufe0f), zero-width chars
    s = re.sub(r"[\u20e3\ufe0e\ufe0f\u200b-\u200f\ufeff]", "", text)
    out_chars: list[str] = []
    symbol_map = {
        "⓪": "0", "①": "1", "②": "2", "③": "3", "④": "4",
        "⑤": "5", "⑥": "6", "⑦": "7", "⑧": "8", "⑨": "9",
        "⓿": "0", "❶": "1", "❷": "2", "❸": "3", "❹": "4",
        "❺": "5", "❻": "6", "❼": "7", "❽": "8", "❾": "9",
        "➀": "1", "➁": "2", "➂": "3", "➃": "4", "➄": "5",
        "➅": "6", "➆": "7", "➇": "8", "➈": "9",
        "➊": "1", "➋": "2", "➌": "3", "➍": "4", "➎": "5",
        "➏": "6", "➐": "7", "➑": "8", "➒": "9",
        "⭕": "0", "🅾": "0", "🔴": "0", "🔵": "0", "⚪": "0", "⚫": "0",
        "🥇": "1", "🥈": "2", "🥉": "3", "✌": "2", "🎱": "8", "🕗": "8",
    }
    for ch in s:
        if ch in symbol_map:
            out_chars.append(symbol_map[ch])
        else:
            d = unicodedata.digit(ch, -1)
            if 0 <= d <= 9:
                out_chars.append(str(d))
            else:
                out_chars.append(ch)
    s = "".join(out_chars)

    # Line-by-line spoken Vietnamese digit decoding (keeps normal prose clean while unlocking `Không7chín 3bốn8 Hai9ba4`)
    decoded_lines: list[str] = []
    for line in s.splitlines():
        ln = line
        # 1) Standalone Vietnamese digit words
        for pat, rep in _VN_DIGIT_WORD_RULES:
            ln = re.sub(pat, rep, ln, flags=re.I)
        # 2) Jammed digit-adjacent Vietnamese words (e.g. `o3hai7hai88o74`, `081năm.283năm.81`, `6 bảy2`, `Không7chín`, `Ochín8/9O6/211O`)
        ln_low = ln.lower()
        if any(k in ln_low for k in ("zl", "zalo", "zép", "zep", "dép", "dep", "job", "work", "lh", "liên", "lien", "cv", "book", "☎️", "📞", "📲")) or re.search(r"\d", ln):
            for _ in range(2):
                for w, d in _VN_JAMMED_DIGIT_WORDS:
                    # Only replace when immediately adjacent to a digit OR after leading O/o/@ (e.g. `Ochín8`)
                    ln = re.sub(rf"(?<=[\dOo@]){w}", d, ln, flags=re.I)
                    ln = re.sub(rf"{w}(?=\d)", d, ln, flags=re.I)
            # Replace O/o adjacent to digits or right before VN mobile prefix (handles `o 817.5o7.278`, `9O6/211O`, `O98`)
            ln = re.sub(r"(?<=[\s:.,\-/])[Oo](?=[\s.\-_]*[35789])", "0", ln)
            ln = re.sub(r"(?<=\d)[Oo](?=\d)", "0", ln)
            ln = re.sub(r"(?<=\d)[Oo](?![A-Za-zÀ-ỹ])", "0", ln)
            ln = re.sub(r"(?<![A-Za-zÀ-ỹ])[Oo](?=\d)", "0", ln)
        # 3) Leading symbol disguises (`@326-581-572`, `*398603842`, `.916865579`, `O987.654.321`)
        ln = re.sub(
            r"[@*Oo][\s.\-_/,❤️✨🌟⭐💕💗💓💖🔥🌸💫]*(?=[35789])",
            "0",
            ln,
        )
        decoded_lines.append(ln)
    return "\n".join(decoded_lines)


def _extract_contacts_from_bio(bio: str, bio_link: str = "") -> dict:
    """Extract publicly listed Vietnam Zalo phone, zalo.me link, and business email from bio text & link."""
    combined_raw = f"{bio or ''}\n{bio_link or ''}"
    combined = _deobfuscate_vn_bio_digits(combined_raw)
    zalo_link = ""
    zalo_phone = ""

    # 1. Explicit zalo.me/ URL
    mz = re.search(r"(https?://)?(zalo\.me/[A-Za-z0-9._-]+)", combined_raw, re.I)
    if mz:
        zalo_link = "https://" + mz.group(2)
        p_from_link = _normalize_vn_phone(mz.group(2).split("/")[-1])
        if p_from_link:
            zalo_phone = p_from_link

    # 2. Vietnam mobile phone patterns (allows arbitrary non-alphanumeric separators like dots, spaces, dashes, ❤️, ✨ between digits)
    # Match strictly on each line so unrelated numbers on different lines never merge!
    sep = r"[^A-Za-zÀ-ỹ0-9\n]{0,5}"
    if not zalo_phone:
        for line in combined.splitlines():
            for m in re.finditer(rf"(?<!\d)(?:\+?84|0){sep}(?:3|5|7|8|9){sep}\d(?:{sep}\d){{7}}(?!\d)", line):
                cand = _normalize_vn_phone(m.group(0))
                if cand:
                    zalo_phone = cand
                    break
            if zalo_phone:
                break

    # 2b. Fallback: 9-digit VN mobile suffix missing leading `0` when bio has explicit contact cue (`liên hệ`, `lh`, `job`, `cv`, `zl`, `zalo`, `work`, `dép`)
    if not zalo_phone and re.search(r"(liên hệ|lien he|for\s*work|job|zalo|\bzl\b|zép lào|zep lao|dép|\blh\b|\bcv\b|☎️|📞|📲|📩)", combined_raw, re.I):
        for line in combined.splitlines():
            for m in re.finditer(rf"(?<!\d)(?:3|5|7|8|9){sep}\d(?:{sep}\d){{7}}(?!\d)", line):
                cand = _normalize_vn_phone("0" + m.group(0))
                if cand:
                    zalo_phone = cand
                    break
            if zalo_phone:
                break

    if zalo_phone and not zalo_link:
        zalo_link = f"https://zalo.me/{zalo_phone}"

    # 3. Business email
    email = ""
    me = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", combined_raw)
    if me:
        email = me.group(0).lower()

    return {"zalo_phone": zalo_phone, "zalo_link": zalo_link, "email": email}


def _fetch_public_tiktok_bio(handle: str) -> dict:
    """Politely fetch public TikTok profile page JSON (`__UNIVERSAL_DATA_FOR_REHYDRATION__`) for bio & link."""
    url = f"https://www.tiktok.com/@{handle}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return {"ok": False, "handle": handle, "error": str(exc)[:80]}

    m = re.search(
        r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
        html,
        re.S,
    )
    if not m:
        return {"ok": False, "handle": handle, "error": "no_rehydration_json"}

    try:
        j = json.loads(m.group(1))
        scope = j.get("__DEFAULT_SCOPE__") or {}
        ud = (scope.get("webapp.user-detail") or {}).get("userInfo") or {}
        user = ud.get("user") or {}
        stats = ud.get("stats") or {}
        bio = str(user.get("signature") or "").strip()
        nick = str(user.get("nickname") or "").strip()
        bio_link = str((user.get("bioLink") or {}).get("link") or "").strip()
        followers = int(stats.get("followerCount") or 0)
        contacts = _extract_contacts_from_bio(bio, bio_link)
        return {
            "ok": True,
            "handle": handle,
            "nick": nick,
            "followers": followers,
            "bio_text": bio,
            "bio_link": bio_link,
            **contacts,
        }
    except Exception as exc:
        return {"ok": False, "handle": handle, "error": str(exc)[:80]}


def scan_public_bios(conn: sqlite3.Connection, limit: int = 500, workers: int = 8, force: bool = False) -> dict:
    """Scan public TikTok profile bios for creators without `bio_scanned_at` (prioritizing S -> A -> B & high GMV)."""
    where = "" if force else "WHERE (bio_scanned_at = '' OR bio_scanned_at IS NULL)"
    rows = conn.execute(
        f"""SELECT handle_lower, handle FROM creators {where}
            ORDER BY CASE WHEN source LIKE '%fm_orig_%' THEN 0 ELSE 1 END,
                     CASE tier WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 WHEN 'C' THEN 4 ELSE 5 END,
                     units_sold DESC, gmv_vnd DESC
            LIMIT ?""",
        (limit,),
    ).fetchall()

    if not rows:
        print("[BIO SCAN] All creators already scanned!", flush=True)
        return {"scanned": 0, "zalo_found": 0, "email_found": 0}

    print(f"[BIO SCAN] Scanning {len(rows)} public TikTok creator bios ({workers} threads)...", flush=True)
    scanned = 0
    zalo_found = 0
    email_found = 0
    link_found = 0
    now = _now_vn()

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_fetch_public_tiktok_bio, h): (hl, h) for hl, h in rows}
        for idx, fut in enumerate(as_completed(futs), 1):
            hl, h = futs[fut]
            res = fut.result()
            if res.get("ok"):
                scanned += 1
                zp = res.get("zalo_phone") or ""
                zl = res.get("zalo_link") or ""
                em = res.get("email") or ""
                bl = res.get("bio_link") or ""
                if zp or zl:
                    zalo_found += 1
                    print(f"  [🎯 ZALO HIT #{zalo_found}] @{h:24s} | Zalo={zp or zl} | Email={em}", flush=True)
                if em:
                    email_found += 1
                if bl:
                    link_found += 1
                conn.execute(
                    """UPDATE creators SET
                         nick = CASE WHEN ?!='' THEN ? ELSE nick END,
                         followers = MAX(followers, ?),
                         zalo_phone = CASE WHEN ?!='' THEN ? ELSE zalo_phone END,
                         zalo_link = CASE WHEN ?!='' THEN ? ELSE zalo_link END,
                         email = CASE WHEN ?!='' THEN ? ELSE email END,
                         bio_link = CASE WHEN ?!='' THEN ? ELSE bio_link END,
                         bio_text = ?,
                         bio_scanned_at = ?,
                         updated_at = ?
                       WHERE handle_lower = ?""",
                    (
                        res.get("nick") or "", res.get("nick") or "",
                        int(res.get("followers") or 0),
                        zp, zp, zl, zl, em, em, bl, bl,
                        res.get("bio_text") or "", now, now, hl,
                    ),
                )
                if idx % 25 == 0:
                    conn.commit()
                    print(f"  [PROGRESS] {idx}/{len(rows)} scanned | Zalo hits={zalo_found} | Emails={email_found} | BioLinks={link_found}", flush=True)
    conn.commit()
    print(f"[BIO SCAN DONE ✅] scanned={scanned}/{len(rows)} | Zalo={zalo_found} | Email={email_found} | BioLinks={link_found}", flush=True)
    return {"scanned": scanned, "attempted": len(rows), "zalo_found": zalo_found, "email_found": email_found, "link_found": link_found}


def fetch_backend_contacts(
    conn: sqlite3.Connection,
    cdp_port: int = 9222,
    limit: int = 600,
    delay_ms: int = 350,
    force: bool = False,
) -> dict:
    """
    Fetch official TikTok Shop Affiliate Seller-authorized creator contact info
    (`GET /api_sens/v1/affiliate/cmp/contact`: field 32=Zalo, field 1=WhatsApp/Phone, field 2=Email)
    politely with rate-limit/quota protection for cooperated creators with `creator_oec_id`.
    """
    from cdp_lock import acquire_cdp_lock, ensure_cdp_browser
    from playwright.sync_api import sync_playwright

    where = "WHERE length(creator_oec_id) > 0" if force else "WHERE length(creator_oec_id) > 0 AND (backend_checked_at = '' OR backend_checked_at IS NULL)"
    rows = conn.execute(
        f"""SELECT handle_lower, handle, creator_oec_id, zalo_phone, zalo_link, email, whatsapp, contact_source
            FROM creators {where}
            ORDER BY CASE tier WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 WHEN 'C' THEN 4 ELSE 5 END,
                     gmv_vnd DESC, units_sold DESC
            LIMIT ?""",
        (limit,),
    ).fetchall()

    if not rows:
        print("[BACKEND CONTACTS] No unchecked creators with creator_oec_id!", flush=True)
        return {"checked": 0, "zalo_hits": 0, "wa_hits": 0, "email_hits": 0}

    print(f"[BACKEND CONTACTS] Querying official TikTok Affiliate contact API for {len(rows)} cooperated creators...", flush=True)
    checked = 0
    zalo_hits = 0
    wa_hits = 0
    email_hits = 0
    err_streak = 0
    now = _now_vn()

    with acquire_cdp_lock("WF30_BACKEND_CONTACTS", wait_timeout_s=240, port=cdp_port):
        if int(cdp_port) == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            page = br.contexts[0].new_page()
            try:
                page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(4000)

                for idx, (hl, h, cid, old_zp, old_zl, old_em, old_wa, old_cs) in enumerate(rows, 1):
                    try:
                        res = page.evaluate(
                            """async ([cid, shopId]) => {
                                const u = `https://affiliate.tiktok.com/api_sens/v1/affiliate/cmp/contact?creator_oecuid=${encodeURIComponent(cid)}&shop_id=${shopId}&shop_region=VN&scene=10&user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&oec_seller_id=${shopId}`;
                                const ctrl = new AbortController();
                                const tid = setTimeout(() => ctrl.abort(), 10000);
                                try {
                                    const r = await fetch(u, {method: 'GET', credentials: 'include', signal: ctrl.signal});
                                    const txt = await r.text();
                                    return {status: r.status, json: JSON.parse(txt)};
                                } catch (e) {
                                    return {status: 0, error: String(e)};
                                } finally {
                                    clearTimeout(tid);
                                }
                            }""",
                            [cid, SHOP_ID],
                        )
                    except Exception as exc:
                        res = {"status": 0, "error": str(exc)[:100]}
                    j = (res or {}).get("json") or {}
                    code = j.get("code", -1)
                    if res.get("status") != 200 or code != 0:
                        err_streak += 1
                        print(f"  [WARN] @{h} cid={cid} status={res.get('status')} code={code} err={res.get('error', j.get('message'))}", flush=True)
                        if err_streak >= 2 or "Unexpected end of JSON" in str(res.get("error") or ""):
                            print("  [STOP] TikTok official contact view quota/rate window reached; stopping politely and saving progress.", flush=True)
                            break
                        page.wait_for_timeout(1500)
                        continue

                    err_streak = 0
                    checked += 1
                    c_list = j.get("contact_info") or []
                    bk_zalo = ""
                    bk_wa = ""
                    bk_email = ""
                    for item in c_list:
                        fld = int(item.get("field") or 0)
                        val = str(item.get("value") or "").strip()
                        if not val:
                            continue
                        if fld in (32, 22):  # Official Zalo field
                            norm = _normalize_vn_phone(val)
                            bk_zalo = norm or val
                        elif fld in (1, 3):  # Official WhatsApp / Phone field
                            norm = _normalize_vn_phone(val)
                            bk_wa = norm or val
                        elif fld in (2, 4):  # Official Email field
                            bk_email = val.lower()

                    if bk_zalo:
                        zalo_hits += 1
                    if bk_wa:
                        wa_hits += 1
                    if bk_email:
                        email_hits += 1

                    # Merge cleanly with existing public bio contacts and label source transparently
                    had_bio_zalo = bool(old_zp) and ("公开主页" in (old_cs or "") or not old_cs)
                    final_zp = old_zp or ""
                    final_zl = old_zl or ""
                    final_cs = old_cs or ""

                    if bk_zalo:
                        # Prefer official backend Zalo (or mark dual-verified if bio also had it)
                        final_zp = bk_zalo
                        norm_bk = _normalize_vn_phone(bk_zalo)
                        final_zl = f"https://zalo.me/{norm_bk}" if norm_bk else (bk_zalo if bk_zalo.startswith("http") else f"https://zalo.me/{bk_zalo}")
                        final_cs = "后台+主页双核验" if had_bio_zalo else "官方后台Zalo"
                    elif not final_zp and bk_wa and _normalize_vn_phone(bk_wa):
                        # Vietnam WhatsApp/Phone 0[35789]xxxxxxxx is usable on Zalo lookup too; tag clearly
                        norm_wa = _normalize_vn_phone(bk_wa)
                        final_zp = norm_wa
                        final_zl = f"https://zalo.me/{norm_wa}"
                        final_cs = "官方后台手机号(可搜Zalo)"

                    final_wa = bk_wa or old_wa or ""
                    final_em = bk_email or old_em or ""

                    conn.execute(
                        """UPDATE creators SET
                             zalo_phone = ?,
                             zalo_link = ?,
                             whatsapp = ?,
                             email = ?,
                             contact_source = ?,
                             backend_checked_at = ?,
                             updated_at = ?
                           WHERE handle_lower = ?""",
                        (final_zp, final_zl, final_wa, final_em, final_cs, now, now, hl),
                    )
                    if bk_zalo or bk_wa:
                        print(f"  [🏦 BACKEND HIT #{idx}] @{h:<24s} | Zalo={bk_zalo or '-'} | WA/Tel={bk_wa or '-'} | Email={bk_email or '-'} | Src={final_cs}", flush=True)
                    if idx % 10 == 0:
                        conn.commit()
                    if idx % 25 == 0:
                        print(f"  [PROGRESS] {idx}/{len(rows)} checked | bk_Zalo={zalo_hits} | bk_WA={wa_hits} | bk_Email={email_hits}", flush=True)
                    page.wait_for_timeout(max(180, int(delay_ms)))
                conn.commit()
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    print(f"[BACKEND CONTACTS DONE ✅] checked={checked}/{len(rows)} | bk_Zalo={zalo_hits} | bk_WA={wa_hits} | bk_Email={email_hits}", flush=True)
    return {"checked": checked, "zalo_hits": zalo_hits, "wa_hits": wa_hits, "email_hits": email_hits}


def export_crm_excel(conn: sqlite3.Connection, out_path: Path = EXPORT_XLSX) -> dict:
    """Export formatted 3-sheet Excel Digital Asset Workbook."""
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    hdr_fill = PatternFill("solid", fgColor="1A365D")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    cell_font = Font(name="Microsoft YaHei", size=10)
    link_font = Font(name="Microsoft YaHei", size=10, color="0B57D0", underline="single")
    thin = Side(style="thin", color="D9E2EC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    tier_fills = {
        "S": PatternFill("solid", fgColor="DCFCE7"),
        "A": PatternFill("solid", fgColor="DBEAFE"),
        "B": PatternFill("solid", fgColor="FEF9C3"),
        "C": PatternFill("solid", fgColor="F3F4F6"),
        "BLACKLIST": PatternFill("solid", fgColor="FEE2E2"),
    }

    # Sheet 1: Ready-to-Add Zalo KOCs
    ws1 = wb.active
    ws1.title = "已落地Zalo可建联"
    cols1 = [
        ("分级", 8), ("TikTok账号", 22), ("昵称", 20), ("Zalo手机号", 16), ("一键加Zalo链接", 28),
        ("联系方式来源", 22), ("WhatsApp/后台电话", 18), ("邮箱", 26),
        ("历史GMV(₫)", 16), ("成交件数", 10), ("粉丝数", 12), ("评分", 8), ("履约率%", 10),
        ("本店阶段", 12), ("来源库", 16), ("Bio外链", 26), ("建联状态", 12), ("主页签名原文", 40),
    ]
    for ci, (cname, w) in enumerate(cols1, 1):
        c = ws1.cell(1, ci, cname)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
        ws1.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws1.freeze_panes = "A2"

    zalo_rows = conn.execute(
        """SELECT tier, handle, nick, zalo_phone, zalo_link, contact_source, whatsapp, email,
                  gmv_vnd, units_sold, followers, credit_score, fulfillment_rate, sample_stage,
                  source, bio_link, zalo_status, bio_text
           FROM creators
           WHERE (zalo_phone != '' OR zalo_link != '')
           ORDER BY CASE tier WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 WHEN 'C' THEN 4 ELSE 5 END,
                    gmv_vnd DESC, units_sold DESC, followers DESC"""
    ).fetchall()

    for ri, row in enumerate(zalo_rows, 2):
        for ci, val in enumerate(row, 1):
            c = ws1.cell(ri, ci, val)
            c.font = cell_font
            c.border = border
            if ci == 1 and val in tier_fills:
                c.fill = tier_fills[val]
                c.alignment = Alignment(horizontal="center")
            elif ci == 2 and val:
                c.hyperlink = f"https://www.tiktok.com/@{val}"
                c.font = link_font
            elif ci == 5 and val:
                c.hyperlink = str(val)
                c.font = link_font
            elif ci in (9, 10, 11):
                c.number_format = "#,##0"

    # Sheet 2: Dedicated VIP Sheet for Old-Store (Gió Mát) Proven Top-Selling Creators
    giomat_rows = conn.execute(
        """SELECT tier, handle, nick, zalo_phone, zalo_link, contact_source, whatsapp, email,
                  gmv_vnd, units_sold, followers, products_cooperated, sample_stage,
                  bio_link, zalo_status, bio_text
           FROM creators
           WHERE source LIKE '%giomat%'
           ORDER BY CASE WHEN zalo_phone != '' OR zalo_link != '' THEN 0 ELSE 1 END,
                    gmv_vnd DESC, units_sold DESC"""
    ).fetchall()
    if giomat_rows:
        ws_gm = wb.create_sheet("老店GióMát爆单大达人")
        cols_gm = [
            ("分级", 8), ("TikTok账号", 22), ("昵称", 20), ("Zalo手机号", 16), ("一键加Zalo链接", 28),
            ("联系方式来源", 24), ("WhatsApp/后台电话", 18), ("邮箱", 26),
            ("老店归因GMV(₫)", 16), ("老店成交件数", 12), ("粉丝数", 12), ("曾爆单商品", 28), ("合作状态", 16),
            ("Bio外链", 26), ("建联状态", 12), ("主页签名/线索原文", 44),
        ]
        for ci, (cname, w) in enumerate(cols_gm, 1):
            c = ws_gm.cell(1, ci, cname)
            c.fill = hdr_fill
            c.font = hdr_font
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = border
            ws_gm.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
        ws_gm.freeze_panes = "A2"
        for ri, row in enumerate(giomat_rows, 2):
            for ci, val in enumerate(row, 1):
                c = ws_gm.cell(ri, ci, val)
                c.font = cell_font
                c.border = border
                if ci == 1 and val in tier_fills:
                    c.fill = tier_fills[val]
                    c.alignment = Alignment(horizontal="center")
                elif ci == 2 and val:
                    c.hyperlink = f"https://www.tiktok.com/@{val}"
                    c.font = link_font
                elif ci == 5 and val:
                    c.hyperlink = str(val)
                    c.font = link_font
                elif ci in (9, 10, 11):
                    c.number_format = "#,##0"

    # Sheet 3: Full KOC CRM Asset Database
    ws2 = wb.create_sheet("全量合作达人总库")
    for ci, (cname, w) in enumerate(cols1, 1):
        c = ws2.cell(1, ci, cname)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
        ws2.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws2.freeze_panes = "A2"

    all_rows = conn.execute(
        """SELECT tier, handle, nick, zalo_phone, zalo_link, contact_source, whatsapp, email,
                  gmv_vnd, units_sold, followers, credit_score, fulfillment_rate, sample_stage,
                  source, bio_link, zalo_status, bio_text
           FROM creators
           ORDER BY CASE WHEN zalo_phone != '' OR zalo_link != '' THEN 0 ELSE 1 END,
                    CASE tier WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 WHEN 'C' THEN 4 ELSE 5 END,
                    gmv_vnd DESC, units_sold DESC"""
    ).fetchall()

    for ri, row in enumerate(all_rows, 2):
        for ci, val in enumerate(row, 1):
            c = ws2.cell(ri, ci, val)
            c.font = cell_font
            c.border = border
            if ci == 1 and val in tier_fills:
                c.fill = tier_fills[val]
                c.alignment = Alignment(horizontal="center")
            elif ci == 2 and val:
                c.hyperlink = f"https://www.tiktok.com/@{val}"
                c.font = link_font
            elif ci == 5 and val:
                c.hyperlink = str(val)
                c.font = link_font
            elif ci in (9, 10, 11):
                c.number_format = "#,##0"

    # Sheet 3: Executive KPI Summary & Safe Zalo Playbook
    ws3 = wb.create_sheet("资产统计与安全建联SOP")
    total_cnt = len(all_rows)
    zalo_cnt = len(zalo_rows)
    email_cnt = sum(1 for r in all_rows if r[7])
    wa_cnt = sum(1 for r in all_rows if r[6])
    biolink_cnt = sum(1 for r in all_rows if r[15])
    s_cnt = sum(1 for r in all_rows if r[0] == "S")
    a_cnt = sum(1 for r in all_rows if r[0] == "A")
    s_zalo = sum(1 for r in zalo_rows if r[0] == "S")
    a_zalo = sum(1 for r in zalo_rows if r[0] == "A")
    src_bk_zalo = sum(1 for r in zalo_rows if "官方后台Zalo" in (r[5] or ""))
    src_both = sum(1 for r in zalo_rows if "双核验" in (r[5] or ""))
    src_bio = sum(1 for r in zalo_rows if "公开主页" in (r[5] or ""))
    src_bk_tel = sum(1 for r in zalo_rows if "后台手机号" in (r[5] or ""))

    stats_rows = [
        ("Kim Cát 越南达人 Zalo 数字资产库（KOC CRM · 公开主页+官方后台双源合并）", _now_vn()),
        ("总沉淀合作达人数", total_cnt),
        ("合并去重已落地 Zalo / 可直连手机号总数", zalo_cnt),
        ("  ├─ 官方后台授权 Zalo（含与公开主页双核验）", f"{src_bk_zalo + src_both}（其中双核验 {src_both}）"),
        ("  ├─ 公开主页 Bio 反混淆提取 Zalo", src_bio),
        ("  └─ 官方后台手机号/WhatsApp（越南号可直接搜 Zalo）", src_bk_tel),
        ("其中 S 级大达人（已落地 Zalo / 总计）", f"{s_zalo} / {s_cnt}"),
        ("其中 A 级高产达人（已落地 Zalo / 总计）", f"{a_zalo} / {a_cnt}"),
        ("已提取商务邮箱总数（后台+公开）", email_cnt),
        ("已提取 WhatsApp/后台电话总数", wa_cnt),
        ("已提取 Linktree/Bio 外链数", biolink_cnt),
        ("", ""),
        ("【安全建联防封号铁律】", "1) 单个 Zalo 号每日主动加好友上限 <= 12-15 人，且优先从 S/A 级高 GMV 达人开始；"),
        ("【推荐首条越语开场白】", "Chào bạn! Mình là bên kho tổng Kim Cát Tâm Điện (Bình Dương) - đối tác gửi mẫu TikTok Shop. Shop đang có mã mới hoa hồng 15% + bơm Ads GMV Max hỗ trợ view + thưởng nóng khi ra đơn. Gửi bạn kịch bản mẫu quay 20s dễ chốt đơn nhé!"),
        ("【零风控规模化秘诀】", "强烈建议配合平阳仓「随样包裹 VIP KOC 卡片」让达人扫码主动加你的 Zalo，每日可承接 50-100+ 达人零封号！"),
    ]
    ws3.column_dimensions["A"].width = 44
    ws3.column_dimensions["B"].width = 88
    for ri, (k, v) in enumerate(stats_rows, 1):
        c1 = ws3.cell(ri, 1, k)
        c2 = ws3.cell(ri, 2, v)
        c1.font = hdr_font if ri == 1 else Font(name="Microsoft YaHei", size=10, bold=True)
        c2.font = hdr_font if ri == 1 else cell_font
        if ri == 1:
            c1.fill = hdr_fill
            c2.fill = hdr_fill

    wb.save(str(out_path))
    summary = {
        "updated_at_vn": _now_vn(),
        "total_creators": total_cnt,
        "zalo_extracted": zalo_cnt,
        "zalo_backend_official": src_bk_zalo + src_both,
        "zalo_dual_verified": src_both,
        "zalo_public_bio_only": src_bio,
        "zalo_backend_phone_fallback": src_bk_tel,
        "s_tier_total": s_cnt,
        "s_tier_with_zalo": s_zalo,
        "a_tier_total": a_cnt,
        "a_tier_with_zalo": a_zalo,
        "email_extracted": email_cnt,
        "whatsapp_extracted": wa_cnt,
        "biolink_extracted": biolink_cnt,
        "excel_path": str(out_path),
        "db_path": str(DB_PATH),
    }
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[EXPORT EXCEL ✅] {out_path} | total={total_cnt} | zalo={zalo_cnt} (bk={src_bk_zalo+src_both}, bio={src_bio}, tel={src_bk_tel} | S={s_zalo}/{s_cnt}, A={a_zalo}/{a_cnt})", flush=True)
    return summary


def reparse_stored_bios(conn: sqlite3.Connection) -> int:
    """Re-run upgraded Vietnamese bio Zalo/email extractor on all stored bio_text rows (instant, offline)."""
    rows = conn.execute(
        "SELECT handle_lower, handle, bio_text, bio_link, zalo_phone, zalo_link, email FROM creators WHERE length(bio_text) > 0 OR length(bio_link) > 0"
    ).fetchall()
    updated = 0
    now = _now_vn()
    for hl, h, bio, blink, old_zp, old_zl, old_em in rows:
        c = _extract_contacts_from_bio(bio or "", blink or "")
        nzp = old_zp or c["zalo_phone"]
        nzl = old_zl or c["zalo_link"]
        nem = old_em or c["email"]
        if (nzp != (old_zp or "")) or (nzl != (old_zl or "")) or (nem != (old_em or "")):
            st = "extracted_pending_add" if (nzp or nzl) else "uncollected"
            conn.execute(
                """UPDATE creators SET zalo_phone=?, zalo_link=?, email=?,
                   zalo_status = CASE WHEN zalo_status='uncollected' AND (? != '' OR ? != '') THEN ? ELSE zalo_status END,
                   updated_at=? WHERE handle_lower=?""",
                (nzp, nzl, nem, nzp, nzl, st, now, hl),
            )
            updated += 1
            print(f"  [🎯 REPARSE HIT #{updated}] @{h:<24s} | Zalo={nzp} | Bio={repr((bio or '')[:70])}", flush=True)
    conn.commit()
    print(f"[REPARSE LOCAL ✅] newly_unlocked={updated}", flush=True)
    return updated


def main():
    ap = argparse.ArgumentParser(description="WF30: Kim Cát Vietnam KOC & Zalo Digital Asset CRM")
    ap.add_argument("--sync-kimcat", action="store_true", help="Pull all cooperated creators from Kim Cát Seller Center tabs")
    ap.add_argument("--import-excel", default="", help="Import an external Excel/CSV creator list")
    ap.add_argument("--source-tag", default="local_shop_top_excel")
    ap.add_argument("--scan-bios", action="store_true", help="Scan public TikTok bios for business Zalo/email/links")
    ap.add_argument("--fetch-backend-contacts", action="store_true", help="Fetch seller-authorized backend Zalo/WhatsApp/Email via TikTok Affiliate API")
    ap.add_argument("--delay-ms", type=int, default=350, help="Polite delay between backend contact API calls (ms)")
    ap.add_argument("--reparse-local", action="store_true", help="Re-decode stored bios offline with latest VN obfuscation rules")
    ap.add_argument("--force-rescan", action="store_true")
    ap.add_argument("--limit", type=int, default=600)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--export-excel", action="store_true")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    conn = init_db()
    try:
        if args.sync_kimcat:
            sync_kimcat_cooperated_creators(conn, cdp_port=args.cdp_port)
        if args.import_excel:
            import_external_excel(conn, Path(args.import_excel), source_tag=args.source_tag)
        if args.scan_bios:
            scan_public_bios(conn, limit=args.limit, workers=args.workers, force=args.force_rescan)
        if args.fetch_backend_contacts:
            fetch_backend_contacts(conn, cdp_port=args.cdp_port, limit=args.limit, delay_ms=args.delay_ms, force=args.force_rescan)
        if args.reparse_local:
            reparse_stored_bios(conn)
        if args.export_excel or not (args.sync_kimcat or args.import_excel or args.scan_bios or args.fetch_backend_contacts or args.reparse_local):
            summary = export_crm_excel(conn)
            print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
