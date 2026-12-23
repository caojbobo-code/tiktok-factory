#!/usr/bin/env python3
"""
WF3G — Zero-Quota TOP 20 Proven Creator VIP Repeat-Shooting & Cross-SKU Binder.

Inspired directly by Benchmark Store A's blackhead scraper 0->3,214 playbook
(only 19 total creators, top 5 repeat-shooting 3-5 angles each = 3,214 orders!):
  1. Mines our OWN live proven selling / high-CTR creators from `wf27_live_video_funnel_latest.json`.
  2. Cross-matches every TOP 20 creator against `koc_zalo_crm.db`, `creator_video_pipeline.json`,
     and `E:\\TK_Video_Asset_Center\\05_Creator_Assets\\全类目高销达人资产总表_latest.xlsx`.
  3. Upgrades every matched creator in `koc_zalo_crm.db` to `source='vip_proven_top20'` / `tier='S'`
     so `WF31` adds & pitches them at ABSOLUTE #1 PRIORITY (0 TikTok quota consumed!).
  4. Exports `TOP20_出单真神达人连拍跨品绑定表_latest.xlsx` (E-drive + Hub) with ready-to-send
     personalized Vietnamese repeat-shooting + Magic Eraser (17.9K₫) Open-Plan cross-sell pitches.
  5. Optional `--send-existing-im` mode: uses `CDP 9223` (existing Seller IM conversations ONLY,
     0 weekly invite quota consumed!) to send personalized repeat-shooting & cross-SKU pitches
     to TOP proven creators we already have active IM threads with.
"""
from __future__ import annotations

import argparse
import collections
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import time

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import silent_win  # noqa: F401
from cdp_lock import acquire_cdp_lock
from koc_trust_pack import IMG_08_TIKTOK_IM_SAFE, send_tiktok_im_safe_image

VN_TZ = timezone(timedelta(hours=7))
FUNNEL_PATH = ROOT / "config" / "wf27_live_video_funnel_latest.json"
PIPELINE_PATH = ROOT / "config" / "creator_video_pipeline.json"
CRM_DB_PATH = ROOT / "config" / "koc_zalo_crm.db"
STATE_PATH = ROOT / "config" / "wf3g_vip_binder_state.json"
E_CREATOR_DIR = Path(r"E:\TK_Video_Asset_Center\05_Creator_Assets")
HUB_SHARED = ROOT / "tri_agent_hub" / "shared_files"

