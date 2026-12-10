#!/usr/bin/env python3
"""
WF6D: Creator Sample-to-Video Tracking, Official Overdue Reminder & High-Value DM Nudge Engine
(达人寄样出片全链路跟踪引擎 · 已发货/处理中全量盘点 + 官方一键催拍 + 高GMV达人分级脚本私信促产).

Ownership: Window B (`config/agent_ownership_charter.json`).
STRICT BOUNDARY: NEVER clicks Approve or Reject on `待审核` (owned exclusively by Window A's WF6C).
Operates strictly on `已发货` (Shipped) & `处理中` (In-Progress) tabs + `affiliate/im` DM follow-ups.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import re
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
SAMPLE_URL = f"https://affiliate.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={SHOP_ID}"
IM_URL = f"https://seller-vn.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}"

PIPELINE_PATH = ROOT / "config" / "creator_video_pipeline.json"
LEDGER_PATH = ROOT / "config" / "wf6_followup_ledger.json"
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"

SKU_HOOK_TIPS: dict[str, tuple[str, str]] = {
    "1738679748299097486": (
        "Khăn lưới bạc 2 lớp không dính dầu",
        "0-2s quay cận cảnh chà thẳng nồi cháy khét / chảo chống dính KHÔNG TRẦY XƯỚC, "
        "3-10s xả nhẹ dưới vòi nước trôi sạch dầu mỡ trong 3 giây, "
        "11-18s chốt combo 20 miếng 34K siêu hời (chỉ 1.7K/miếng) trong giỏ hàng cam!",
    ),
    "1738703397814371726": (
        "Dao tỉa lông mày 2 đầu có lược chải",
        "0-2s quay cận cảnh chải & tỉa gọn chân mày chỉ trong 5 giây (lưỡi vi lưới an toàn không rách da), "
        "3-12s so sánh 2 bên trước-sau cực nét, 13-18s chốt giá mềm có sẵn hộp nắp bảo vệ trong giỏ cam!",
    ),
    "1738967422904927630": (
        "Bọt biển rửa mặt oval có quai đeo tay",
        "0-2s bóp nhẹ tạo bọt siêu mịn + luồn tay vào quai chống trơn tuột cực tiện, "
        "3-12s lau sạch kem chống nắng/bụi bẩn trên mặt êm ru không rát da, 13-18s chốt combo thay mới hàng tháng!",
    ),
    "1738967337902704014": (
        "Giá đỡ laptop mini siêu mỏng 7mm",
        "0-2s gập phẳng 7mm kẹp gọn sau máy tính rồi bật lên góc nghiêng 15° gõ phím cực đã, "
        "3-12s test chịu lực vững chắc + tản nhiệt mát máy, 13-18s chốt combo 2 đôi 43.9K siêu tiết kiệm!",
    ),
}


def _parse_vnd(raw) -> int:
    if raw is None or "未" in str(raw) or str(raw).strip() in ("", "-"):
        return 0
    s = str(raw).strip()
    m = re.search(r"([\d.,]+)\s*(Tr|tr|M|m|K|k|万)", s)
    if m:
        val = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u in ("Tr", "tr", "M", "m"):
            return int(round(val * 1_000_000))
        if u in ("K", "k"):
            return int(round(val * 1_000))
        if u == "万":
            return int(round(val * 10_000))
    dig = re.sub(r"[^\d]", "", s)
    return int(dig) if dig else 0


def _parse_int(raw) -> int:
    dig = re.sub(r"[^\d]", "", str(raw or ""))
    return int(dig) if dig else 0


def _parse_pct(raw) -> float | None:
    if raw is None or "%" not in str(raw):
        return None
    m = re.search(r"([\d.]+)", str(raw))
    return float(m.group(1)) if m else None


def _save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("replied", {})
            d.setdefault("nudged", {})
            d.setdefault("history", [])
            return d
        except Exception:
            pass
    return {"replied": {}, "nudged": {}, "history": []}


def _append_ops_log(entry: dict):
    arr = []
    if OPS_LOG_PATH.exists():
        try:
            arr = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8"))
            if not isinstance(arr, list):
                arr = []
        except Exception:
            arr = []
    arr.append(entry)
    _save_json(OPS_LOG_PATH, arr)


def _extract_creator_record(g: dict, stage: str) -> dict:
    ad = g.get("apply_deatil") or g.get("apply_detail") or {}
    ag = g.get("apply_group") or ad.get("apply_info") or g.get("apply_info") or g
    ci = (
        ad.get("creator_info")
        or ag.get("creator_info")
        or g.get("creator_info")
        or (g.get("apply_info") or {}).get("creator_info")
        or {}
    )
    handle = str(
        ci.get("name")
        or ci.get("handle")
        or ci.get("unique_id")
        or ci.get("creator_name")
        or ag.get("creator_name")
        or ag.get("creator_handle")
        or ag.get("handle")
        or ""
    ).strip()
    nick = str(ci.get("nick_name") or ci.get("nickname") or ag.get("creator_nick_name") or handle).strip()
    gmv = _parse_vnd(ci.get("gmv") or ag.get("gmv"))
    units = _parse_int(ci.get("item_sold") or ag.get("item_sold"))
    level = _parse_int(ci.get("ecom_level") or ag.get("ecom_level"))
    score = _parse_int(ci.get("credit_score_overall") or ag.get("credit_score_overall"))
    fulfill = _parse_pct(ci.get("fulfillment_rate") or ag.get("fulfillment_rate"))
    views = _parse_int(ci.get("content_video_views") or ag.get("content_video_views"))
    star = int(ci.get("is_star_creator") or 0)
    reqs = g.get("apply_infos") or ad.get("apply_infos") or ag.get("apply_infos") or g.get("samples") or []
    pids: list[str] = []
    if ag.get("product_id"):
        pids.append(str(ag.get("product_id")))
    for r in (reqs if isinstance(reqs, list) else []):
        pid = str(r.get("product_id") or (r.get("product_info") or {}).get("product_id") or "").strip()
        if pid and pid not in pids:
            pids.append(pid)
    # Priority score for video-production follow-up
    prio = (gmv / 1_000_000.0) * 10.0 + units * 0.2 + level * 15.0 + (50.0 if star else 0.0) + (views / 100.0)
    return {
        "stage": stage,
        "group_id": str(ag.get("group_id") or ag.get("apply_id") or g.get("group_id") or ""),
        "creator_oec_id": str(ci.get("creator_oec_id") or ci.get("creator_id") or ag.get("creator_id") or ""),
        "handle": handle,
        "nick": nick,
        "level": level,
        "star": star,
        "gmv_vnd": gmv,
        "units_30d": units,
        "views_30d": views,
        "score": score,
        "fulfill_pct": fulfill,
        "product_ids": pids,
        "req_count": len(reqs) if isinstance(reqs, list) and reqs else int(ag.get("apply_cnt") or ag.get("apply_num") or 1),
        "priority_score": round(prio, 1),
    }


def _build_nudge_message(rec: dict) -> str:
    handle = rec["nick"] or rec["handle"] or "bạn"
    pid = next((p for p in rec.get("product_ids") or [] if p in SKU_HOOK_TIPS), "1738679748299097486")
    prod_name, hook_tip = SKU_HOOK_TIPS[pid]
    is_vip = rec["gmv_vnd"] >= 5_000_000 or rec["units_30d"] >= 80 or rec["level"] >= 4 or rec["star"] == 1
    if rec["stage"] == "已发货":
        return (
            f"Chào {handle} ạ ❤️ Mẫu {prod_name} từ kho Bình Dương của Shop Kim Cát Tâm Điện đang trên đường giao hỏa tốc tới bạn rồi nha!\n"
            f"🎬 Gợi ý kịch bản 18s đang cắn đề xuất siêu mạnh cho mã này: {hook_tip}\n"
            f"🚀 Đặc biệt: ngay khi clip bạn vừa đăng, Shop cam kết ưu tiên bơm thẳng ngân sách Ads GMV Max "
            f"{'500K₫/ngày (gói VIP)' if is_vip else '300K₫/ngày'} vào clip đẹp để kéo view & bùng hoa hồng 15% cho kênh nhé!"
        )
    return (
        f"Chào {handle} ạ 🌸 Kiện mẫu {prod_name} từ Shop Kim Cát Tâm Điện bạn đã nhận được và test thử chưa ạ?\n"
        f"🔥 Đang sát đợt Sale lớn 12.12 nên traffic cực nóng! Bạn tranh thủ lên sớm 1 clip ngắn 15–20s nhé:\n"
        f"• {hook_tip}\n"
        f"🚀 Clip lên sớm & rõ nét Shop ưu tiên bơm thẳng Ads GMV Max "
        f"{'500K₫/ngày (ưu tiên VIP cho kênh mạnh)' if is_vip else '300K₫/ngày'} để đẩy đơn & hoa hồng 15% ngay cho bạn nha! Cần hỗ trợ thêm mẫu mới cứ nhắn Shop ạ ❤️"
    )


def _fetch_tab_groups(page, tab_label: str, captured: list[tuple[str, dict, dict]]) -> list[dict]:
    """Click a non-approval tab (`已发货` or `处理中`) and paginate its group list."""
    before_len = len(captured)
    tab = page.locator("[role='tab'], button, div, span").filter(has_text=re.compile(rf"^{tab_label}(\s*\(\d+\)|\s+\d+)?$"))
    clicked = False
    for i in range(min(tab.count(), 12)):
        el = tab.nth(i)
        try:
            if el.is_visible():
                el.click(force=True, timeout=3000)
                clicked = True
                break
        except Exception:
            continue
    if not clicked:
        loc = page.get_by_text(tab_label, exact=False)
        if loc.count() > 0:
            loc.first.click(force=True, timeout=3000)
    t0 = time.time()
    while time.time() - t0 < 10.0:
        if len(captured) > before_len:
            time.sleep(0.8)
            break
        time.sleep(0.4)
    if len(captured) <= before_len:
        return []
    url, req_body, first_json = captured[-1]
    out: list[dict] = []
    seen_ids: set[str] = set()

    def _add(lst):
        for g in (lst or []):
            ag = g.get("apply_group") or {}
            gid = str(ag.get("group_id") or g.get("group_id") or "")
            key = gid or json.dumps(g, sort_keys=True)[:80]
            if key not in seen_ids:
                seen_ids.add(key)
                out.append(g)

    _add(first_json.get("agg_info") or first_json.get("apply_list") or first_json.get("list") or first_json.get("data"))
    if out and not _extract_creator_record(out[0], tab_label)["handle"]:
        print(f"  [DEBUG {tab_label} full] {json.dumps(out[0], ensure_ascii=False)[:900]}", flush=True)
    has_more = bool(first_json.get("has_more"))
    pg = 2
    while has_more and pg <= 12:
        q = json.loads(json.dumps(req_body))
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
                [url, q],
            )
            _add((rj or {}).get("agg_info") or (rj or {}).get("apply_list") or (rj or {}).get("list") or (rj or {}).get("data"))
            has_more = bool((rj or {}).get("has_more"))
        except Exception:
            break
        pg += 1
    return out


def _extract_handle_from_row_text(row_txt: str) -> str:
    """Extract clean TikTok handle from a 处理中 table row inner_text."""
    for tok in re.split(r"[\t\n]+", row_txt or ""):
        t = tok.strip()
        if not t or t in (".", "-", "·"):
            continue
        if re.fullmatch(r"[A-Za-z0-9._]{3,32}", t) and not t.isdigit():
            return t
    return ""


def _infer_pid_from_text(row_txt: str) -> str:
    tl = (row_txt or "").lower()
    if "dao tỉa" in tl or "lông mày" in tl:
        return "1738703397814371726"
    if "bọt biển" in tl or "rửa mặt" in tl:
        return "1738967422904927630"
    if "giá đỡ laptop" in tl or "laptop" in tl:
        return "1738967337902704014"
    return "1738679748299097486"


def _nudge_via_inprog_inline_drawer(
    page,
    by_handle: dict[str, dict],
    ledger: dict,
    now_ts: float,
    ts_vn: str,
    cooldown_sec: float,
    max_nudges: int,
    dry_run: bool,
) -> list[dict]:
    """Click the inline chat button directly on 处理中 table rows to open TikTok's built-in IM drawer and send product-tailored nudges."""
    sent: list[dict] = []
    seen_this_run: set[str] = set()
    # TikTok uses split virtual tables (left info rows vs right sticky action column), so pair each chat button by Y-coordinate!
    row_infos = page.evaluate("""() => {
        const out = [];
        for (const tr of document.querySelectorAll('tr, [role="row"]')) {
            const r = tr.getBoundingClientRect();
            const txt = (tr.innerText || '').trim();
            if (r.height > 20 && r.y > 120 && txt.length > 20) {
                out.push({cy: r.y + r.height / 2, txt});
            }
        }
        return out;
    }""")
    chat_btns = page.locator(
        "button:has-text('联系'), button:has-text('消息'), a:has-text('联系'), "
        "[aria-label*='chat' i], [aria-label*='message' i], [data-tid*='im'], [class*='im-icon'], [class*='chat']"
    )
    bcount = chat_btns.count()
    for idx in range(min(bcount, 60)):
        if len(sent) >= max_nudges:
            break
        chat_btn = chat_btns.nth(idx)
        try:
            if not chat_btn.is_visible():
                continue
            bbox = chat_btn.bounding_box()
        except Exception:
            continue
        if not bbox or bbox["y"] < 120:
            continue
        bcy = bbox["y"] + bbox["height"] / 2.0
        best_txt = ""
        best_dy = 45.0
        for ri in row_infos:
            dy = abs(ri["cy"] - bcy)
            if dy < best_dy:
                best_dy = dy
                best_txt = ri["txt"]
        row_txt = best_txt
        handle = _extract_handle_from_row_text(row_txt)
        if not handle or handle in seen_this_run:
            continue
        last_n = ledger["nudged"].get(handle)
        if last_n and (now_ts - float(last_n.get("ts") or 0)) < cooldown_sec:
            continue

        seen_this_run.add(handle)
        rec = by_handle.get(handle) or {
            "handle": handle,
            "nick": handle,
            "stage": "处理中",
            "gmv_vnd": 0,
            "units_30d": 0,
            "level": 3,
            "star": 0,
            "product_ids": [_infer_pid_from_text(row_txt)],
        }
        if not rec.get("product_ids"):
            rec["product_ids"] = [_infer_pid_from_text(row_txt)]
        msg = _build_nudge_message(rec)
        if dry_run:
            sent.append({"handle": handle, "stage": "处理中", "gmv_vnd": rec["gmv_vnd"], "dry_run": True})
            continue

        try:
            chat_btn.click(force=True, timeout=3000)
            time.sleep(2.5)
            box = page.locator("textarea[placeholder*='发送消息'], textarea[placeholder*='消息'], textarea").first
            if box.count() > 0 and box.is_visible():
                box.click(timeout=3000)
                box.fill(msg)
                time.sleep(0.4)
                sb = page.get_by_role("button", name="发送").last
                if sb.count() > 0 and sb.is_visible():
                    sb.click(timeout=3000)
                else:
                    box.press("Enter")
                time.sleep(1.2)
                # Close inline IM drawer cleanly before next row
                page.keyboard.press("Escape")
                time.sleep(0.6)
                close_x = page.locator("[class*='drawer'] [aria-label='Close'], [class*='im'] [class*='close'], [role='dialog'] [aria-label='Close']").last
                if close_x.count() > 0:
                    try:
                        if close_x.is_visible():
                            close_x.click(force=True, timeout=1500)
                            time.sleep(0.5)
                    except Exception:
                        pass
                ledger["nudged"][handle] = {"ts": now_ts, "at": ts_vn, "stage": "处理中", "source": "wf6d_inline_drawer"}
                ledger["history"].append({"action": "wf6d_nudge", "handle": handle, "stage": "处理中", "gmv_vnd": rec["gmv_vnd"], "at": ts_vn})
                _save_json(LEDGER_PATH, ledger)
                sent.append({"handle": handle, "nick": rec["nick"], "stage": "处理中", "gmv_vnd": rec["gmv_vnd"], "product_ids": rec["product_ids"]})
                print(f"  [✅ 内嵌IM已精准催拍] @{handle} (GMV={rec['gmv_vnd']:,}₫ | SKU={rec['product_ids'][0][-6:]})", flush=True)
        except Exception as exc:
            print(f"  [WARN] inline DM @{handle} failed: {exc}", flush=True)
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
    return sent


