#!/usr/bin/env python3
"""
WF3F: TikTok Affiliate Center (`达人详情`) High-Quality Creator Zalo Contact Harvester.

Boss directive (2026-12-16):
  "我看后台去找达人的时候 都有个zalo的联系方式的 好的达人记得存起来 后期都能加"

How it works (zero weekly invite quota consumed!):
  1. Uses logged-in TikTok Affiliate Center on CDP 9222 (`affiliate.tiktok.com`).
  2. Discovers high-quality creators via two channels:
     - Channel A: `Find Creators` (`marketplace/find`) sorted by GMV / high-converting categories
       (Home Supplies, Beauty & Personal Care, Kitchenware, Home Improvement, Phones & Electronics),
       keeping ONLY quality creators (`creator_level >= 2` OR `is_rising_star` OR `video_gmv >= 5M₫` OR `gmv >= 10M₫`).
     - Channel B: Existing high-GMV S/A creators in `config/koc_zalo_crm.db` missing `zalo_phone`
       (resolving their `creator_oecuid` via `search/suggestions`).
  3. Pre-checks `marketplace/profile (profile_types=[1])` in-page (`contact_info_available == true`)
     so we ONLY open `affiliate/creator/detail?cid=<oecuid>&shop_region=VN&shop_id=7494953502464379278`
     for creators who actually published external contact buttons!
  4. Clicks the blue Zalo button next to the level badge, extracts the verified `0x` Vietnam Zalo phone,
     upserts straight into `config/koc_zalo_crm.db`, and refreshes
     `E:\\TK_Video_Asset_Center\\05_Creator_Assets\\全类目高销达人资产总表_latest.xlsx` (ready for WF31 daily Zalo waves!).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402
from wf30_koc_zalo_crm import DB_PATH, init_db, upsert_creator  # noqa: E402
import wf3d_proven_creator_cross_invite as wf3d  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
PHONE_RE = re.compile(r"(?:\+?84|0)(?:3|5|7|8|9)[\s.\-]?\d{2,3}[\s.\-]?\d{3}[\s.\-]?\d{2,3}")
STATE_PATH = ROOT / "config" / "wf3f_zalo_harvester_state.json"


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _norm_vn_phone(raw: str) -> str:
    d = re.sub(r"\D", "", raw or "")
    if d.startswith("84") and len(d) >= 11:
        d = "0" + d[2:11]
    if len(d) == 10 and d.startswith(("03", "05", "07", "08", "09")):
        # Exclude our own store Zalo phones (legacy 0769.886.823 + live PC 9225 Huy 0789.350.721)
        if d in ("0769886823", "0789350721"):
            return ""
        return d
    return ""


def _load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"checked_oecids": {}, "total_zalo_harvested": 0, "history": []}


def _save_state(st: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    st["updated_at_vn"] = _now_vn()
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def _extract_zalo_from_detail_page(page, cid: str) -> dict:
    """Open affiliate/creator/detail?cid=... and extract Zalo phone (and bio/WhatsApp/email)."""
    url = f"https://affiliate.tiktok.com/affiliate/creator/detail?cid={cid}&shop_region=VN&shop_id={SHOP_ID}"
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
    except Exception:
        pass
    page.wait_for_timeout(3200)

    # First check if bio/header already has a VN phone
    body_txt = page.evaluate("() => document.body.innerText || ''")
    bio_phones = [_norm_vn_phone(m) for m in PHONE_RE.findall(body_txt[:1500])]
    bio_phones = [x for x in bio_phones if x]

    # Locate the blue Zalo icon right next to the "X 级" badge in Creator Detail header
    z_cands = page.evaluate(
        """() => {
            const lv = Array.from(document.querySelectorAll('span, div')).find(e => /^\\d+\\s*级$/.test((e.innerText||'').trim()));
            if (!lv) return [];
            const lr = lv.getBoundingClientRect();
            const seen = new Set();
            const out = [];
            for (const e of document.querySelectorAll('button, a, span, div')) {
                const r = e.getBoundingClientRect();
                if (Math.abs(r.y - lr.y) < 35 && r.x > lr.right && r.x < lr.right + 170 && r.width >= 18 && r.width <= 44 && r.height >= 18 && r.height <= 44) {
                    const cx = Math.round(r.x + r.width / 2);
                    const cy = Math.round(r.y + r.height / 2);
                    const key = `${Math.round(cx/12)}_${Math.round(cy/12)}`;
                    if (!seen.has(key)) {
                        seen.add(key);
                        out.push({x: cx, y: cy});
                    }
                }
            }
            out.sort((a, b) => a.x - b.x);
            return out.slice(0, 3);
        }"""
    )

    zalo_phone = ""
    whatsapp_phone = ""
    email = ""
    for idx, pt in enumerate(z_cands or []):
        try:
            page.mouse.click(pt["x"], pt["y"])
            page.wait_for_timeout(1100)
            after_txt = page.evaluate("() => document.body.innerText || ''")
            # Popover/modal text usually appears at the end of body.innerText or near top
            phones = [_norm_vn_phone(m) for m in PHONE_RE.findall(after_txt)]
            phones = [x for x in phones if x and x not in bio_phones]
            if not phones:
                phones = [_norm_vn_phone(m) for m in PHONE_RE.findall(after_txt)]
                phones = [x for x in phones if x]
            emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", after_txt)
            if idx == 0 and phones and not zalo_phone:
                zalo_phone = phones[-1]
            elif phones and not whatsapp_phone and phones[-1] != zalo_phone:
                whatsapp_phone = phones[-1]
            if emails and not email:
                email = emails[-1]
            # Dismiss popover cleanly
            page.keyboard.press("Escape")
            page.wait_for_timeout(250)
            if zalo_phone:
                break
        except Exception:
            pass

    if not zalo_phone and bio_phones:
        zalo_phone = bio_phones[0]

    return {"zalo_phone": zalo_phone, "whatsapp": whatsapp_phone, "email": email}


def harvest_affiliate_zalo(
    cdp_port: int = 9222,
    max_inspect: int = 30,
    seed_handles: list[str] | None = None,
) -> dict:
    st = _load_state()
    checked = st.setdefault("checked_oecids", {})
    conn = init_db(DB_PATH)

    # Pull top CRM creators missing Zalo phones (prioritizing high GMV S/A)
    crm_missing = conn.execute(
        """SELECT handle, nick, gmv_vnd, followers, source
           FROM creators
           WHERE tier != 'BLACKLIST' AND (zalo_phone IS NULL OR length(trim(zalo_phone)) < 9)
             AND handle != ''
           ORDER BY gmv_vnd DESC, followers DESC
           LIMIT 35"""
    ).fetchall()
    existing_zalo_handles = {
        r[0].lower()
        for r in conn.execute("SELECT handle_lower FROM creators WHERE length(trim(zalo_phone)) >= 9").fetchall()
    }

    candidates: dict[str, dict] = {}
    harvested: list[dict] = []

    with acquire_cdp_lock("WF3F_ZALO_HARVEST", wait_timeout_s=180, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            try:
                page.set_viewport_size({"width": 1440, "height": 900})
                page.goto("https://affiliate.tiktok.com/connection/creator?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4500)

                # 1. Resolve explicit seed handles + top CRM missing-Zalo handles via search/suggestions
                lookup_handles = list(seed_handles or []) + [r[0] for r in crm_missing[:18]]
                resolved = page.evaluate(
                    """async (handles) => {
                        const out = [];
                        const q = '?user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&device_platform=web&shop_region=VN';
                        for (const h of handles) {
                            try {
                                const r = await fetch('/api/v1/insights/affiliate/creator/search/suggestions' + q, {
                                    method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                    body: JSON.stringify({request: {query: h, sug_scene: 1, size: 5}})
                                });
                                const j = await r.json();
                                const sugs = ((j.data||{}).sug_contents)||[];
                                for (const s of sugs) {
                                    const cr = s.creator || {};
                                    const ch = ((cr.handle||{}).value || '').toLowerCase();
                                    const cid = (cr.creator_oecuid||{}).value || '';
                                    if (cid && ch === h.toLowerCase()) {
                                        out.push({cid, handle: (cr.handle||{}).value, nick: (cr.nickname||{}).value || h, src: 'crm_lookup'});
                                        break;
                                    }
                                }
                            } catch (e) {}
                            await new Promise(res => setTimeout(res, 180));
                        }
                        return out;
                    }""",
                    lookup_handles,
                )
                for it in (resolved or []):
                    candidates[it["cid"]] = it

                # 2. Also pull fresh high-GMV quality creators directly from Find Creators (`marketplace/find`)
                #    across Home Supplies / Beauty / Kitchenware / Tech (multiple keyword/sort queries)
                find_queries = ["gia dụng", "nhà cửa", "làm đẹp", "bếp", "review", "decor", "phụ kiện"]
                found_list = page.evaluate(
                    """async (queries) => {
                        const out = [];
                        const q = '?user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&device_platform=web&shop_region=VN';
                        for (const kw of queries) {
                            try {
                                const r = await fetch('/api/v1/oec/affiliate/creator/marketplace/find' + q, {
                                    method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                    body: JSON.stringify({query: kw, query_type: 1, pagination: {size: 20, page: 0}})
                                });
                                const j = await r.json();
                                for (const c of (j.creator_profile_list || [])) {
                                    const cid = (c.creator_oecuid||{}).value || '';
                                    const handle = (c.handle||{}).value || '';
                                    const nick = (c.nickname||{}).value || handle;
                                    const lvl = Number((c.creator_level||{}).value || 0);
                                    const star = Boolean((c.is_rising_star||{}).value);
                                    const gmv = Number((((c.med_gmv_revenue||{}).value)||{}).value || 0);
                                    const vgmv = Number((((c.video_gmv||{}).value)||{}).value || 0);
                                    const fol = Number((c.follower_cnt||{}).value || 0);
                                    const cats = ((c.category||{}).value || []).map(x => x.name).filter(Boolean).join('/');
                                    if (cid && handle && (lvl >= 2 || star || gmv >= 10000000 || vgmv >= 5000000)) {
                                        out.push({cid, handle, nick, lvl, star, gmv, vgmv, fol, cats, src: 'find_creators_' + kw});
                                    }
                                }
                            } catch (e) {}
                            await new Promise(res => setTimeout(res, 220));
                        }
                        return out;
                    }""",
                    find_queries,
                )
                for it in (found_list or []):
                    hl = it["handle"].lower()
                    if hl in existing_zalo_handles and it["handle"] not in (seed_handles or []):
                        continue
                    if it["cid"] not in candidates or float(it.get("gmv") or 0) > float(candidates[it["cid"]].get("gmv") or 0):
                        candidates[it["cid"]] = it

                # 3. Pre-filter via fast in-page `marketplace/profile (type 1)` to keep ONLY `contact_info_available == true`!
                unchecked_cids = [cid for cid in candidates.keys() if cid not in checked or candidates[cid]["handle"] in (seed_handles or [])]
                unchecked_cids.sort(key=lambda c: (1 if candidates[c]["handle"] in (seed_handles or []) else 0, float(candidates[c].get("gmv") or 0), int(candidates[c].get("lvl") or 0)), reverse=True)
                precheck_cids = unchecked_cids[: max_inspect * 3]

                profile_info = page.evaluate(
                    """async (cids) => {
                        const out = {};
                        const q = '?user_language=zh-CN&aid=4331&app_name=i18n_ecom_alliance&device_platform=web&shop_region=VN';
                        for (const cid of cids) {
                            try {
                                const r = await fetch('/api/v1/oec/affiliate/creator/marketplace/profile' + q, {
                                    method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                    body: JSON.stringify({creator_oec_id: cid, profile_types: [1, 2]})
                                });
                                const j = await r.json();
                                const cp = j.creator_profile || {};
                                out[cid] = {
                                    has_contact: Boolean((cp.contact_info_available||{}).value),
                                    lvl: Number((cp.creator_level||{}).value || 0),
                                    star: Boolean((cp.is_rising_star||{}).value),
                                    fol: Number((cp.follower_cnt||{}).value || 0),
                                    gmv: Number((((cp.med_gmv_revenue||{}).value)||{}).value || 0),
                                    vgmv: Number((((cp.video_gmv||{}).value)||{}).value || 0),
                                    units: Number((cp.units_sold||{}).value || 0),
                                    cats: ((cp.category||{}).value || []).map(x => x.name).filter(Boolean).join('/'),
                                    bio: String((cp.bio||{}).value || '').slice(0, 120),
                                };
                            } catch (e) {}
                            await new Promise(res => setTimeout(res, 150));
                        }
                        return out;
                    }""",
                    precheck_cids,
                )

                with_contact = []
                for cid in precheck_cids:
                    pi = (profile_info or {}).get(cid) or {}
                    cand = candidates[cid]
                    cand["lvl"] = pi.get("lvl") or cand.get("lvl") or 0
                    cand["star"] = pi.get("star") or cand.get("star") or False
                    cand["fol"] = int(pi.get("fol") or cand.get("fol") or 0)
                    cand["gmv"] = int(float(pi.get("gmv") or cand.get("gmv") or 0))
                    cand["vgmv"] = int(float(pi.get("vgmv") or cand.get("vgmv") or 0))
                    cand["units"] = int(pi.get("units") or 0)
                    cand["cats"] = pi.get("cats") or cand.get("cats") or ""
                    cand["bio"] = pi.get("bio") or ""
                    if pi.get("has_contact"):
                        with_contact.append(cand)
                    else:
                        checked[cid] = {"at": _now_vn(), "handle": cand["handle"], "zalo": ""}

                print(
                    f"[WF3F ZALO] Candidates={len(candidates)} | prechecked={len(precheck_cids)} | contact_available={len(with_contact)} -> inspecting top {min(max_inspect, len(with_contact))}",
                    flush=True,
                )

                # 4. Open Creator Detail for each contact-available quality creator and extract verified Zalo phone!
                for cand in with_contact[:max_inspect]:
                    cid = cand["cid"]
                    cinfo = _extract_zalo_from_detail_page(page, cid)
                    zphone = cinfo.get("zalo_phone") or ""
                    checked[cid] = {"at": _now_vn(), "handle": cand["handle"], "zalo": zphone}
                    if zphone:
                        gmv = int(cand.get("gmv") or 0)
                        fol = int(cand.get("fol") or 0)
                        lvl = int(cand.get("lvl") or 0)
                        tier = "S" if (gmv >= 30_000_000 or lvl >= 4 or cand.get("star") or fol >= 50_000) else "A"
                        notes_bits = [f"Lv{lvl}"]
                        if cand.get("star"):
                            notes_bits.append("明星达人")
                        if cand.get("vgmv"):
                            notes_bits.append(f"视频GMV {cand['vgmv']:,}₫")
                        if cand.get("units"):
                            notes_bits.append(f"销量{cand['units']}")
                        if cinfo.get("email"):
                            notes_bits.append(f"Email:{cinfo['email']}")
                        upsert_creator(
                            conn,
                            {
                                "handle": cand["handle"],
                                "nick": cand["nick"],
                                "tier": tier,
                                "gmv_vnd": gmv,
                                "followers": fol,
                                "zalo_phone": zphone,
                                "products_cooperated": cand.get("cats") or "TikTok后台精选",
                                "source": "tiktok_detail_zalo",
                                "notes": " | ".join(notes_bits)[:140],
                            },
                        )
                        conn.commit()
                        rec_ok = {
                            "handle": cand["handle"],
                            "nick": cand["nick"],
                            "lvl": lvl,
                            "star": cand.get("star"),
                            "gmv_vnd": gmv,
                            "cats": cand.get("cats"),
                            "zalo_phone": zphone,
                        }
                        harvested.append(rec_ok)
                        st["total_zalo_harvested"] = int(st.get("total_zalo_harvested") or 0) + 1
                        print(f"  [ZALO SAVED] @{cand['handle']} (Lv{lvl}{' 明星' if cand.get('star') else ''}, GMV {gmv:,}₫) -> Zalo {zphone}", flush=True)
            finally:
                page.close()

    conn.commit()
    conn.close()
    st["history"] = (st.get("history") or [])[-30:] + [{"at_vn": _now_vn(), "harvested": len(harvested)}]
    _save_state(st)

    excel_res = wf3d.build_creator_asset_workbook()
    out = {
        "ok": True,
        "updated_at_vn": _now_vn(),
        "new_zalo_saved": len(harvested),
        "harvested": harvested,
        "zalo_phone_ready_total": excel_res.get("zalo_phone_ready_total"),
        "excel_paths": excel_res.get("excel_paths"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3F: TikTok Affiliate Creator Detail Zalo Harvester")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--max-inspect", type=int, default=25)
    ap.add_argument("--seed-handles", default="builuuanhtu.vn", help="Comma-separated priority handles")
    args = ap.parse_args()
    seeds = [x.strip().lstrip("@") for x in args.seed_handles.split(",") if x.strip()]
    harvest_affiliate_zalo(cdp_port=args.cdp_port, max_inspect=args.max_inspect, seed_handles=seeds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
