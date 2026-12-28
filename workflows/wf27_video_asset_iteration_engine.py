#!/usr/bin/env python3
"""
WF27: E-Drive Video Asset Center + Category-Aware Self-Iterating Video R&D Ledger & 48h GMV Max Funnel Backfill.

Creates & maintains permanent categorized video assets on `E:\\TK_Video_Asset_Center\\` (882 GB drive):
  - `01_Benchmark_Originals/<category>/`
  - `02_Shot_Library/<category>/<01_Hook_Pain..05_CTA_Packshot>/`
  - `03_Rendered_Tests/<YYYY-MM-DD>/` (auto-archives passing Grade-S/A self-produced MP4s)
  - `04_Ledgers/视频爆款复盘迭代总表.xlsx` (+ synced copy in `tri_agent_hub/shared_files/`)
  - `05_Creator_Assets/`
  - `06_Daily_Scouting_Reports/`

Optionally pulls live GMV Max creative-level funnel metrics (`--pull-live`, CDP 9222) across all 5 main
campaigns (`cost, impressions, 2s/6s retention, CTR, CVR, orders, GMV, ROI`) to backfill real win/loss
attribution and concrete next-round iteration rules!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sys
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
E_ROOT = Path(r"E:\TK_Video_Asset_Center")
LEDGER_E_LATEST = E_ROOT / "04_Ledgers" / "视频爆款复盘迭代总表_latest.xlsx"
LEDGER_HUB_LATEST = ROOT / "tri_agent_hub" / "shared_files" / "视频爆款复盘迭代总表_latest.xlsx"
LIVE_FUNNEL_CACHE = ROOT / "config" / "wf27_live_video_funnel_latest.json"

SKU_CATEGORIES = [
    ("dishcloth_zero_vn", "01_Kitchen_Dishcloth", "厨房清洁·洗碗布", "1738679748299097486", "商品 GMV Max_单品_洗碗布"),
    ("bathroom_magic_eraser_vn", "02_Bathroom_MagicEraser", "浴室除垢·魔力擦", "1739046218178463118", "商品 GMV Max_单品_浴室魔力擦"),
    ("eyebrow_razor_fulltest", "03_Beauty_EyebrowRazor", "美妆工具·修眉刀", "1738703397814371726", "商品 GMV Max_单品_修眉刀"),
    ("oval_face_sponge_vn", "04_Beauty_FaceSponge", "美妆护肤·洗脸扑", "1738967422904927630", "商品 GMV Max_单品_洗脸扑"),
    ("laptop_stand_mini_vn", "05_3C_LaptopStand", "3C办公·笔记本支架", "1738967337902704014", "商品 GMV Max_单品_笔记本支架"),
]
SLOTS = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]

CATEGORY_PLAYBOOK = [
    (
        "厨房清洁·洗碗布",
        "脏油黑锅底/发臭旧海绵0-2s强反差特写",
        "1镜到底银丝1层揉搓起泡擦焦底不粘锅(0划痕)",
        "水龙头3秒冲净油污+甩干快干+20片叠厚实拍",
        "10片19K/20片34K/50片65K+平阳仓24h发",
        "严禁说2 lớp(只许1 lớp)/禁硬广分屏/禁底部白卡/均镜≥3.8s",
        "2s≥75% | 6s≥70% | CTR≥2.5% | CVR≥15% | ROI≥2.3",
    ),
    (
        "浴室除垢·魔力擦",
        "满屏白雾水垢浴室玻璃/锈斑水龙头0-2s直击",
        "蘸清水纯物理单手来回擦拭(一半脏一半透亮对比)",
        "擦完水珠滑落镜面反光+特写双面灰砂与青绿EVA芯",
        "1片17.9K/2片37K主推/3片49K+无需化学剂不伤手",
        "严禁夸张腐蚀文字/必须露双面灰砂+绿松石芯/均镜≥3.8s",
        "2s≥75% | 6s≥70% | CTR≥2.5% | CVR≥15% | ROI≥2.2",
    ),
    (
        "美妆工具·修眉刀",
        "杂乱眉形/新手怕传统刀片划伤皮肤0-2s真脸特写",
        "淡紫双头带梳安全微距防护网轻刮眉毛+小头修精细边",
        "刮完皮肤不红不刺痛+眉刷一梳定型+套盖便携展示",
        "1支17K/2支32K囤货价+送护盖安全新手闭眼入",
        "严禁出现金属裸刀片/必须淡紫双头带梳真外观/均镜≥3.8s",
        "2s≥75% | 6s≥70% | CTR≥2.8% | CVR≥16% | ROI≥2.4",
    ),
    (
        "美妆护肤·洗脸扑",
        "手洗搓不出泡/防晒残余黑头闷痘0-2s痛点直击",
        "椭圆扑浸水嘭弹+指套手带稳套手上揉出绵密奶油泡",
        "贴合鼻翼轻柔打圈洗净+拧干悬挂透气不发霉",
        "1片17K/2片29K/3片39K家庭装+三色马卡龙实拍",
        "必须露出椭圆带手带特征/禁圆形无手带错素材/均镜≥3.8s",
        "2s≥75% | 6s≥70% | CTR≥2.5% | CVR≥15% | ROI≥2.2",
    ),
    (
        "3C办公·笔记本支架",
        "低头看电脑颈椎酸痛/大支架笨重放不进包0-2s痛点",
        "撕背胶贴机底+单指'咔哒'弹开7mm隐形支架8°/13°两档",
        "大力打字稳如泰山不晃动+机底悬空散热+合拢放进内胆包",
        "1对37K/2对59K(银黑混搭)+合金耐压承重实测",
        "严禁出现折叠大架子/必须7mm微型粘贴款/均镜≥3.8s",
        "2s≥72% | 6s≥68% | CTR≥2.5% | CVR≥14% | ROI≥2.2",
    ),
]


def _num_val(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("%", "").replace("₫", "").strip()
    try:
        return float(s)
    except Exception:
        return 0.0


def _pct_val(v) -> float:
    x = _num_val(v)
    if isinstance(v, str) and "%" in v:
        return round(x, 2)
    # TikTok GMV Max returns play_2s_rate/ctr as decimals (0.0335 = 3.35%, 0.783 = 78.3%) OR percentage strings
    if 0.0 < x <= 1.0:
        return round(x * 100.0, 2)
    return round(x, 2)


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def ensure_e_drive_structure() -> dict:
    """Create the permanent categorized asset folders on E:\\TK_Video_Asset_Center\\."""
    created = 0
    for sub in (
        "01_Benchmark_Originals/06_New_Categories",
        "01_Benchmark_Originals/07_CrossCategory_Virals",
        "02_Shot_Library/06_New_Categories",
        "03_Rendered_Tests",
        "04_Ledgers",
        "05_Creator_Assets",
        "06_Daily_Scouting_Reports",
    ):
        p = E_ROOT / sub
        if not p.exists():
            p.mkdir(parents=True, exist_ok=True)
            created += 1

    for _sku, folder, _zh, _pid, _cm in SKU_CATEGORIES:
        p1 = E_ROOT / "01_Benchmark_Originals" / folder
        if not p1.exists():
            p1.mkdir(parents=True, exist_ok=True)
            created += 1
        for sl in SLOTS:
            p2 = E_ROOT / "02_Shot_Library" / folder / sl
            if not p2.exists():
                p2.mkdir(parents=True, exist_ok=True)
                created += 1
    return {"e_root": str(E_ROOT), "newly_created_dirs": created}


def archive_rendered_mp4s_to_e() -> tuple[int, dict[str, str]]:
    """Mirror verified rendered MP4s from queue/outputs into E:\\TK_Video_Asset_Center\\03_Rendered_Tests\\."""
    q_path = ROOT / "config" / "gmvmax_publish_queue.json"
    items = []
    if q_path.exists():
        raw = json.loads(q_path.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else (raw.get("items") or [])

    copied = 0
    e_map: dict[str, str] = {}
    # Archive recent 120 rendered/uploaded MP4s to E:\TK_Video_Asset_Center\03_Rendered_Tests\
    for it in items[-120:]:
        if not isinstance(it, dict):
            continue
        vp = Path(str(it.get("path") or it.get("video_path") or ""))
        if not vp.exists() or vp.suffix.lower() != ".mp4":
            continue
        day_s = str(it.get("uploaded_at") or it.get("added_at") or datetime.now(VN_TZ).strftime("%Y-%m-%d"))[:10]
        sku = str(it.get("sku") or "misc")
        dest_dir = E_ROOT / "03_Rendered_Tests" / day_s / sku
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_p = dest_dir / vp.name
        if not dest_p.exists():
            try:
                shutil.copy2(vp, dest_p)
                copied += 1
            except Exception:
                continue
        e_map[vp.name] = str(dest_p)
    return copied, e_map


def pull_live_gmvmax_video_funnel_api(days: int = 7) -> list[dict]:
    """Pull live video-level GMV Max funnel metrics across all active B-shop campaigns via Official Marketing API v1.3 (zero CDP browser!)."""
    eng_dir = str(ROOT / "engine")
    if eng_dir not in sys.path:
        sys.path.insert(0, eng_dir)
    import tiktok_marketing_api_client as tt_api

    camps = tt_api.list_gmv_max_campaigns(["PRODUCT_GMV_MAX"])
    rows_all: list[dict] = []
    seen_pairs: set[tuple[str, str]] = set()

    for sku, _folder, zh, pid, camp_match in SKU_CATEGORIES:
        matched_c = next(
            (c for c in camps if str(c.get("operation_status") or "").upper() == "ENABLE" and camp_match in str(c.get("campaign_name") or "")),
            None,
        )
        if not matched_c:
            matched_c = next((c for c in camps if camp_match in str(c.get("campaign_name") or "")), None)
        if not matched_c:
            continue
        cid = str(matched_c.get("campaign_id") or "")
        ig_id = str(pid)
        try:
            cinfo = tt_api.get_gmv_max_campaign_info(cid)
            igs = [str(x) for x in (cinfo.get("item_group_ids") or []) if x]
            if igs:
                ig_id = igs[0]
        except Exception:
            pass
        if (cid, ig_id) in seen_pairs:
            continue
        seen_pairs.add((cid, ig_id))

        vlist, total_num = tt_api.get_creative_video_report(cid, ig_id, days=days, max_pages=6)
        sku_added = 0
        for item in vlist:
            iid = str((item.get("dimensions") or {}).get("item_id") or "")
            if not iid or iid == "-1":
                continue
            m = item.get("metrics") or {}
            cost = _num_val(m.get("cost"))
            orders = int(round(_num_val(m.get("orders"))))
            impr = int(round(_num_val(m.get("product_impressions"))))
            clicks = int(round(_num_val(m.get("product_clicks"))))
            gmv = _num_val(m.get("gross_revenue"))
            roi = _num_val(m.get("roi"))
            if roi == 0.0 and cost > 0 and gmv > 0:
                roi = gmv / cost
            raw_st = str(m.get("creative_delivery_status") or "").upper()
            # Keep videos that have delivery/impressions/spend/orders (skip completely unserved excluded 0-impr noise beyond first 40)
            if impr == 0 and cost == 0 and orders == 0 and sku_added >= 40:
                continue
            st_lbl = "已探索" if raw_st in ("EXCLUDED", "NOT_DELIVERING", "REJECTED", "COMPLETED") else "探索中"
            ctr_raw = _num_val(m.get("product_click_rate"))
            cvr_raw = _num_val(m.get("ad_conversion_rate"))
            v2s_raw = _num_val(m.get("ad_video_view_rate_2s"))
            v6s_raw = _num_val(m.get("ad_video_view_rate_6s"))
            ctr = round(clicks / impr * 100.0, 2) if (impr > 0 and clicks > 0) else round(ctr_raw * 100.0 if 0 < ctr_raw <= 1.0 else ctr_raw, 2)
            cvr = round(orders / clicks * 100.0, 2) if (clicks > 0 and orders > 0) else round(cvr_raw * 100.0 if 0 < cvr_raw <= 1.0 else cvr_raw, 2)
            v2s = round(v2s_raw * 100.0 if 0 < v2s_raw <= 1.0 else v2s_raw, 1)
            v6s = round(v6s_raw * 100.0 if 0 < v6s_raw <= 1.0 else v6s_raw, 1)
            cap = str(m.get("title") or "").strip()[:90]
            cap_l = cap.lower()
            is_own = any(h in cap_l for h in ("kimcat", "kim cat", "kim cát"))
            rows_all.append({
                "sku": sku,
                "category": zh,
                "product_id": ig_id,
                "campaign_id": cid,
                "item_id": iid,
                "source_type": "官号自产(0%佣)" if is_own else "真人达人/混池",
                "account": "Kim Cát Official" if is_own else "B-Shop Pool",
                "caption": cap,
                "explore_status": st_lbl,
                "creative_delivery_status": raw_st,
                "cost_vnd": round(cost),
                "impressions": impr,
                "clicks": clicks,
                "v2s_pct": v2s,
                "v6s_pct": v6s,
                "ctr_pct": ctr,
                "cvr_pct": cvr,
                "orders": orders,
                "gmv_vnd": round(gmv),
                "roi": round(roi, 2),
            })
            sku_added += 1
        print(f"  [WF27 OFFICIAL API v1.3] {zh} (camp={cid}): captured {sku_added} / {total_num} creatives", flush=True)

    rows_all.sort(key=lambda x: (x["orders"], x["cost_vnd"], x["impressions"]), reverse=True)
    LIVE_FUNNEL_CACHE.write_text(
        json.dumps(
            {
                "updated_at_vn": _now_vn(),
                "data_source": "official_marketing_api_v1.3",
                "total": len(rows_all),
                "rows": rows_all,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return rows_all


def pull_live_gmvmax_video_funnel(cdp_port: int = 9222, force_browser: bool = False) -> list[dict]:
    """Pull live video-level GMV Max funnel metrics: Official Marketing API v1.3 first (zero CDP!), browser XHR fallback."""
    if not force_browser:
        try:
            api_rows = pull_live_gmvmax_video_funnel_api(days=7)
            if api_rows:
                return api_rows
        except Exception as exc:
            print(f"  [WF27] Official API pull fallback to browser CDP {cdp_port}: {exc}", flush=True)
    from playwright.sync_api import sync_playwright

    rows_all: list[dict] = []
    with acquire_cdp_lock("WF27_FUNNEL_BACKFILL", wait_timeout_s=180, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            try:
                page.set_viewport_size({"width": 1520, "height": 960})
                for sku, _folder, zh, pid, camp_match in SKU_CATEGORIES:
                    c_reqs: list[tuple[str, str]] = []

                    def _on_req(req, _cr=c_reqs):
                        if "post_creative_list" in req.url and req.method == "POST":
                            _cr.append((req.url, req.post_data or "{}"))

                    page.on("request", _on_req)
                    try:
                        page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="commit", timeout=45000)
                    except Exception:
                        pass
                    page.wait_for_timeout(6500)
                    pt1 = page.evaluate(
                        """(cm) => {
                            for (const r of document.querySelectorAll('tr, [role="row"], div')) {
                                const t = r.innerText || '';
                                if (t.includes(cm) && t.includes('数据分析') && t.length < 480) {
                                    const els = Array.from(r.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '数据分析');
                                    if (els.length) {
                                        els[0].scrollIntoView({block: 'center'});
                                        const rc = els[0].getBoundingClientRect();
                                        return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
                                    }
                                }
                            }
                            return null;
                        }""",
                        camp_match,
                    )
                    if not pt1:
                        page.remove_listener("request", _on_req)
                        continue
                    page.mouse.click(pt1["x"], pt1["y"])
                    page.wait_for_timeout(4000)
                    pt2 = page.evaluate(
                        """(pid) => {
                            for (const tr of document.querySelectorAll('tr, [role="row"]')) {
                                const t = tr.innerText || '';
                                if (t.includes(pid) && t.includes('数据分析')) {
                                    const els = Array.from(tr.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '数据分析');
                                    if (els.length) {
                                        els[0].scrollIntoView({block: 'center'});
                                        const rc = els[0].getBoundingClientRect();
                                        return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
                                    }
                                }
                            }
                            return null;
                        }""",
                        pid,
                    )
                    if not pt2:
                        page.remove_listener("request", _on_req)
                        continue
                    page.mouse.click(pt2["x"], pt2["y"])
                    page.wait_for_timeout(4500)
                    page.remove_listener("request", _on_req)
                    if not c_reqs:
                        continue

                    url_api, body_s = c_reqs[0]
                    base = json.loads(body_s)
                    for pg_i in range(1, 7):
                        q = json.loads(json.dumps(base))
                        q["page"] = pg_i
                        q["page_size"] = 50
                        rj = page.evaluate(
                            """async ([u, b]) => {
                                const r = await fetch(u, {method:'POST', credentials:'include', headers:{'content-type':'application/json'}, body:JSON.stringify(b)});
                                return await r.json();
                            }""",
                            [url_api, q],
                        )
                        tbl = ((rj or {}).get("data") or {}).get("table") or []
                        if not tbl:
                            break
                        for r in tbl:
                            iid = str(r.get("item_id") or "")
                            if not iid or iid == "-1":
                                continue
                            cost = _num_val(r.get("mixed_real_cost") or r.get("cost") or r.get("billed_cost"))
                            orders = int(round(_num_val(r.get("onsite_roi2_shopping_sku") or r.get("onsite_shopping") or r.get("orders"))))
                            if cost < 1000 and orders == 0 and pg_i > 2:
                                continue
                            acct = str(r.get("tt_account_name") or "").strip()
                            al = acct.lower()
                            is_own = (not acct) or any(h in al for h in ("kimcat", "kim cat", "kim cát", "cửa hàng", "official"))
                            st = str(r.get("item_delivery_status") or "")
                            st_lbl = "已探索" if st == "3" else "探索中"
                            gmv = _num_val(r.get("onsite_roi2_shopping_value") or r.get("onsite_shopping_value") or r.get("gross_revenue"))
                            roi = _num_val(r.get("onsite_mixed_real_roi2_shopping") or r.get("onsite_roi2_shopping_roas") or r.get("onsite_shopping_roas"))
                            if roi == 0.0 and cost > 0 and gmv > 0:
                                roi = gmv / cost
                            impr = int(round(_num_val(r.get("roi2_show_cnt") or r.get("impressions") or r.get("show_cnt"))))
                            clicks = int(round(_num_val(r.get("roi2_click_cnt") or r.get("clicks"))))
                            ctr = round(clicks / impr * 100.0, 2) if (impr > 0 and clicks > 0) else _pct_val(r.get("roi2_ctr") or r.get("ctr") or r.get("product_click_rate"))
                            cvr = round(orders / clicks * 100.0, 2) if (clicks > 0 and orders > 0) else _pct_val(r.get("onsite_shopping_sku_cvr") or r.get("onsite_shopping_cvr") or r.get("cvr"))
                            v2s = _pct_val(r.get("play_2s_rate") or r.get("video_watched_2s_rate"))
                            v6s = _pct_val(r.get("play_6s_rate") or r.get("video_watched_6s_rate"))
                            rows_all.append(
                                {
                                    "sku": sku,
                                    "category": zh,
                                    "product_id": pid,
                                    "item_id": iid,
                                    "source_type": "官号自产(0%佣)" if is_own else "真人达人",
                                    "account": acct or "Kim Cát Official",
                                    "caption": str(r.get("material_name") or r.get("title") or r.get("caption") or "")[:90],
                                    "explore_status": st_lbl,
                                    "cost_vnd": round(cost),
                                    "impressions": impr,
                                    "clicks": clicks,
                                    "v2s_pct": round(v2s, 1),
                                    "v6s_pct": round(v6s, 1),
                                    "ctr_pct": round(ctr, 2),
                                    "cvr_pct": round(cvr, 2),
                                    "orders": orders,
                                    "gmv_vnd": round(gmv),
                                    "roi": round(roi, 2),
                                }
                            )
                        pag = ((rj or {}).get("data") or {}).get("pagination") or {}
                        if pg_i >= int(pag.get("page_count") or 1):
                            break
                    print(f"  [WF27 FUNNEL] {zh}: captured {sum(1 for x in rows_all if x['sku']==sku)} creatives", flush=True)
            finally:
                page.close()

    rows_all.sort(key=lambda x: (x["orders"], x["cost_vnd"]), reverse=True)
    LIVE_FUNNEL_CACHE.write_text(
        json.dumps({"updated_at_vn": _now_vn(), "total": len(rows_all), "rows": rows_all}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return rows_all


def _diagnose_video(r: dict) -> tuple[str, str]:
    cost = float(r.get("cost_vnd") or 0)
    orders = int(r.get("orders") or 0)
    roi = float(r.get("roi") or 0)
    v2s = float(r.get("v2s_pct") or 0)
    ctr = float(r.get("ctr_pct") or 0)
    cvr = float(r.get("cvr_pct") or 0)

    if orders >= 2 and roi >= 2.2:
        return "🏆 爆款母版胜出", "提权复制同款前3秒钩子，换3套越南真人声线+换中段实操镜微裂变"
    if orders >= 1 and roi >= 1.8:
        return "✅ 盈利潜力款", "留在ROI保护自动池跑长尾，拆解其开头与卖点录入类目模板"
    if cost >= 40000 and orders == 0:
        if 0 < v2s < 70:
            return "🔪 40K止损(开头弱)", "2s停留偏低：直接替换前2秒脏污/痛点强反差首帧重剪"
        if 0 < ctr < 2.0:
            return "🔪 40K止损(点击弱)", "CTR偏低：前4秒加清晰实操动作+核心痛点口播"
        return "🔪 40K止损(转化弱)", "停投淘汰，核查价格锚点/小黄车弹出时机/是否图文不符"
    if cost >= 20000 and orders > 0 and roi < 1.5:
        if 0 < cvr < 12:
            return "⚠️ 有单低ROI(转化弱)", "缩减赘余铺垫，压缩至20-26s并强化主推组合装性价比"
        return "⚠️ 有单低ROI", "严禁手动加热，留自然流/高ROI底线池观察"
    if cost > 0:
        return "🧪 探索观察中", "样本不足(<20K消耗)，继续由WF19D每30分钟守卫观察"
    return "⏳ 待探索冷启", "真人达人片可进50K探索池；自产片留自动池自然探索"


def build_iteration_workbook(live_rows: list[dict], e_map: dict[str, str]) -> list[str]:
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10)
    win_fill = PatternFill("solid", fgColor="DCFCE7")
    warn_fill = PatternFill("solid", fgColor="FEF9C3")
    kill_fill = PatternFill("solid", fgColor="FEE2E2")

    # Sheet 1: Full Video Test & Live GMV Max Funnel Post-Mortem
    ws1 = wb.active
    ws1.title = "1_全量视频实盘漏斗复盘"
    h1 = [
        "类目", "来源类型", "账号", "作品ID", "探索状态", "视频标题/文件名",
        "消耗(₫)", "曝光", "2s停留%", "6s停留%", "CTR%", "CVR%",
        "出单数", "GMV(₫)", "实盘ROI", "胜败归因", "下轮迭代动作",
    ]
    for ci, h in enumerate(h1, 1):
        c = ws1.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws1.row_dimensions[1].height = 26

    for ri, r in enumerate(live_rows[:400], 2):
        verdict, action = _diagnose_video(r)
        vals = [
            r.get("category"), r.get("source_type"), r.get("account"), r.get("item_id"),
            r.get("explore_status"), r.get("caption"), r.get("cost_vnd"), r.get("impressions"),
            r.get("v2s_pct"), r.get("v6s_pct"), r.get("ctr_pct"), r.get("cvr_pct"),
            r.get("orders"), r.get("gmv_vnd"), r.get("roi"), verdict, action,
        ]
        for ci, v in enumerate(vals, 1):
            cell = ws1.cell(row=ri, column=ci, value=v)
            cell.font = body_font
            if ci == 16:
                cell.fill = win_fill if ("胜出" in verdict or "盈利" in verdict) else (kill_fill if "止损" in verdict else warn_fill)
                cell.font = Font(name="Microsoft YaHei", size=10, bold=True)
    w1 = [16, 14, 20, 22, 10, 36, 12, 10, 10, 10, 9, 9, 9, 12, 10, 18, 42]
    for ci, w in enumerate(w1, 1):
        ws1.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws1.freeze_panes = "A2"
    ws1.auto_filter.ref = f"A1:Q{max(2, min(400, len(live_rows)) + 1)}"

    # Sheet 2: Self-Produced 0%-Comm R&D Ledger (archived on E:)
    ws2 = wb.create_sheet("2_自产0佣金研发资产台账")
    h2 = ["日期", "SKU", "状态", "07b审片分", "钩子/模板ID", "配音声线", "标题", "E盘永久归档路径"]
    for ci, h in enumerate(h2, 1):
        c = ws2.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
    q_path = ROOT / "config" / "gmvmax_publish_queue.json"
    q_items = []
    if q_path.exists():
        raw = json.loads(q_path.read_text(encoding="utf-8"))
        q_items = raw if isinstance(raw, list) else (raw.get("items") or [])
    for ri, it in enumerate(reversed(q_items[-200:]), 2):
        if not isinstance(it, dict):
            continue
        vp = Path(str(it.get("path") or it.get("video_path") or ""))
        vals2 = [
            str(it.get("uploaded_at") or it.get("added_at") or "")[:16],
            it.get("sku") or "",
            it.get("status") or "",
            f"{it.get('grade','')}/{it.get('audit_score') or it.get('score') or ''}".strip("/"),
            it.get("archetype") or it.get("hook_id") or it.get("slot_id") or vp.stem[:26],
            it.get("voice_persona") or it.get("persona") or "",
            str(it.get("caption_vi") or it.get("caption") or "")[:65],
            e_map.get(vp.name, str(vp)),
        ]
        for ci, v in enumerate(vals2, 1):
            ws2.cell(row=ri, column=ci, value=v).font = body_font
    for ci, w in enumerate([18, 24, 14, 11, 24, 18, 42, 56], 1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws2.freeze_panes = "A2"

    # Sheet 3: Category Playbook & Auditor Iron Standards
    ws3 = wb.create_sheet("3_分类目爆款公式与审片红线")
    h3 = ["类目", "0-2s黄金钩子公式", "3-12s实操演示公式", "13-20s实证收口公式", "价格锚点与卖点", "L0一票否决审片红线", "达标漏斗KPI线"]
    for ci, h in enumerate(h3, 1):
        c = ws3.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
    for ri, row_p in enumerate(CATEGORY_PLAYBOOK, 2):
        for ci, v in enumerate(row_p, 1):
            cell = ws3.cell(row=ri, column=ci, value=v)
            cell.font = body_font
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws3.row_dimensions[ri].height = 38
    for ci, w in enumerate([18, 30, 34, 34, 30, 36, 34], 1):
        ws3.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w

    # Sheet 4: Local & E-Drive Shot Bank Inventory
    ws4 = wb.create_sheet("4_分槽位素材库存盘点")
    h4 = ["SKU", "类目", "01_Hook痛点", "02_Demo实操", "03_Proof对比", "04_Closeup特写", "05_CTA收口", "总切片数", "E盘镜像目录"]
    for ci, h in enumerate(h4, 1):
        c = ws4.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
    for ri, (sku, folder, zh, _pid, _cm) in enumerate(SKU_CATEGORIES, 2):
        counts = []
        for sl in SLOTS:
            d_sl = ROOT / "products" / sku / "shot_bank" / sl
            n_mp4 = len(list(d_sl.glob("*.mp4"))) if d_sl.exists() else 0
            counts.append(n_mp4)
        vals4 = [sku, zh, *counts, sum(counts), str(E_ROOT / "02_Shot_Library" / folder)]
        for ci, v in enumerate(vals4, 1):
            ws4.cell(row=ri, column=ci, value=v).font = body_font
    for ci, w in enumerate([24, 18, 13, 13, 13, 15, 12, 11, 46], 1):
        ws4.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w

    # Sheet 5: Cross-Category & Multi-Category Viral Benchmark Library (FFmpeg Verified)
    ws5 = wb.create_sheet("5_跨类目高ROI爆款打法库")
    h5 = [
        "来源/类目", "视频ID", "大盘战绩(播放/销量)", "时长(s)", "镜头数", "实测均镜(s)",
        "可迁移跨类目发动机/核心钩子", "E盘原片路径", "6帧拆解图路径",
    ]
    for ci, h in enumerate(h5, 1):
        c = ws5.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws5.row_dimensions[1].height = 26

    cross_rows = []
    cm_path = E_ROOT / "01_Benchmark_Originals" / "07_CrossCategory_Virals" / "multicat_cross_manifest.json"
    if cm_path.exists():
        try:
            for r in (json.loads(cm_path.read_text(encoding="utf-8")).get("records") or []):
                cross_rows.append([
                    r.get("category_zh") or "",
                    r.get("video_id") or "",
                    f"{r.get('views','')} / {r.get('est_sales','')} ({r.get('est_gmv_vnd','')})".strip(" /()"),
                    r.get("duration_s", 0),
                    r.get("shot_count", 0),
                    r.get("avg_shot_s", 0),
                    r.get("hook_pattern_zh") or r.get("title_zh") or "",
                    r.get("e_mp4") or "",
                    r.get("strip_jpg") or "",
                ])
        except Exception:
            pass
    ai_path = E_ROOT / "01_Benchmark_Originals" / "07_CrossCategory_Virals" / "fastmoss_ai_virals" / "ai_virals_metrics.json"
    if ai_path.exists():
        try:
            for r in json.loads(ai_path.read_text(encoding="utf-8")):
                vid = str(r.get("video_id") or "")
                note = "FastMoss 12月越南AI带货热榜实盘（高原生一镜到底/单场景连续证明）"
                if vid == "7710561009995402497":
                    note = "【在途新品同款#2】黄水滴带手带身体乳扑 30.1s 居家沙发一镜到底涂腿"
                elif vid == "7709202012440775957":
                    note = "【AI榜#1 洗衣机槽清洁】0.1s 倒液动势 → 18s 胶圈黑垢厌恶冲击 → 排污实证 → 双瓶收口"
                cross_rows.append([
                    "FastMoss 12月AI带货榜",
                    vid,
                    "12月越南AI热榜(AD投流)",
                    r.get("dur", 0),
                    r.get("shots", 0),
                    r.get("avg_shot_s", 0),
                    note,
                    r.get("mp4") or "",
                    r.get("strip") or "",
                ])
        except Exception:
            pass

    for ri, row_v in enumerate(cross_rows, 2):
        for ci, v in enumerate(row_v, 1):
            cell = ws5.cell(row=ri, column=ci, value=v)
            cell.font = body_font
            if ci == 7:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    for ci, w in enumerate([22, 22, 28, 9, 8, 11, 46, 52, 52], 1):
        ws5.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws5.freeze_panes = "A2"

    day_tag = datetime.now(VN_TZ).strftime("%Y%m%d")
    out_paths = [
        LEDGER_E_LATEST,
        E_ROOT / "04_Ledgers" / f"视频爆款复盘迭代总表_{day_tag}.xlsx",
        LEDGER_HUB_LATEST,
    ]
    saved = []
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(p))
        saved.append(str(p))
    return saved


def sync_product_libraries_to_e() -> dict:
    """Incrementally mirror benchmark originals and shot_bank clips into E:\\TK_Video_Asset_Center."""
    sku_to_folder = {sku: folder for sku, folder, *_ in SKU_CATEGORIES}
    bench_copied = 0
    shot_copied = 0
    bench_total = 0
    shot_total = 0
    products_dir = ROOT / "products"
    if not products_dir.exists():
        return {"bench_copied": 0, "shot_copied": 0, "bench_total": 0, "shot_total": 0}

    for sku_dir in sorted(products_dir.iterdir()):
        if not sku_dir.is_dir() or sku_dir.name.startswith("_"):
            continue
        folder = sku_to_folder.get(sku_dir.name, f"06_New_Categories/{sku_dir.name}")
        # 1) Benchmark originals
        for sub_name in ("aff_winners", "wf29_viral_a", "raw_videos", "raw_videos_wf24"):
            sub = sku_dir / sub_name
            if not sub.exists():
                continue
            dst_dir = E_ROOT / "01_Benchmark_Originals" / folder / sub_name
            dst_dir.mkdir(parents=True, exist_ok=True)
            for mp4 in sub.rglob("*.mp4"):
                if "_quarantine" in str(mp4).lower():
                    continue
                bench_total += 1
                dst = dst_dir / mp4.name
                if not dst.exists() or dst.stat().st_size != mp4.stat().st_size:
                    try:
                        shutil.copy2(mp4, dst)
                        bench_copied += 1
                    except Exception:
                        pass
        # 2) Shot library (preserve slot subdirectories when present)
        sb = sku_dir / "shot_bank"
        if sb.exists():
            for mp4 in sb.rglob("*.mp4"):
                if "_quarantine" in str(mp4).lower():
                    continue
                shot_total += 1
                rel = mp4.relative_to(sb)
                dst = E_ROOT / "02_Shot_Library" / folder / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                if not dst.exists() or dst.stat().st_size != mp4.stat().st_size:
                    try:
                        shutil.copy2(mp4, dst)
                        shot_copied += 1
                    except Exception:
                        pass
    return {
        "bench_copied": bench_copied,
        "shot_copied": shot_copied,
        "bench_total": bench_total,
        "shot_total": shot_total,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="WF27: E-Drive Video Asset Center & 48h GMV Max Funnel Backfill")
    ap.add_argument("--pull-live", action="store_true", help="Pull live GMV Max creative-level funnel metrics via CDP 9222")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    st = ensure_e_drive_structure()
    lib_sync = sync_product_libraries_to_e()
    copied, e_map = archive_rendered_mp4s_to_e()
    if args.pull_live:
        try:
            live_rows = pull_live_gmvmax_video_funnel(cdp_port=args.cdp_port)
        except Exception as exc:
            print(f"[WF27 LIVE PULL WARN] falling back to cached/seed funnel: {exc}", flush=True)
            live_rows = []
    elif LIVE_FUNNEL_CACHE.exists():
        live_rows = (json.loads(LIVE_FUNNEL_CACHE.read_text(encoding="utf-8")).get("rows") or [])
    else:
        live_rows = []
    if not live_rows:
        # Fallback seed from WF19E + own_remix_creatives_audit_latest so Excel is always rich and populated
        wf19e_p = ROOT / "config" / "wf19e_unexplored_creators_latest.json"
        if wf19e_p.exists():
            d19 = json.loads(wf19e_p.read_text(encoding="utf-8"))
            for _slug, cinfo in (d19.get("campaigns") or {}).items():
                for bucket, st_lbl in (("top_explored_winners", "已探索"), ("top_unexplored_candidates", "探索中")):
                    for rec in (cinfo.get(bucket) or []):
                        if str(rec.get("item_id") or "") in ("", "-1"):
                            continue
                        live_rows.append({
                            "sku": _slug,
                            "category": cinfo.get("sku_zh") or _slug,
                            "product_id": cinfo.get("product_id") or "",
                            "item_id": str(rec.get("item_id")),
                            "source_type": "真人达人",
                            "account": rec.get("account") or "",
                            "caption": rec.get("caption") or "",
                            "explore_status": st_lbl,
                            "cost_vnd": round(float(rec.get("cost") or 0)),
                            "impressions": int(rec.get("impressions") or 0),
                            "v2s_pct": 0.0,
                            "v6s_pct": 0.0,
                            "ctr_pct": round(float(rec.get("ctr") or 0), 2),
                            "cvr_pct": 0.0,
                            "orders": int(rec.get("orders") or 0),
                            "gmv_vnd": round(float(rec.get("gmv") or 0)),
                            "roi": round(float(rec.get("roi") or 0), 2),
                        })
    saved = build_iteration_workbook(live_rows, e_map)
    print(
        json.dumps(
            {
                "ok": True,
                "updated_at_vn": _now_vn(),
                "e_structure": st,
                "library_sync": lib_sync,
                "mp4s_archived_to_e": copied,
                "e_archive_total": len(e_map),
                "live_funnel_videos": len(live_rows),
                "excel_paths": saved,
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