def _send_im_message_by_handle(page, handle: str, msg_text: str, creator_oec_id: str = "") -> bool:
    """Open creator IM chat directly by creator_oec_id (works even for first-time chat!) or sidebar search."""
    if not handle and not creator_oec_id:
        return False
    opened = False
    if creator_oec_id:
        for base in (
            f"https://affiliate.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}&creator_oec_id={creator_oec_id}",
            f"https://seller-vn.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}&creator_id={creator_oec_id}",
        ):
            try:
                page.goto(base, wait_until="domcontentloaded", timeout=30000)
                time.sleep(3.5)
                box = page.locator("textarea[placeholder*='发送消息'], textarea[placeholder*='消息'], textarea").first
                if box.count() > 0 and box.is_visible():
                    opened = True
                    break
            except Exception:
                continue

    if not opened and handle:
        search_inp = page.locator("input[placeholder*='搜索'], input[placeholder*='达人'], input[placeholder*='Search']").first
        if search_inp.count() > 0:
            search_inp.click(timeout=5000)
            search_inp.fill("")
            time.sleep(0.3)
            search_inp.fill(handle)
            search_inp.press("Enter")
            time.sleep(2.2)
            clicked = page.evaluate(
                """(h) => {
                    const hl = h.toLowerCase();
                    const items = Array.from(document.querySelectorAll('div, li, span'));
                    for (const el of items) {
                        const r = el.getBoundingClientRect();
                        if (r.x > 460 || r.width < 40 || r.height < 14 || r.height > 120 || r.y < 80) continue;
                        const t = (el.innerText || '').trim().toLowerCase();
                        if (t && (t === hl || t.includes(hl)) && t.length < 180) {
                            el.click();
                            return true;
                        }
                    }
                    return false;
                }""",
                handle,
            )
            if clicked:
                time.sleep(1.8)
                opened = True

    if not opened:
        return False

    box = page.locator("textarea[placeholder*='发送消息'], textarea[placeholder*='消息'], textarea").first
    if box.count() == 0 or not box.is_visible():
        return False
    box.click(timeout=4000)
    box.fill(msg_text)
    time.sleep(0.4)
    send_btn = page.get_by_role("button", name="发送").last
    if send_btn.count() > 0 and send_btn.is_visible():
        send_btn.click(timeout=4000)
    else:
        box.press("Enter")
    time.sleep(1.2)
    return True


