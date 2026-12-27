#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF3E-6SKU — FastMoss Original-Shop Creator & Live Commission Harvester for Batch-1 6 Inbound SKUs.

Boss Directive (2026-12-27):
  "我觉得B和c店 都优先去撬 我现在发过来的6个品的原先的达人 原先店铺给他开几个点的 我们多2-5个点
   不发样品，就叫他们重新拍个视频挂我们的链接 我们也说是大团队那套话术，全部撬完以后，
   再去找别的相关类的达人 高销量的去免费寄样 15+5%邀约 今天目标2000个人"

What this script does:
  1. Uses logged-in FastMoss Standard on Chrome 9222 (no CAPTCHA bypass).
  2. Visits each of the 6 inbound SKUs' original benchmark listings (plus top similar listings if available):
       - #N8  纳米玻璃脱毛器      (1737477312996214557 · KUYOCO)
       - #06  透灰双层高颅顶魔力梳  (1737690952415020106 · CCCDRLEE BEAUTY)
       - #04  超大号PU身体乳涂抹扑  (1736735229475325194 · ELLE HA)
       - #01B 浴室玻璃水垢魔力擦    (1737446289758061936 · YU JIAO)
       - #07  加厚不锈钢Y字削皮刀   (1733103890028266551 · KICHIN Mall)
       - #14  合金夹条硬毛缝隙刷    (1732257809340335474 · SP Gia Dụng)
  3. Captures live original shop commission rate + paginates `商品关联达人` (sorted by sales DESC).
  4. Also checks `相似商品` for top 1-2 additional Vietnam listings of the same product to expand the
     original-shop creator pool (still prioritizing verified original-product sellers!).
  5. Computes exact Phase-1 poaching commission = `orig_comm + delta` (+3% to +4%, strictly within Boss's +2% to +5%)
     plus `5%` Shop Ads commission, with ZERO free sample.
  6. Persists structured pool to `config/six_sku_original_creators_pool.json` and upserts into `config/koc_zalo_crm.db`.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, has_captcha  # noqa: E402
from wf30_koc_zalo_crm import DB_PATH, init_db, upsert_creator  # noqa: E402
import wf22b_fastmoss_blueocean_5wave as fm  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
OUT_JSON = ROOT / "config" / "six_sku_original_creators_pool.json"
VIDEO_SEEDS_JSON = ROOT / "config" / "wf24b_fastmoss_video_seeds.json"

SIX_SKU_BENCHMARKS: list[dict[str, Any]] = [
    {
        "code": "#N8",
        "slug": "nano_hair_remover_vn",
        "name_zh": "纳米玻璃无痛物理脱毛器",
        "b_pid": "1739227277968115086",
        "c_pid": "1739316723105105369",
        "benchmark_pids": ["1737477312996214557"],
        "default_orig_comm": 10,
        "poach_delta_pct": 4,  # 10% -> 14% std (+4%, within +2~5%) + 5% Ads
        "video_seed_key": "nano_hair_remover_vn",
        "vn_kw_hints": ["tẩy lông", "triệt lông", "đá tẩy lông", "cục tẩy lông"],
    },
    {
        "code": "#06",
        "slug": "volume_magic_comb_vn",
        "name_zh": "透灰双层高颅顶魔力梳",
        "b_pid": "1739046694427854222",
        "c_pid": "1739317249046185433",
        "benchmark_pids": ["1737690952415020106"],
        "default_orig_comm": 10,
        "poach_delta_pct": 4,  # 10% -> 14% std (+4%) + 5% Ads
        "video_seed_key": "volume_magic_comb_vn",
        "vn_kw_hints": ["lược", "tạo phồng", "gỡ rối", "tóc"],
    },
    {
        "code": "#04",
        "slug": "pu_lotion_applicator_vn",
        "name_zh": "超大号PU身体乳涂抹扑",
        "b_pid": "1739046736000812430",
        "c_pid": "1739317419875796441",
        "benchmark_pids": ["1736735229475325194"],
        "default_orig_comm": 15,
        "poach_delta_pct": 3,  # 15% -> 18% std (+3%, within +2~5%) + 5% Ads
        "video_seed_key": "pu_lotion_applicator_vn",
        "vn_kw_hints": ["mút thoa kem", "dưỡng thể", "kem body", "bông mút"],
    },
    {
        "code": "#01B",
        "slug": "bathroom_magic_eraser_vn",
        "name_zh": "浴室玻璃水垢魔力擦/抛光板",
        "b_pid": "1739046218178463118",
        "c_pid": "1739317132773983705",
        "benchmark_pids": ["1737446289758061936"],
        "default_orig_comm": 8,
        "poach_delta_pct": 4,  # 8% -> 12% std (+4%, within +2~5%) + 5% Ads
        "video_seed_key": "bathroom_magic_eraser_vn",
        "vn_kw_hints": ["cặn canxi", "vách kính", "tẩy kính", "nhà tắm", "mút chà"],
    },
    {
        "code": "#07",
        "slug": "stainless_peeler_vn",
        "name_zh": "加厚不锈钢宽口Y字削皮刀",
        "b_pid": "",  # Not yet listed on B-shop; live on C-shop
        "c_pid": "1739317285828134361",
        "benchmark_pids": ["1733103890028266551"],
        "default_orig_comm": 8,
        "poach_delta_pct": 4,  # 8% -> 12% std (+4%) + 5% Ads
        "video_seed_key": "",
        "vn_kw_hints": ["dao bào", "gọt vỏ", "nạo rau"],
    },
    {
        "code": "#14",
        "slug": "crevice_brush_vn",
        "name_zh": "合金夹条硬毛缝隙清洁刷",
        "b_pid": "1739046797641680270",  # Check live stock on B-shop; live on C-shop
        "c_pid": "1739317084282324441",
        "benchmark_pids": ["1732257809340335474"],
        "default_orig_comm": 11,
        "poach_delta_pct": 4,  # 11% -> 15% std (+4%) + 5% Ads
        "video_seed_key": "",
        "vn_kw_hints": ["cọ khe", "bàn chải khe", "ron gạch"],
    },
]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _dismiss_fastmoss_modals(pg) -> None:
    try:
        body = pg.inner_text("body") or ""
        if "搜索全新升级" in body:
            pg.mouse.click(536, 353)
            pg.wait_for_timeout(800)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(400)
    except Exception:
        pass


def _parse_comm_pct(raw: Any, fallback: int) -> int:
    if raw is None:
        return fallback
    s = str(raw).strip().replace("%", "")
    try:
        v = float(s)
        if 0 < v < 1:
            v = v * 100.0
        vi = int(round(v))
        if 1 <= vi <= 40:
            return vi
    except Exception:
        pass
    return fallback


def _extract_creators_from_author_resp(j: dict, src_pid: str, shop_name: str, orig_comm: int) -> list[dict]:
    out = []
    if not isinstance(j, dict):
        return out
    code = j.get("code")
    if code not in (200, 0, "200", "0"):
        return out
    data = j.get("data") or {}
    lst = data.get("list") or []
    for it in lst:
        if not isinstance(it, dict):
            continue
        uid = str(it.get("unique_id") or "").strip().lstrip("@")
        if not uid or " " in uid:
            continue
        out.append({
            "handle": uid,
            "nick": str(it.get("nickname") or uid).strip()[:40],
            "uid": str(it.get("uid") or ""),
            "region": str(it.get("region") or "VN"),
            "sold_count_on_sku": int(float(it.get("sold_count") or 0)),
            "sale_amount_on_sku_vnd": int(float(it.get("sale_amount") or 0)),
            "d28_sale_amount_vnd": int(float(it.get("d28_sale_amount") or 0)),
            "author_total_gmv_vnd": int(float(it.get("author_sale_amount") or 0)),
            "author_total_sold": int(float(it.get("author_sold_count") or 0)),
            "followers": int(float(it.get("follower_count") or 0)),
            "start_promoting": str(it.get("start_promoting") or ""),
            "source_product_id": src_pid,
            "source_shop_name": shop_name,
            "source_orig_comm_pct": orig_comm,
            "tier": "fastmoss_verified_original",
        })
    return out


def _harvest_one_benchmark_pid(
    pg,
    bench_pid: str,
    default_comm: int,
    max_pages: int = 25,
    grab_similar: bool = True,
) -> dict[str, Any]:
    """Visit one FastMoss product detail page, read live commission + shop + paginate `商品关联达人`."""
    url = f"https://www.fastmoss.com/zh/e-commerce/detail/{bench_pid}"
    base_info: dict[str, Any] = {}
    author_pages: list[dict] = []
    similar_pids: list[dict] = []
    auth_blocked = False

    def on_resp(r):
        nonlocal auth_blocked
        if r.status != 200 or "fastmoss.com/api/" not in r.url:
            return
        u = r.url
        try:
            if "/api/goods/v3/base?" in u and f"product_id={bench_pid}" in u:
                j = r.json()
                if j.get("code") in (200, 0):
                    base_info["base"] = (j.get("data") or {}).get("product") or {}
                    base_info["shop"] = (j.get("data") or {}).get("shop") or {}
            elif "/api/goods/v3/baseInfo?" in u and f"product_id={bench_pid}" in u:
                j = r.json()
                if j.get("code") in (200, 0):
                    base_info["baseInfo"] = (j.get("data") or {}).get("product") or {}
            elif "/api/goods/v3/author?" in u and f"product_id={bench_pid}" in u:
                j = r.json()
                if str(j.get("code") or "").startswith("MAG_AUTH"):
                    auth_blocked = True
                else:
                    author_pages.append({"url": u, "json": j})
            elif "/api/goods/v3/similar" in u.lower() or "similar" in u.lower():
                j = r.json()
                if j.get("code") in (200, 0):
                    for it in ((j.get("data") or {}).get("list") or [])[:8]:
                        spid = str(it.get("product_id") or "")
                        if spid and spid != bench_pid and str(it.get("region") or "VN") == "VN":
                            similar_pids.append({
                                "product_id": spid,
                                "title": str(it.get("title") or "")[:60],
                                "sold_count": int(float(it.get("sold_count") or it.get("day7_sold_count") or 0)),
                                "commission_rate": it.get("commission_rate"),
                                "shop_name": str(it.get("shop_name") or ""),
                            })
        except Exception:
            pass

    pg.on("response", on_resp)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=35000)
        pg.wait_for_timeout(4000)
        if has_captcha(pg):
            return {"ok": False, "captcha": True, "creators": []}
        _dismiss_fastmoss_modals(pg)

        # Parse commission & shop from base_info OR visible DOM
        body = pg.inner_text("body") or ""
        prod_obj = base_info.get("base") or {}
        shop_obj = base_info.get("shop") or {}
        shop_name = str(shop_obj.get("name") or prod_obj.get("shop_name") or "").strip()
        if not shop_name:
            m_shop = re.search(r"店铺详情\s*\n\s*([^\n]+)", body)
            if m_shop:
                shop_name = m_shop.group(1).strip()[:40]

        raw_comm = prod_obj.get("commission_rate") or prod_obj.get("commission")
        if raw_comm is None:
            m_comm = re.search(r"佣金率[：:]\s*(\d+(?:\.\d+)?)\s*%", body)
            if m_comm:
                raw_comm = m_comm.group(1)
        orig_comm = _parse_comm_pct(raw_comm, default_comm)

        author_total_hint = 0
        m_ac = re.search(r"(\d[\d,\.]*)\s*\n\s*带货达人数", body)
        if m_ac:
            try:
                author_total_hint = int(float(m_ac.group(1).replace(",", "")))
            except Exception:
                pass

        # Click 商品关联达人 tab
        tab = pg.locator("a", has_text="商品关联达人").first
        if tab.count() > 0:
            tab.scroll_into_view_if_needed()
            tab.click(force=True)
            pg.wait_for_timeout(4200)

        # Try switching page size selector to 20 or 50 if available in AntD pagination!
        try:
            sz_sel = pg.locator(".ant-pagination-options-size-changer").first
            if sz_sel.count() > 0 and sz_sel.is_visible():
                sz_sel.scroll_into_view_if_needed()
                sz_sel.click(force=True)
                pg.wait_for_timeout(700)
                for opt_txt in ("50 条/页", "20 条/页", "10 条/页"):
                    opt = pg.locator(".ant-select-item-option").filter(has_text=opt_txt).first
                    if opt.count() > 0 and opt.is_visible():
                        opt.click(force=True)
                        pg.wait_for_timeout(3200)
                        break
        except Exception:
            pass

        # Paginate through all allowed pages cleanly
        for pg_no in range(2, max_pages + 1):
            if auth_blocked or has_captcha(pg):
                break
            prev_cnt = len(author_pages)
            # Find the pagination block closest to the creator table (first visible next button)
            nxt = pg.locator("li.ant-pagination-next:not(.ant-pagination-disabled)").first
            if nxt.count() == 0 or not nxt.is_visible():
                break
            try:
                nxt.scroll_into_view_if_needed()
                nxt.click(force=True)
            except Exception:
                break
            # Wait for new /api/goods/v3/author response or paywall modal
            for _w in range(10):
                pg.wait_for_timeout(450)
                if len(author_pages) > prev_cnt or auth_blocked:
                    break
                bnow = pg.inner_text("body") or ""
                if any(k in bnow for k in ("升级专业版", "升级旗舰版", "仅限专业版", "查看更多达人请升级", "超出查看限制")):
                    auth_blocked = True
                    pg.keyboard.press("Escape")
                    break
            if len(author_pages) == prev_cnt or auth_blocked:
                break
            time.sleep(random.uniform(0.9, 1.6))

        # Optionally click 相似商品 to discover top 1-2 additional Vietnam benchmark listings of same SKU
        if grab_similar and not has_captcha(pg):
            try:
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(300)
                sim_tab = pg.locator("a", has_text="相似商品").first
                if sim_tab.count() > 0:
                    sim_tab.scroll_into_view_if_needed()
                    sim_tab.click(force=True)
                    pg.wait_for_timeout(3500)
            except Exception:
                pass
    finally:
        pg.remove_listener("response", on_resp)

    # Deduplicate creators for this benchmark PID
    by_handle: dict[str, dict] = {}
    for ap in author_pages:
        for c in _extract_creators_from_author_resp(ap["json"], bench_pid, shop_name, orig_comm):
            hl = c["handle"].lower()
            if hl not in by_handle or c["sold_count_on_sku"] > by_handle[hl]["sold_count_on_sku"]:
                by_handle[hl] = c

    creators = sorted(
        by_handle.values(),
        key=lambda x: (x["sold_count_on_sku"], x["sale_amount_on_sku_vnd"], x["author_total_gmv_vnd"]),
        reverse=True,
    )
    return {
        "ok": True,
        "captcha": False,
        "bench_pid": bench_pid,
        "shop_name": shop_name,
        "orig_comm_pct": orig_comm,
        "real_price": str(prod_obj.get("real_price") or ""),
        "author_total_hint": author_total_hint,
        "pages_captured": len(author_pages),
        "auth_capped": auth_blocked,
        "creators": creators,
        "similar_candidates": similar_pids,
    }