SKU_VN_NAME = {
    "dishcloth_zero_vn": "Khăn lưới bạc rửa chén (19K)",
    "bathroom_magic_eraser_vn": "Mút tẩy cặn canxi kính nhà tắm (17.9K)",
    "eyebrow_razor_fulltest": "Dao tỉa lông mày 2 đầu (17K)",
    "oval_face_sponge_vn": "Bông rửa mặt bọt biển",
    "laptop_stand_mini_vn": "Giá đỡ laptop mini 7mm",
}


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def build_top20_vip_list(top_n: int = 20) -> list[dict]:
    if not FUNNEL_PATH.exists():
        return []
    rows = json.loads(FUNNEL_PATH.read_text(encoding="utf-8")).get("rows") or []
    by_c = collections.defaultdict(lambda: {
        "orders": 0, "gmv_vnd": 0.0, "max_ctr": 0.0, "max_v2s": 0.0,
        "max_cvr": 0.0, "videos": 0, "skus": set(), "item_ids": [],
    })
    for r in rows:
        if r.get("source_type") == "官号自产(0%佣)":
            continue
        acc = str(r.get("account") or "").strip()
        if not acc:
            continue
        b = by_c[acc]
        b["orders"] += int(r.get("orders") or 0)
        b["gmv_vnd"] += float(r.get("gmv_vnd") or 0)
        b["max_ctr"] = max(b["max_ctr"], float(r.get("ctr_pct") or 0))
        b["max_v2s"] = max(b["max_v2s"], float(r.get("v2s_pct") or 0))
        b["max_cvr"] = max(b["max_cvr"], float(r.get("cvr_pct") or 0))
        b["videos"] += 1
        b["skus"].add(str(r.get("sku") or ""))
        if r.get("item_id"):
            b["item_ids"].append(str(r["item_id"]))

    # Load lookup maps from CRM DB & pipeline
    nick_to_crm: dict[str, dict] = {}
    if CRM_DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(CRM_DB_PATH))
            for h, nick, phone, zst, src in conn.execute(
                "SELECT handle, nick, zalo_phone, zalo_status, source FROM creators"
            ).fetchall():
                rec = {"handle": h or "", "nick": nick or "", "zalo_phone": phone or "", "zalo_status": zst or "", "source": src or ""}
                for key in (h, nick):
                    if key:
                        nick_to_crm[key.strip().lower()] = rec
            conn.close()
        except Exception:
            pass

    if PIPELINE_PATH.exists():
        try:
            pl = json.loads(PIPELINE_PATH.read_text(encoding="utf-8"))
            for c in (pl.get("top_20_priority_creators") or []):
                for key in (c.get("handle"), c.get("nick")):
                    if key and key.strip().lower() not in nick_to_crm:
                        nick_to_crm[key.strip().lower()] = {
                            "handle": c.get("handle") or "",
                            "nick": c.get("nick") or "",
                            "zalo_phone": "",
                            "zalo_status": "",
                            "source": "pipeline",
                        }
        except Exception:
            pass

    ranked = sorted(
        by_c.items(),
        key=lambda kv: (kv[1]["orders"], kv[1]["max_ctr"], kv[1]["gmv_vnd"]),
        reverse=True,
    )[:top_n]

    out: list[dict] = []
    for rank, (acc, b) in enumerate(ranked, 1):
        crm = nick_to_crm.get(acc.lower()) or {}
        skus_sorted = sorted(b["skus"])
        missing_hero = []
        if "bathroom_magic_eraser_vn" not in b["skus"]:
            missing_hero.append("Mút tẩy cặn canxi kính nhà tắm (17.9K - mẫu FREE cho KOC VIP)")
        if "dishcloth_zero_vn" not in b["skus"]:
            missing_hero.append("Khăn lưới bạc rửa chén (19K - dễ nổ trăm đơn)")
        if "eyebrow_razor_fulltest" not in b["skus"]:
            missing_hero.append("Dao tỉa lông mày 2 đầu (17K)")
        cross_txt = " + ".join(missing_hero[:2])
        won_sku = SKU_VN_NAME.get(skus_sorted[0], skus_sorted[0]) if skus_sorted else "sản phẩm shop"
        pitch_vi = (
            f"Chào {acc} ơi! Bên kho Kim Cát cảm ơn bạn nhiều nha, clip {won_sku} của bạn kéo đơn rất tốt "
            f"({b['orders']} đơn, CTR {b['max_ctr']:.1f}%). Bên mình đang ưu tiên đẩy GMV Max mạnh cho kênh bạn: "
            f"1) Bạn quay thêm 2-3 góc mới mã này là bên mình bơm Ads đẩy tiếp ngay; "
            f"2) Shop đã mở sẵn Hợp tác Công khai (HH 15-16% + HH Ads 7%, tự gắn giỏ ngay không cần chờ mời) cho mã hot {cross_txt}. "
            f"Bạn nhắn mình số Zalo để bên mình gửi link & ưu tiên duyệt mẫu/đẩy Ads 1-1 cho bạn nha!"
        )
        out.append({
            "rank": rank,
            "account": acc,
            "handle": crm.get("handle") or "",
            "zalo_phone": crm.get("zalo_phone") or "",
            "zalo_status": crm.get("zalo_status") or "",
            "orders": b["orders"],
            "gmv_vnd": round(b["gmv_vnd"]),
            "max_ctr_pct": round(b["max_ctr"], 2),
            "max_2s_pct": round(b["max_v2s"], 1),
            "max_cvr_pct": round(b["max_cvr"], 1),
            "videos": b["videos"],
            "won_skus": skus_sorted,
            "recommended_cross_sku": missing_hero[0] if missing_hero else "Quay thêm 3 góc mới",
            "pitch_vi": pitch_vi,
        })

    # Promote matched TOP 20 creators in koc_zalo_crm.db to VIP priority #1 for WF31!
    promoted = 0
    if CRM_DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(CRM_DB_PATH))
            for item in out:
                if item["zalo_phone"]:
                    cur = conn.execute(
                        "UPDATE creators SET source='vip_proven_top20', tier='S', gmv_vnd=MAX(coalesce(gmv_vnd,0), ?) WHERE lower(handle)=? OR lower(nick)=?",
                        (max(20000000, int(item["gmv_vnd"])), item["handle"].lower(), item["account"].lower()),
                    )
                    promoted += cur.rowcount
            conn.commit()
            conn.close()
        except Exception:
            pass
    print(f"[WF3G VIP BINDER] Extracted TOP {len(out)} proven creators | Promoted {promoted} Zalo VIPs to #1 priority in CRM!", flush=True)
    return out


def export_excel(vips: list[dict]) -> Path:
    E_CREATOR_DIR.mkdir(parents=True, exist_ok=True)
    HUB_SHARED.mkdir(parents=True, exist_ok=True)
    xlsx = E_CREATOR_DIR / "TOP20_出单真神达人连拍跨品绑定表_latest.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TOP20出单真神达人"
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    ws.append([
        "排名", "达人昵称", "TikTok Handle", "Zalo手机", "累计出单", "GMV(₫)",
        "最高CTR%", "最高2s%", "已出视频数", "已带品", "优先跨品/连拍目标", "1对1越语话术(0额度)",
    ])
    for c in ws[1]:
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center")
    for v in vips:
        ws.append([
            v["rank"], v["account"], v["handle"], v["zalo_phone"], v["orders"], v["gmv_vnd"],
            v["max_ctr_pct"], v["max_2s_pct"], v["videos"], ", ".join(v["won_skus"]),
            v["recommended_cross_sku"], v["pitch_vi"],
        ])
    for col in ws.columns:
        mx = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(58, max(10, mx + 2))
    wb.save(xlsx)
    shutil.copy2(xlsx, HUB_SHARED / xlsx.name)
    return xlsx