def run_wf6d(max_nudges: int = 12, cooldown_days: int = 4, cdp_port: int = 9222, dry_run: bool = False) -> dict:
    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    print(f"=== 🎯 WF6D 达人寄样出片全链路跟踪引擎 | port={cdp_port} | dry_run={dry_run} ===", flush=True)

    ledger = _load_ledger()
    now_ts = time.time()
    cooldown_sec = cooldown_days * 86400

    shipped_recs: list[dict] = []
    inprog_recs: list[dict] = []
    tab_counts: dict[str, int] = {}
    official_reminded = 0
    dm_nudged: list[dict] = []
    dm_not_in_im: list[str] = []

    with acquire_cdp_lock("WF6D_TRACKER", wait_timeout_s=300, port=cdp_port):
        if cdp_port == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1520, "height": 940})
            try:
                captured: list[tuple[str, dict, dict]] = []

                def on_resp(resp):
                    u = resp.url
                    if resp.status == 200 and "affiliate/sample/group/list" in u and resp.request.method == "POST":
                        try:
                            captured.append((u, json.loads(resp.request.post_data or "{}"), resp.json()))
                        except Exception:
                            pass

                page.on("response", on_resp)
                page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=45000)
                time.sleep(6)

                # Dismiss onboarding if present
                try:
                    sb = page.get_by_text("开始", exact=True)
                    if sb.count() > 0 and sb.first.is_visible():
                        sb.first.click(force=True)
                        time.sleep(1)
                except Exception:
                    pass

                # Parse tab counters from top bar
                body_top = page.inner_text("body")[:2000]
                for label in ("待审核", "待发货", "已发货", "处理中", "已完成"):
                    m = re.search(rf"{label}\s*\(?(\d+)\)?", body_top)
                    if m:
                        tab_counts[label] = int(m.group(1))
                print(f"  [Tab 实时计数] {tab_counts}", flush=True)

                # 1) Read 已发货 (Shipped) tab
                raw_shipped = _fetch_tab_groups(page, "已发货", captured)
                shipped_recs = [_extract_creator_record(g, "已发货") for g in raw_shipped]
                print(f"  [已发货盘点] 抓到 {len(shipped_recs)} 位达人", flush=True)

                # 2) Read 处理中 (In-Progress / Delivered awaiting video) tab
                raw_inprog = _fetch_tab_groups(page, "处理中", captured)
                inprog_recs = [_extract_creator_record(g, "处理中") for g in raw_inprog]
                print(f"  [处理中盘点] 抓到 {len(inprog_recs)} 位达人", flush=True)

                # 2b) Official one-click 全部提醒 on 处理中 if overdue creators exist
                body_inprog = page.inner_text("body")[:3000]
                om = re.search(r"(\d+)\s*位达人收到样品满\s*\d+\s*天", body_inprog)
                overdue_n = int(om.group(1)) if om else 0
                remind_btn = page.get_by_role("button", name="全部提醒")
                if overdue_n > 0 and remind_btn.count() > 0:
                    if not dry_run:
                        try:
                            remind_btn.first.click(timeout=3500)
                            time.sleep(1.5)
                            for lbl in ("发送提醒", "发送", "确认", "确定"):
                                mb = page.locator("[role='dialog'] button, .core-modal button, .pulse-modal button").filter(has_text=lbl)
                                if mb.count() > 0:
                                    mb.last.click(timeout=3000)
                                    time.sleep(1.5)
                                    official_reminded = overdue_n
                                    print(f"  [📣 官方全部提醒] 已向 {overdue_n} 位超期未出片达人触发官方催拍！", flush=True)
                                    break
                        except Exception as exc:
                            print(f"  [WARN] 官方提醒异常: {exc}", flush=True)
                    else:
                        print(f"  [DRY 官方全部提醒] 检测到 {overdue_n} 位超期未出片达人", flush=True)

                # 3) Deduplicate by handle (merge multi-SKU sample holders into 1 VIP message!) & rank
                by_handle: dict[str, dict] = {}
                for r in (inprog_recs + shipped_recs):
                    h = r["handle"]
                    if not h:
                        continue
                    if h not in by_handle:
                        by_handle[h] = json.loads(json.dumps(r))
                    else:
                        for pid in r.get("product_ids") or []:
                            if pid not in by_handle[h]["product_ids"]:
                                by_handle[h]["product_ids"].append(pid)
                        by_handle[h]["req_count"] += r.get("req_count", 1)
                combined = sorted(
                    by_handle.values(),
                    key=lambda x: (x["stage"] == "处理中", x["priority_score"]),
                    reverse=True,
                )
                eligible = []
                for r in combined:
                    last_n = ledger["nudged"].get(r["handle"])
                    if last_n and (now_ts - float(last_n.get("ts") or 0)) < cooldown_sec:
                        continue
                    eligible.append(r)

                print(f"  [精准催拍池] 去重后={len(combined)} 人 | 过冷却可触达={len(eligible)} 人 | 本轮上限={max_nudges}", flush=True)

                if max_nudges > 0:
                    # Primary path: use TikTok's built-in inline IM drawer right on the 处理中 table rows!
                    dm_nudged.extend(
                        _nudge_via_inprog_inline_drawer(
                            page, by_handle, ledger, now_ts, ts_vn, cooldown_sec, max_nudges, dry_run
                        )
                    )
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    summary = {
        "ok": True,
        "ts_vn": ts_vn,
        "dry_run": dry_run,
        "tab_counts": tab_counts,
        "shipped_tracked": len(shipped_recs),
        "in_progress_tracked": len(inprog_recs),
        "official_reminded_count": official_reminded,
        "dm_nudged_count": len(dm_nudged),
        "dm_nudged": dm_nudged,
        "dm_not_found_in_im_count": len(dm_not_in_im),
        "top_20_priority_creators": sorted(inprog_recs + shipped_recs, key=lambda x: x["priority_score"], reverse=True)[:20],
    }
    _save_json(PIPELINE_PATH, summary)
    if not dry_run:
        _append_ops_log({
            "ts_vn": ts_vn,
            "actor": "antigravity Window B (WF6D creator video tracker)",
            "action": "creator_sample_video_tracking_and_nudge",
            "tab_counts": tab_counts,
            "shipped_tracked": len(shipped_recs),
            "in_progress_tracked": len(inprog_recs),
            "official_reminded": official_reminded,
            "dm_nudged_count": len(dm_nudged),
            "dm_handles": [x["handle"] for x in dm_nudged],
        })
    print(
        f"=== ✅ WF6D 完成 | 已发货={len(shipped_recs)} | 处理中={len(inprog_recs)} | 官方催拍={official_reminded} | 精准私信催拍={len(dm_nudged)} ===",
        flush=True,
    )
    return summary


def main():
    ap = argparse.ArgumentParser(description="WF6D Creator Sample-to-Video Tracking & DM Nudge Engine")
    ap.add_argument("--max-nudges", type=int, default=12)
    ap.add_argument("--cooldown-days", type=int, default=4)
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    run_wf6d(max_nudges=args.max_nudges, cooldown_days=args.cooldown_days, cdp_port=args.cdp_port, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