def _load_local_vn_video_seed_creators(seed_key: str, vn_hints: list[str], exclude_lower: set[str], limit: int = 350) -> list[dict]:
    """Pull Vietnam same-product video creators from local wf24b_fastmoss_video_seeds.json as Tier-2 original-product pool."""
    if not seed_key or not VIDEO_SEEDS_JSON.exists():
        return []
    try:
        data = json.loads(VIDEO_SEEDS_JSON.read_text(encoding="utf-8"))
    except Exception:
        return []
    arr = data.get(seed_key) or []
    seen = set(exclude_lower)
    out = []
    for item in arr:
        if not isinstance(item, dict):
            continue
        kw = str(item.get("keyword") or item.get("title") or "").lower()
        # Require explicit Vietnamese product keyword match so we only keep real VN same-product creators!
        if not any(h.lower() in kw for h in vn_hints):
            continue
        raw_author = str(item.get("author") or "").strip().lstrip("@")
        # Must look like a valid TikTok handle (ascii alphanumeric + ._ , no spaces)
        if not raw_author or " " in raw_author or not re.match(r"^[A-Za-z0-9_.]{2,32}$", raw_author):
            continue
        low = raw_author.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append({
            "handle": raw_author,
            "nick": raw_author,
            "region": "VN",
            "sold_count_on_sku": 0,
            "sale_amount_on_sku_vnd": 0,
            "author_total_gmv_vnd": 0,
            "followers": 0,
            "source_product_id": str(item.get("video_id") or ""),
            "source_shop_name": f"TikTok同款实拍({item.get('source', 'seed')})",
            "tier": "tiktok_vn_same_product_video",
        })
        if len(out) >= limit:
            break
    return out