def send_existing_im_pitches(vips: list[dict], max_send: int = 8, cdp_port: int = 9223, apply: bool = False) -> dict:
    """Search ONLY existing Seller IM conversations on CDP 9223 (0 weekly invite quota!) and send VIP repeat-shoot pitches."""
    from playwright.sync_api import sync_playwright

    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {"sent_accounts": {}}
    sent_map: dict = state.setdefault("sent_accounts", {})
    today_str = datetime.now(VN_TZ).strftime("%Y-%m-%d")

    targets = [
        v for v in vips
        if str(sent_map.get(v["account"]) or "")[:10] != today_str
    ][:max_send]
    if not targets:
        return {"ok": True, "sent": [], "skipped": "all_pitched_today"}

    sent_ok: list[str] = []
    not_found: list[str] = []
    im_url = "https://affiliate.tiktokglobalshop.com/connection/creator-im?shop_region=VN"
    with acquire_cdp_lock("WF3G_VIP_IM", wait_timeout_s=180, port=cdp_port):
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = next((pg for pg in ctx.pages if "creator-im" in (pg.url or "")), None)
            if page is None:
                page = ctx.new_page()
            page.goto(im_url, wait_until="domcontentloaded", timeout=35000)
            page.wait_for_timeout(4000)

            for v in targets:
                acc = v["account"]
                q_str = v["handle"] or acc
                try:
                    sb = page.locator("input[placeholder*='搜索'], input[placeholder*='Search']").first
                    if sb.count() == 0:
                        not_found.append(acc)
                        continue
                    sb.click(force=True, timeout=3000)
                    sb.fill("")
                    sb.fill(q_str[:24])
                    page.wait_for_timeout(2000)
                    # Click first existing conversation matching name
                    clicked = page.evaluate(
                        """(q) => {
                            const lo = q.toLowerCase();
                            for (const el of document.querySelectorAll('[class*="conversation"], [class*="chat-item"], [class*="session"], li, div[role="listitem"]')) {
                                const t = (el.innerText || '').trim();
                                if (t && t.length < 180 && t.toLowerCase().includes(lo.slice(0, 8)) && el.offsetParent) {
                                    el.click();
                                    return true;
                                }
                            }
                            return false;
                        }""",
                        acc,
                    )
                    if not clicked:
                        not_found.append(acc)
                        continue
                    page.wait_for_timeout(1500)
                    if not apply:
                        sent_ok.append(f"DRY:{acc}")
                        continue
                    box = page.locator("textarea, [contenteditable='true']").last
                    if box.count() == 0 or not box.is_visible():
                        not_found.append(acc)
                        continue
                    box.click(force=True)
                    box.fill(v["pitch_vi"])
                    page.wait_for_timeout(500)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(1500)
                    img_ok = False
                    safe_map: dict = state.setdefault("safe_card_sent", {})
                    if acc not in safe_map and send_tiktok_im_safe_image(page, IMG_08_TIKTOK_IM_SAFE):
                        safe_map[acc] = _now_vn()
                        img_ok = True
                    sent_ok.append(acc)
                    sent_map[acc] = _now_vn()
                    print(f"  [✅ VIP IM SENT (0 quota)] {acc} ({v['orders']} ord, CTR {v['max_ctr_pct']}% | safe_card={img_ok})", flush=True)
                except Exception as exc:
                    print(f"  [WARN VIP IM] {acc}: {exc}", flush=True)
                    not_found.append(acc)

    state["updated_at_vn"] = _now_vn()
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "sent": sent_ok, "not_found_in_existing_im": not_found}


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3G Zero-Quota TOP 20 Proven Creator VIP Binder")
    ap.add_argument("--top-n", type=int, default=20)
    ap.add_argument("--send-existing-im", action="store_true")
    ap.add_argument("--max-send", type=int, default=10)
    ap.add_argument("--cdp-port", type=int, default=9223)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    vips = build_top20_vip_list(args.top_n)
    xlsx = export_excel(vips)
    (ROOT / "config" / "wf3g_top20_vips_latest.json").write_text(
        json.dumps({"updated_at_vn": _now_vn(), "count": len(vips), "vips": vips}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    im_res = {}
    if args.send_existing_im:
        im_res = send_existing_im_pitches(vips, max_send=args.max_send, cdp_port=args.cdp_port, apply=args.apply)
    print(json.dumps({"ok": True, "vip_count": len(vips), "excel": str(xlsx), "im_result": im_res}, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
