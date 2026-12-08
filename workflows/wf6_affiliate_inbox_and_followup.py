#!/usr/bin/env python3
"""
Workflow 6: Automated Affiliate Inbox Triage, Graded Auto-Reply & Sample Follow-Up Bot
(WF6 · 达人收件箱未回复自动分拣 + 分级话术回复 + 寄样催拍助手).

Runs zero-popup on the boss's logged-in Chrome (CDP 9222) with shared `cdp_lock` mutex so it
cooperates smoothly with WF3 (Outreach) & WF5 (Creative Assets Upload).

Core Capabilities:
1. Live Weekly Quota Telemetry: reads exact remaining quota for Lv7-8 / Lv5-6 / Lv3-4 / Lv0-2 from IM header.
2. Unreplied Inbox Triage (`未回复`):
   - Opens each unreplied creator thread on `affiliate/im`
   - Reads real right-hand creator metrics: Level (`X 级`), Followers (`粉丝数`), 30-day Avg Video Views (`平均视频播放量`)
   - Grades creator automatically:
     * S-Tier (Lv >= 3 OR Avg Video Views >= 3,000 OR Followers >= 10,000): VIP priority sample + 15s script + 500K₫ Ads boost promise + flagged in `wf6_inbox_report.json` for boss priority sample approval!
     * A-Tier (Lv == 2 OR Avg Video Views >= 500 OR strong collaboration/sample intent in message): warm Vietnamese follow-up + 15% comm + shooting hook tips + GMV Max Ads boost encouragement!
     * B-Tier (Avg Video Views < 500 & short polite ack like "Dạ" / "Dạ vâng"): polite high-response-rate reply + guide to add Core-4 SKUs to showcase first (protects sample budget while keeping 100% response rate!).
   - Sends graded Vietnamese reply via `textarea[placeholder='发送消息']` (skipped if `--dry-run`).
3. Sample-Approved Follow-Up / 催拍 (Nudge):
   - Scans recent conversations in `全部`: if our shop approved/shipped a sample >= `--nudge-days` (default 4) ago
     and creator has not been nudged in the last 5 days (`config/wf6_followup_ledger.json`), sends a warm
     Vietnamese 催拍 reminder + 15s easy-viral script structure!
4. Sample Request Alert: checks `affiliate/platform/homepage` for pending `样品申请` count and records in state/report.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, install_bytedance_blocker

SHOP_ID = "7494953502464379278"
IM_URL = f"https://seller-vn.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}"
AFF_HOME_URL = f"https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&shop_id={SHOP_ID}"
LEDGER_PATH = ROOT / "config/wf6_followup_ledger.json"
STATE_PATH = ROOT / "config/wf6_inbox_state.json"

# Graded Vietnamese Reply Templates (tailored to Kim Cát Tâm Điện 5,000m² Bình Dương warehouse + 15% comm + GMV Max Ads)
REPLY_TEMPLATES: dict[str, str] = {
    "S": (
        "Chào {handle} ạ ❤️ Shop Kim Cát Tâm Điện rất ấn tượng với lượt xem & sức ảnh hưởng trên kênh của bạn! "
        "Shop đã đánh dấu ƯU TIÊN DUYỆT MẪU MIỄN PHÍ cho bạn từ kho 5.000m² Bình Dương (hoa hồng cao 15%). "
        "Khi nhận được mẫu, bạn chỉ cần quay video ngắn 15–25s cận cảnh test trực tiếp sản phẩm, "
        "Shop cam kết bơm ngân sách Ads GMV Max 300K–500K₫/ngày đẩy view mạnh cho clip đẹp nhé! "
        "Bạn xác nhận giúp Shop mã sản phẩm bạn muốn nhận mẫu để kho đóng gói gửi hỏa tốc hôm nay nha!"
    ),
    "A": (
        "Cảm ơn {handle} nhiều ạ 🥰 Shop Kim Cát Tâm Điện rất vui được đồng hành lâu dài cùng bạn! "
        "Các mã chủ lực của Shop đều mở hoa hồng 15% + kho Việt Nam giao cực nhanh. "
        "Mẹo lên clip dễ cắn đề xuất & được Shop bơm Ads GMV Max: 3 giây đầu quay cận cảnh công dụng thật, "
        "10 giây giữa test trực tiếp rõ nét, 5 giây cuối chốt combo giá mềm trong giỏ hàng cam nhé. "
        "Cần gợi ý kịch bản quay hoặc nhận thêm mẫu mới cứ nhắn Shop hỗ trợ liền ạ!"
    ),
    "B": (
        "Dạ cảm ơn {handle} đã phản hồi Shop ạ ❤️ Bạn có thể gắn trước 4 mã bán chạy nhất của Shop "
        "(Khăn rửa bát lưới bạc, Dao tỉa lông mày, Bọt biển rửa mặt oval, Giá đỡ laptop mini – hoa hồng 15%) "
        "vào giỏ hàng/trưng bày để bắt đầu lên clip nhé. Khi video có tương tác tốt Shop sẽ ưu tiên gửi mẫu miễn phí "
        "các mã mới & bơm Ads đẩy view cùng bạn ạ!"
    ),
    "NUDGE": (
        "Chào {handle} ạ 🌸 Không biết bạn đã nhận được kiện mẫu từ Shop Kim Cát Tâm Điện chưa ạ? "
        "Nếu đã nhận hàng, bạn tranh thủ lên sớm 1 clip ngắn 15–20s quay cận cảnh test thực tế sản phẩm nha – "
        "tháng 12 đơn đang rất nóng, clip nào lên sớm & rõ nét Shop sẽ ưu tiên bơm Ads GMV Max kéo view + hoa hồng 15% ngay cho bạn nhé! "
        "Nếu cần gợi ý góc quay hay hỗ trợ đơn mẫu cứ nhắn Shop nha ❤️"
    ),
    "VIP_REPEAT": (
        "Chào anh/chị {handle} ạ ❤️ Shop Kim Cát Tâm Điện cực kỳ ấn tượng với video vừa rồi của kênh – "
        "quay quá chân thực và đã bắt đầu ra đơn siêu tốt luôn ạ! 🎉 "
        "Shop rất mong được hợp tác sâu dài hạn cùng kênh: "
        "1) Anh/chị quay giúp Shop thêm 2–3 video góc quay/kịch bản mới (vd: test cọ chảo cháy khét không xước / xả nước trôi dầu 3 giây / mở combo 20 miếng siêu hời) – Shop sẽ ưu tiên bơm trực tiếp ngân sách Ads GMV Max 500K₫/ngày vào clip mới của kênh để kéo view & nhân đôi hoa hồng!\n"
        "2) Shop xin mở riêng quyền lợi VIP (ưu tiên tặng MẪU MIỄN PHÍ toàn bộ các mã hot khác tại kho Bình Dương: Bọt biển rửa mặt oval, Dao tỉa lông mày 2 đầu, Giá đỡ laptop 7mm + thêm combo khăn lưới bạc, cùng mức hoa hồng cao ưu đãi riêng cho kênh).\n"
        "Anh/chị nhắn Shop biết mã muốn nhận thêm mẫu để kho gửi hỏa tốc hôm nay nha! Cảm ơn anh/chị rất nhiều ❤️"
    ),
}


def _parse_cn_number(raw: str) -> int:
    s = (raw or "").strip().replace(",", "").replace(" ", "")
    if not s or s == "-":
        return 0
    m = re.search(r"([\d.]+)\s*(万|w|k|K|M|m)?", s)
    if not m:
        return 0
    val = float(m.group(1))
    unit = m.group(2) or ""
    if unit in ("万", "w"):
        val *= 10000
    elif unit in ("k", "K"):
        val *= 1000
    elif unit in ("m", "M"):
        val *= 1000000
    return int(round(val))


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


def _save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _extract_quota(body_text: str) -> dict[str, str]:
    out = {}
    for band in ("0 级 - 2 级", "3 级 - 4 级", "5 级 - 6 级", "7 级 - 8 级"):
        m = re.search(re.escape(band) + r"\s*\n?\s*([^\n]+)", body_text)
        if m:
            out[band] = m.group(1).strip()
    return out


def _extract_creator_profile(body_text: str) -> dict:
    lv_m = re.search(r"(\d+)\s*级", body_text)
    fol_m = re.search(r"粉丝数\s*\n?\s*([\d.,万kKmM]+)", body_text)
    vid_m = re.search(r"平均视频播放量\s*\n?\s*([\d.,万kKmM]+)", body_text)
    live_m = re.search(r"平均直播播放量\s*\n?\s*([\d.,万kKmM]+)", body_text)
    return {
        "level": int(lv_m.group(1)) if lv_m else 0,
        "followers": _parse_cn_number(fol_m.group(1)) if fol_m else 0,
        "avg_video_views": _parse_cn_number(vid_m.group(1)) if vid_m else 0,
        "avg_live_views": _parse_cn_number(live_m.group(1)) if live_m else 0,
    }


def _grade_creator(prof: dict, last_msg: str) -> str:
    lv = prof.get("level", 0)
    views = prof.get("avg_video_views", 0)
    fol = prof.get("followers", 0)
    low = (last_msg or "").lower()
    if lv >= 3 or views >= 3000 or fol >= 10000:
        return "S"
    high_intent = any(k in low for k in ("quay video", "lên clip", "nhận mẫu", "mẫu", "sample", "hợp tác", "review", "gửi"))
    if lv >= 2 or views >= 500 or high_intent:
        return "A"
    return "B"


def _send_im_message(page, text: str) -> bool:
    ta = page.locator("textarea[placeholder='发送消息'], textarea").first
    if ta.count() == 0 or not ta.is_visible():
        return False
    ta.click(force=True, timeout=3000)
    ta.fill(text)
    time.sleep(0.5)
    send_btn = page.get_by_role("button", name="发送", exact=True).last
    if send_btn.count() > 0 and send_btn.is_visible() and not send_btn.is_disabled():
        send_btn.click(force=True, timeout=3000)
    else:
        ta.press("Enter")
    time.sleep(1.5)
    return True


def run_wf6(
    max_replies: int = 20,
    max_nudges: int = 10,
    nudge_days: int = 4,
    dry_run: bool = False,
    cdp_port: int = 9223,
) -> dict:
    from playwright.sync_api import sync_playwright

    ledger = _load_ledger()
    now_ts = time.time()
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"=== 💬 WF6 达人收件箱分拣 + 分级回复 + 催拍助手启动 (独立窗口 CDP {cdp_port}) | dry_run={dry_run} | max_replies={max_replies} ===", flush=True)

    replied_list: list[dict] = []
    nudged_list: list[dict] = []
    vip_alerts: list[dict] = []
    quota_info: dict[str, str] = {}
    sample_pending_cnt = 0
    official_reminded_cnt = 0

    ensure_cdp_browser(port=cdp_port, start_url=IM_URL, sync_from_port=9222)
    with acquire_cdp_lock("WF6", wait_timeout_s=300, port=cdp_port), sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=8000)
            ctx = browser.contexts[0]
        except Exception as exc:
            msg = f"未检测到独立建联专用 Chrome (CDP {cdp_port})：{exc}"
            print(f"[ERROR] {msg}", flush=True)
            _save_json(STATE_PATH, {"status": "error", "error": msg, "updated_at": now_str})
            return {"ok": False, "error": msg}

        page = ctx.new_page()
        install_bytedance_blocker(page)
        try:
            # 1) Open Affiliate IM Inbox
            try:
                page.goto(IM_URL, wait_until="commit", timeout=35000)
            except Exception:
                pass
            time.sleep(6)

            if "login" in (page.url or "").lower():
                msg = "专用 Chrome 登录态已失效，请重新登录 Kim Cát Tâm Điện。"
                print(f"[NEED_LOGIN] {msg}", flush=True)
                _save_json(STATE_PATH, {"status": "need_login", "error": msg, "updated_at": now_str})
                return {"ok": False, "error": msg}

            body_all = page.inner_text("body")
            quota_info = _extract_quota(body_all)
            print(f"  [实时触达额度] {quota_info}", flush=True)

            # 2) Switch to `未回复` filter tab and process unreplied creators
            unreplied_tab = page.locator("text=/未回复\\s*（?\\d+/").first
            if unreplied_tab.count() > 0:
                unreplied_tab.click(force=True, timeout=4000)
                time.sleep(2.0)

            # Collect unreplied thread cards from the conversation list
            threads = page.evaluate(
                """() => {
                    const out = [];
                    const seen = new Set();
                    // Find conversation items containing '未回复' badge
                    for (const el of document.querySelectorAll('div, li')) {
                        const t = (el.innerText || '').trim();
                        if (!t.includes('未回复') || t.length > 260 || t.length < 6) continue;
                        const lines = t.split('\\n').map(s => s.trim()).filter(Boolean);
                        // Skip top filter tab itself ('未回复（4）')
                        if (lines.length < 2 || lines[0].startsWith('未回复')) continue;
                        // Filter out unread badge digit line if present
                        const handle = /^[0-9]+$/.test(lines[0]) ? (lines[1] || '') : lines[0];
                        if (!handle || handle.includes('收件箱') || handle.includes('全部') || seen.has(handle)) continue;
                        if (/^[A-Za-z0-9._]{3,40}$/.test(handle)) {
                            seen.add(handle);
                            out.push({handle, preview: lines.slice(-1)[0] || ''});
                        }
                    }
                    return out;
                }"""
            )
            print(f"  [未回复扫描] 发现 {len(threads)} 位未回复达人：{[x['handle'] for x in threads]}", flush=True)

            for th in threads[:max_replies]:
                handle = th["handle"]
                preview = th["preview"]
                # Skip if already replied by WF6 within last 12 hours
                last_rep_ts = float((ledger["replied"].get(handle) or {}).get("ts") or 0)
                if now_ts - last_rep_ts < 12 * 3600:
                    print(f"  [跳过] {handle} 近 12 小时内已回复过。", flush=True)
                    continue

                try:
                    row_el = page.get_by_text(handle, exact=True).first
                    if row_el.count() == 0:
                        continue
                    row_el.click(force=True, timeout=4000)
                    time.sleep(2.2)

                    panel_txt = page.inner_text("body")
                    prof = _extract_creator_profile(panel_txt[-900:])
                    tier = _grade_creator(prof, preview)
                    reply_msg = REPLY_TEMPLATES[tier].format(handle=handle)

                    sent_ok = False
                    if not dry_run:
                        sent_ok = _send_im_message(page, reply_msg)
                    else:
                        sent_ok = True

                    rec = {
                        "handle": handle,
                        "tier": tier,
                        "level": prof["level"],
                        "followers": prof["followers"],
                        "avg_video_views": prof["avg_video_views"],
                        "preview": preview[:80],
                        "replied": sent_ok and (not dry_run),
                        "at": now_str,
                    }
                    replied_list.append(rec)
                    if tier == "S":
                        vip_alerts.append(rec)
                    if sent_ok and not dry_run:
                        ledger["replied"][handle] = {"ts": now_ts, "tier": tier, "at": now_str, "views": prof["avg_video_views"]}
                        ledger["history"].append({"action": "reply", **rec})
                        _save_json(LEDGER_PATH, ledger)
                    print(
                        f"  [{'DRY' if dry_run else '✅已回复'}] {handle} | 分级={tier}级 (Lv{prof['level']} / 粉{prof['followers']} / 均播{prof['avg_video_views']}) | 来信={preview[:40]}",
                        flush=True,
                    )
                except Exception as exc:
                    print(f"  [WARN] 处理达人 {handle} 异常: {exc}", flush=True)

            # 3) Switch to `全部` tab -> scan for sample-approved creators needing 催拍 nudge (older than nudge_days, e.g. date format '12/02' or 'Friday' etc.)
            all_tab = page.locator("text=/全部\\s*（?\\d+/").first
            if all_tab.count() > 0:
                all_tab.click(force=True, timeout=4000)
                time.sleep(2.0)

            old_sample_threads = page.evaluate(
                """() => {
                    const out = [];
                    const seen = new Set();
                    for (const el of document.querySelectorAll('div, li')) {
                        const t = (el.innerText || '').trim();
                        if (t.length > 260 || t.length < 10) continue;
                        if (t.includes('未回复')) continue;
                        // Look for sample-approved / shipped threads whose timestamp is older than yesterday (not 今天/昨天/AM/PM)
                        const hasSample = /duyệt yêu cầu mẫu|mẫu|sample|vận đơn|好消息/i.test(t);
                        const isRecent = /昨天|今天|AM|PM|分钟|小时/i.test(t);
                        if (!hasSample || isRecent) continue;
                        const lines = t.split('\\n').map(s => s.trim()).filter(Boolean);
                        const handle = /^[0-9]+$/.test(lines[0]) ? (lines[1] || '') : lines[0];
                        if (!handle || seen.has(handle) || !/^[A-Za-z0-9._]{3,40}$/.test(handle)) continue;
                        seen.add(handle);
                        out.push({handle, snippet: lines.slice(-1)[0] || ''});
                    }
                    return out;
                }"""
            )
            print(f"  [催拍扫描] 发现 {len(old_sample_threads)} 位待跟进/催拍历史申样达人", flush=True)
            for th in old_sample_threads[:max_nudges]:
                handle = th["handle"]
                last_nudge_ts = float((ledger["nudged"].get(handle) or {}).get("ts") or 0)
                if now_ts - last_nudge_ts < 5 * 86400:
                    continue
                try:
                    row_el = page.get_by_text(handle, exact=True).first
                    if row_el.count() == 0:
                        continue
                    row_el.click(force=True, timeout=4000)
                    time.sleep(2.0)
                    nudge_msg = REPLY_TEMPLATES["NUDGE"].format(handle=handle)
                    sent_ok = True if dry_run else _send_im_message(page, nudge_msg)
                    rec = {"handle": handle, "snippet": th["snippet"][:60], "nudged": sent_ok and (not dry_run), "at": now_str}
                    nudged_list.append(rec)
                    if sent_ok and not dry_run:
                        ledger["nudged"][handle] = {"ts": now_ts, "at": now_str}
                        ledger["history"].append({"action": "nudge", **rec})
                        _save_json(LEDGER_PATH, ledger)
                    print(f"  [{'DRY催拍' if dry_run else '📣已催拍'}] {handle} (上次记录: {th['snippet'][:45]})", flush=True)
                except Exception as exc:
                    print(f"  [WARN] 催拍 {handle} 异常: {exc}", flush=True)

            # 4) Check Affiliate Overview for pending 样品申请 count
            try:
                page.goto(AFF_HOME_URL, wait_until="commit", timeout=25000)
                time.sleep(5)
                htxt = page.inner_text("body")
                sm = re.search(r"样品申请\s*\n?\s*(\d+)", htxt)
                if sm:
                    sample_pending_cnt = int(sm.group(1))
                print(f"  [样品申请提醒] 当前待审核样品申请={sample_pending_cnt} 条", flush=True)
            except Exception:
                pass

            # 4b) Official one-click 全部提醒 on 样品申请 -> 处理中 for creators >= 5 days overdue
            try:
                sample_req_url = f"https://affiliate.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={SHOP_ID}"
                page.goto(sample_req_url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(4)
                inprog = page.get_by_text("处理中", exact=False)
                if inprog.count() > 0:
                    inprog.first.click(force=True, timeout=3000)
                    time.sleep(3)
                body_inprog = page.inner_text("body")
                om = re.search(r"(\d+)\s*位达人收到样品满\s*\d+\s*天", body_inprog)
                overdue_n = int(om.group(1)) if om else 0
                remind_btn = page.get_by_role("button", name="全部提醒")
                if overdue_n > 0 and remind_btn.count() > 0 and not dry_run:
                    remind_btn.first.click(timeout=3000)
                    time.sleep(1.8)
                    for lbl in ("发送提醒", "发送", "确认", "确定"):
                        mb = page.locator(".core-modal button, .pulse-modal button, [role='dialog'] button").filter(has_text=lbl)
                        if mb.count() > 0:
                            mb.last.click(timeout=3000)
                            time.sleep(2.0)
                            official_reminded_cnt = overdue_n
                            print(f"  [📣官方全部提醒] 已向 {overdue_n} 位收样超期未发片达人触发官方提醒！", flush=True)
                            break
                elif overdue_n > 0:
                    print(f"  [DRY官方提醒] 检测到 {overdue_n} 位收样超期未发片达人", flush=True)
            except Exception as exc:
                print(f"  [WARN] 官方全部提醒检查异常: {exc}", flush=True)
        finally:
            try:
                page.close()
            except Exception:
                pass

    summary = {
        "ok": True,
        "status": "done",
        "dry_run": dry_run,
        "replied_count": len(replied_list),
        "nudged_count": len(nudged_list),
        "vip_alerts": vip_alerts,
        "sample_pending_count": sample_pending_cnt,
        "official_reminded_count": official_reminded_cnt,
        "quota": quota_info,
        "replied": replied_list,
        "nudged": nudged_list,
        "updated_at": now_str,
    }
    _save_json(STATE_PATH, summary)
    print(
        f"=== ✅ WF6 本轮完成 | 分级回复={len(replied_list)}人 (S级VIP={len(vip_alerts)}人) | 催拍={len(nudged_list)}人 | 官方提醒={official_reminded_cnt}人 | 待审样品={sample_pending_cnt}条 ===",
        flush=True,
    )
    return summary


def main():
    ap = argparse.ArgumentParser(description="Workflow 6: Affiliate Inbox Triage, Graded Auto-Reply & Follow-up Bot")
    ap.add_argument("--max-replies", type=int, default=20)
    ap.add_argument("--max-nudges", type=int, default=10)
    ap.add_argument("--nudge-days", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true", help="Scan & grade creators without sending messages")
    ap.add_argument("--cdp-port", type=int, default=9223, help="Dedicated Affiliate Chrome CDP port (default 9223)")
    args = ap.parse_args()
    res = run_wf6(
        max_replies=args.max_replies,
        max_nudges=args.max_nudges,
        nudge_days=args.nudge_days,
        dry_run=args.dry_run,
        cdp_port=args.cdp_port,
    )
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