def run_harvest(max_pages: int = 25, include_similar: int = 1, cdp_port: int = 9222) -> dict[str, Any]:
    out: dict[str, Any] = {
        "updated_at_vn": _now_vn(),
        "strategy": "Phase1_Poach_Original_NoSample_Plus2to5Pct_Then_Phase2_HighSales_FreeSample_15_5",
        "skus": {},
        "totals": {},
    }

    with acquire_cdp_lock("WF3E_FM_6SKU_ORIG", wait_timeout_s=180, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            pg = ctx.new_page()
            pg.set_viewport_size({"width": 1440, "height": 950})
            try:
                # Quick login verify on first URL
                pg.goto("https://www.fastmoss.com/zh", wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(2500)
                body0 = pg.inner_text("body") or ""
                if any(tok in body0 for tok in ("登录/注册", "注册/登录", "您当前是游客")):
                    creds = fm.load_fastmoss_creds()
                    lres = fm.attempt_fastmoss_auto_login(pg, creds)
                    print("FASTMOSS LOGIN:", lres, flush=True)
                    if not lres.get("ok"):
                        raise RuntimeError(f"FastMoss login unavailable: {lres}")

                for spec in SIX_SKU_BENCHMARKS:
                    code = spec["code"]
                    print(f"\n=== [{code} {spec['name_zh']}] Harvesting original benchmark creators ===", flush=True)
                    all_creators_map: dict[str, dict] = {}
                    bench_reports: list[dict] = []
                    primary_orig_comm = spec["default_orig_comm"]
                    primary_shop = ""

                    for idx, bpid in enumerate(spec["benchmark_pids"]):
                        res = _harvest_one_benchmark_pid(
                            pg,
                            bpid,
                            default_comm=spec["default_orig_comm"],
                            max_pages=max_pages,
                            grab_similar=(include_similar > 0 and idx == 0),
                        )
                        if res.get("captcha"):
                            print(f"  [CAPTCHA STOP] Hit FastMoss verification on {code}/{bpid}!", flush=True)
                            break
                        if idx == 0:
                            primary_orig_comm = int(res.get("orig_comm_pct") or spec["default_orig_comm"])
                            primary_shop = str(res.get("shop_name") or "")
                        for c in res.get("creators") or []:
                            hl = c["handle"].lower()
                            if hl not in all_creators_map or c["sold_count_on_sku"] > all_creators_map[hl]["sold_count_on_sku"]:
                                all_creators_map[hl] = c
                        bench_reports.append({
                            "product_id": bpid,
                            "shop_name": res.get("shop_name"),
                            "orig_comm_pct": res.get("orig_comm_pct"),
                            "real_price": res.get("real_price"),
                            "author_total_hint": res.get("author_total_hint"),
                            "pages_captured": res.get("pages_captured"),
                            "auth_capped": res.get("auth_capped"),
                            "creators_captured": len(res.get("creators") or []),
                        })
                        print(
                            f"  [PRIMARY {bpid}] shop={res.get('shop_name')} | orig_comm={res.get('orig_comm_pct')}% "
                            f"| total_hint={res.get('author_total_hint')} | captured={len(res.get('creators') or [])} "
                            f"| pages={res.get('pages_captured')} | capped={res.get('auth_capped')}",
                            flush=True,
                        )

                        # Expand top similar same-SKU competitor listings (up to include_similar)
                        sim_cands = sorted(
                            res.get("similar_candidates") or [],
                            key=lambda x: int(x.get("sold_count") or 0),
                            reverse=True,
                        )[:include_similar]
                        for sc in sim_cands:
                            spid = sc["product_id"]
                            if spid in spec["benchmark_pids"]:
                                continue
                            time.sleep(random.uniform(1.2, 2.0))
                            sres = _harvest_one_benchmark_pid(
                                pg,
                                spid,
                                default_comm=primary_orig_comm,
                                max_pages=min(10, max_pages),
                                grab_similar=False,
                            )
                            if sres.get("captcha"):
                                break
                            for c in sres.get("creators") or []:
                                hl = c["handle"].lower()
                                if hl not in all_creators_map or c["sold_count_on_sku"] > all_creators_map[hl]["sold_count_on_sku"]:
                                    all_creators_map[hl] = c
                            bench_reports.append({
                                "product_id": spid,
                                "is_similar": True,
                                "shop_name": sres.get("shop_name") or sc.get("shop_name"),
                                "orig_comm_pct": sres.get("orig_comm_pct"),
                                "author_total_hint": sres.get("author_total_hint"),
                                "pages_captured": sres.get("pages_captured"),
                                "creators_captured": len(sres.get("creators") or []),
                            })
                            print(
                                f"  [SIMILAR {spid}] shop={sres.get('shop_name')} | orig_comm={sres.get('orig_comm_pct')}% "
                                f"| captured={len(sres.get('creators') or [])}",
                                flush=True,
                            )

                    fm_creators = sorted(
                        all_creators_map.values(),
                        key=lambda x: (x["sold_count_on_sku"], x["sale_amount_on_sku_vnd"], x["author_total_gmv_vnd"]),
                        reverse=True,
                    )
                    # Add Tier-2 verified Vietnamese same-product video creators from local seed pool
                    seed_creators = _load_local_vn_video_seed_creators(
                        spec.get("video_seed_key", ""),
                        spec.get("vn_kw_hints", []),
                        exclude_lower=set(all_creators_map.keys()),
                        limit=350,
                    )

                    # Compute exact Boss Phase-1 poaching commission: orig + (2~5%) std + 5% Ads
                    delta = int(spec["poach_delta_pct"])
                    poach_std_comm = max(primary_orig_comm + 2, min(primary_orig_comm + 5, primary_orig_comm + delta))
                    poach_ads_comm = 5

                    out["skus"][code] = {
                        "code": code,
                        "slug": spec["slug"],
                        "name_zh": spec["name_zh"],
                        "b_pid": spec["b_pid"],
                        "c_pid": spec["c_pid"],
                        "primary_shop": primary_shop,
                        "orig_comm_pct": primary_orig_comm,
                        "poach_std_comm_pct": poach_std_comm,
                        "poach_ads_comm_pct": poach_ads_comm,
                        "poach_delta_over_orig_pct": poach_std_comm - primary_orig_comm,
                        "benchmarks": bench_reports,
                        "fastmoss_original_count": len(fm_creators),
                        "vn_video_seed_count": len(seed_creators),
                        "fastmoss_creators": fm_creators,
                        "vn_video_seed_creators": seed_creators,
                    }
                    print(
                        f"  ==> [{code}] orig={primary_orig_comm}% -> POACH={poach_std_comm}% (+{poach_std_comm - primary_orig_comm}%) + {poach_ads_comm}% Ads "
                        f"| FastMoss_orig={len(fm_creators)} | VN_video_seeds={len(seed_creators)}",
                        flush=True,
                    )
                    time.sleep(random.uniform(1.5, 2.5))
            finally:
                pg.close()

    # Upsert all FastMoss original-shop creators into koc_zalo_crm.db
    conn = init_db(DB_PATH)
    upserted = 0
    total_fm = 0
    total_seed = 0
    unique_fm_handles: set[str] = set()
    for code, rec in out["skus"].items():
        tag = f"fm_orig_{code.lstrip('#').lower()}"
        total_fm += rec["fastmoss_original_count"]
        total_seed += rec["vn_video_seed_count"]
        for c in rec["fastmoss_creators"]:
            unique_fm_handles.add(c["handle"].lower())
            gmv = max(int(c.get("sale_amount_on_sku_vnd") or 0), int(c.get("d28_sale_amount_vnd") or 0))
            tier = "S" if (c["sold_count_on_sku"] >= 200 or gmv >= 30_000_000) else ("A" if (c["sold_count_on_sku"] >= 20 or gmv >= 5_000_000) else "B")
            upsert_creator(
                conn,
                {
                    "handle": c["handle"],
                    "nick": c["nick"],
                    "followers": int(c.get("followers") or 0),
                    "gmv_vnd": gmv,
                    "units_sold": int(c.get("sold_count_on_sku") or 0),
                    "tier": tier,
                    "source": tag,
                    "notes": f"原店{code}({c.get('source_shop_name')},原佣{c.get('source_orig_comm_pct')}%)单品销{c['sold_count_on_sku']}单/GMV {c['sale_amount_on_sku_vnd']:,}₫",
                },
            )
            upserted += 1
    conn.commit()
    conn.close()

    out["totals"] = {
        "fastmoss_original_records": total_fm,
        "fastmoss_unique_creators": len(unique_fm_handles),
        "vn_video_seed_records": total_seed,
        "crm_upserted": upserted,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== HARVEST SUMMARY ===", json.dumps(out["totals"], ensure_ascii=False), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pages", type=int, default=25)
    ap.add_argument("--include-similar", type=int, default=1)
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    run_harvest(max_pages=args.max_pages, include_similar=args.include_similar, cdp_port=args.cdp_port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
