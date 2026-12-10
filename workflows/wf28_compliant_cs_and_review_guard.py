#!/usr/bin/env python3
"""
WF28: 100% Compliant Buyer Customer Service (<2h Response Guard) & Negative Review Unconditional After-Sales Guard.

STRICT COMPLIANCE BOUNDARIES:
  - ONLY responds to genuine incoming customer messages in Seller Center Chat (`seller-vn.tiktok.com/chat/inbox/current`).
  - NEVER creates/uses fake accounts or sends synthetic pings to inflate metrics.
  - NEVER conditions refunds/replacements on deleting or changing a buyer's review, and NEVER asks buyers to delete or alter ratings.
  - Provides genuine Vietnamese customer service (shipping time, product usage, unconditional after-sales support) and
    posts courteous, compliant public seller replies under 1-3 star reviews inviting buyers to contact Seller CS for
    unconditional replacement/refund assistance.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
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
REVIEWS_URL = "https://seller-vn.tiktok.com/product/rating?shop_region=VN"
CHAT_URL = "https://seller-vn.tiktok.com/chat/inbox/current?shop_region=VN"
LEDGER_PATH = ROOT / "config" / "wf28_cs_review_ledger.json"
REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "WF28_合规客服与差评售后日报_latest.md"
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("replied_reviews", {})
            d.setdefault("replied_chats", {})
            d.setdefault("negative_reviews_seen", {})
            d.setdefault("history", [])
            return d
        except Exception:
            pass
    return {"replied_reviews": {}, "replied_chats": {}, "negative_reviews_seen": {}, "history": []}


def _save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _build_compliant_public_review_reply(order_id: str, text: str, prod_title: str) -> str:
    """Draft a strictly compliant, courteous Vietnamese public reply (<=280 chars for TikTok's 300-char box) offering unconditional after-sales support."""
    tl = (text or "").lower()
    if "1 lớp" in tl or "2 lớp" in tl or "mỏng" in tl:
        return (
            "Shop Kim Cát Tâm Điện chân thành xin lỗi anh/chị vì trải nghiệm chưa trọn vẹn ạ! "
            "Anh/chị vui lòng nhắn tin trực tiếp mục Chat của Shop kèm mã đơn để CSKH kiểm tra lô hàng "
            "và hỗ trợ đổi mới hoặc hoàn tiền 100% ngay nhé. Cảm ơn anh/chị đã góp ý!"
        )
    if "thiếu" in tl or "gãy" in tl or "hỏng" in tl or "vỡ" in tl or "sai" in tl or "khác mẫu" in tl or "12cm" in tl:
        return (
            "Shop Kim Cát Tâm Điện thành thật xin lỗi anh/chị vì sự cố giao nhầm mẫu và phản hồi chậm ạ! "
            "Anh/chị vui lòng nhắn tin trực tiếp vào Chat của Shop kèm mã đơn để đội ngũ CSKH mới hỗ trợ "
            "đổi đúng mẫu hoặc hoàn tiền 100% ngay lập tức nhé ạ!"
        )
    return (
        "Shop Kim Cát Tâm Điện chân thành xin lỗi vì sản phẩm chưa làm anh/chị hài lòng ạ! "
        "Anh/chị vui lòng nhắn tin trực tiếp cho Shop kèm mã đơn để CSKH kiểm tra và hỗ trợ đổi mới "
        "hoặc hoàn tiền đầy đủ ngay cho mình nhé. Cảm ơn anh/chị đã góp ý!"
    )


def _build_compliant_buyer_chat_reply(buyer_msg: str) -> str:
    """Draft a helpful, natural Vietnamese response to genuine incoming buyer inquiries."""
    tl = (buyer_msg or "").lower()
    if any(k in tl for k in ("bao lâu", "ship", "giao", "khi nào", "nhận được", "ở đâu")):
        return (
            "Dạ chào anh/chị ạ! Hàng của Shop Kim Cát Tâm Điện có sẵn tại kho Bình Dương, "
            "đơn đặt trước 16h sẽ được bàn giao vận chuyển ngay trong ngày (nội thành HCM/miền Nam khoảng 1–2 ngày, "
            "các tỉnh khác khoảng 2–4 ngày ạ). Anh/chị cần kiểm tra chi tiết mã đơn nào cứ gửi Shop kiểm tra ngay nhé!"
        )
    if any(k in tl for k in ("hoàn", "đổi", "trả", "lỗi", "thiếu", "sai", "hỏng", "1 lớp", "2 lớp")):
        return (
            "Dạ Shop Kim Cát Tâm Điện rất xin lỗi vì sự bất tiện này ạ! "
            "Anh/chị vui lòng gửi giúp Shop mã đơn hàng + ảnh sản phẩm thực tế nhận được nhé, "
            "Shop sẽ kiểm tra và hỗ trợ đổi mới / gửi bù hoặc hoàn tiền đầy đủ ngay cho anh/chị ạ!"
        )
    if any(k in tl for k in ("giá", "combo", "miếng", "bao nhiêu", "freeship")):
        return (
            "Dạ chào anh/chị ạ! Các sản phẩm của Shop đang có sẵn kho Bình Dương và hỗ trợ freeship theo mã sàn. "
            "Riêng khăn lưới bạc rửa chén hiện combo 20 miếng 34K (chỉ 1.7K/miếng) và 50 miếng 65K là tiết kiệm nhất ạ. "
            "Anh/chị cần tư vấn thêm mã nào cứ nhắn Shop hỗ trợ ngay nhé!"
        )
    return (
        "Dạ chào anh/chị ạ! Cảm ơn anh/chị đã nhắn tin cho Shop Kim Cát Tâm Điện ❤️ "
        "Anh/chị đang cần tư vấn về sản phẩm, cách sử dụng hay kiểm tra đơn hàng nào cứ nhắn chi tiết giúp Shop, "
        "Shop sẽ hỗ trợ ngay lập tức ạ!"
    )


def _scan_and_handle_negative_reviews(page, ledger: dict, ts_vn: str, apply_replies: bool) -> dict:
    """Scan 1-3 star reviews on Seller Center Product Ratings and optionally post compliant public replies."""
    page.goto(REVIEWS_URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(5500)

    body_top = page.evaluate("() => (document.body.innerText || '').slice(0, 2200)")
    m_tot = re.search(r"TikTok Shop 评价数\s*(\d+)", body_top)
    m_neg = re.search(r"差评\s*(\d+)", body_top)
    m_rate = re.search(r"商责差评率\s*([\d.]+%)", body_top)
    stats = {
        "total_reviews": int(m_tot.group(1)) if m_tot else 0,
        "negative_count": int(m_neg.group(1)) if m_neg else 0,
        "seller_fault_neg_rate": m_rate.group(1) if m_rate else "",
    }
    print(f"  [评价体检] 总评={stats['total_reviews']} | 差评={stats['negative_count']} | 商责差评率={stats['seller_fault_neg_rate']}", flush=True)

    # Filter to negative reviews cleanly via "去回复" under 差评 (auto-selects 1★ + 2★ + 未回复!)
    clicked_filter = False
    try:
        go_btn = page.get_by_text("去回复", exact=False).first
        if go_btn.count() > 0 and go_btn.is_visible():
            go_btn.click(force=True, timeout=3000)
            page.wait_for_timeout(3200)
            clicked_filter = True
        page.mouse.wheel(0, 700)
        page.wait_for_timeout(1200)
    except Exception as exc:
        print(f"  [WARN] 切差评筛选异常: {exc}", flush=True)

    # Extract visible review cards by anchoring on each teal "回复" button (x > 1050) and walking up to its review card
    neg_rows = page.evaluate(r"""() => {
        const out = [];
        const seenOids = new Set();
        for (const el of document.querySelectorAll('a, button, span, div')) {
            if (el.children.length > 0) continue;
            const t = (el.innerText || '').trim();
            if (t !== '回复') continue;
            const rb = el.getBoundingClientRect();
            if (rb.x < 1000 || rb.y < 300 || rb.width < 10 || rb.height < 10) continue;
            let card = el.parentElement;
            for (let up = 0; up < 8 && card; up++) {
                const ct = (card.innerText || '').trim();
                if (ct.includes('订单 ID') && ct.length < 1200) break;
                card = card.parentElement;
            }
            if (!card) continue;
            const txt = (card.innerText || '').trim();
            if (!txt.includes('订单 ID')) continue;
            const mOrd = txt.match(/订单\s*ID[:：]?\s*(\d+)/);
            const oid = mOrd ? mOrd[1] : '';
            if (oid && seenOids.has(oid)) continue;
            if (oid) seenOids.add(oid);
            const mPid = txt.match(/商品\s*ID[:：]?\s*(\d+)/);
            const mUser = txt.match(/@([^\s\n]+)/);
            out.push({
                order_id: oid,
                product_id: mPid ? mPid[1] : '',
                user: mUser ? '@' + mUser[1] : '',
                has_zero_reply: txt.includes('0条回复'),
                raw_text: txt.slice(0, 600),
                reply_xy: {x: rb.x + rb.width / 2, y: rb.y + rb.height / 2},
            });
        }
        return out;
    }""")

    # If filter didn't narrow (or returned all 21), only keep rows when clicked_filter succeeded!
    found_neg = neg_rows if clicked_filter else []
    replied_now: list[dict] = []
    for row in found_neg:
        oid = row["order_id"] or f"anon_{abs(hash(row['raw_text']))}"
        # Extract review body line (usually line right after date like "December 7, 2026")
        lines = [ln.strip() for ln in row["raw_text"].splitlines() if ln.strip()]
        review_body = lines[1] if len(lines) >= 2 else row["raw_text"][:140]
        ledger["negative_reviews_seen"][oid] = {
            "order_id": oid,
            "product_id": row["product_id"],
            "user": row["user"],
            "review_body": review_body,
            "has_zero_reply": row["has_zero_reply"],
            "seen_at": ts_vn,
        }
        print(f"  [差评详情] 订单={oid} | 用户={row['user']} | 未回复={row['has_zero_reply']} | 内容={review_body[:120]}", flush=True)

        if apply_replies and row["has_zero_reply"] and oid not in ledger["replied_reviews"]:
            reply_txt = _build_compliant_public_review_reply(oid, review_body, row["raw_text"])
            try:
                before_pages = len(page.context.pages)
                # Click the exact "回复" link/button inside the card matching this order_id!
                clicked_dom = page.evaluate(
                    """(targetOid) => {
                        for (const el of document.querySelectorAll('a, button, span, div')) {
                            if (el.children.length > 1) continue;
                            if ((el.innerText || '').trim() !== '回复') continue;
                            let card = el.parentElement;
                            for (let up = 0; up < 8 && card; up++) {
                                if ((card.innerText || '').includes(targetOid)) {
                                    el.scrollIntoView({block: 'center'});
                                    el.click();
                                    return true;
                                }
                                card = card.parentElement;
                            }
                        }
                        return false;
                    }""",
                    oid,
                )
                if not clicked_dom and row["reply_xy"]:
                    page.mouse.click(row["reply_xy"]["x"], row["reply_xy"]["y"])
                page.wait_for_timeout(2400)
                tp = page.context.pages[-1] if len(page.context.pages) > before_pages else page
                if tp is not page:
                    tp.wait_for_timeout(2500)
                tp.screenshot(path=str(ROOT / "config" / "_wf28_reply_modal.png"))
                ta = tp.locator("textarea[placeholder*='请详细说明'], textarea[placeholder*='说明'], [role='dialog'] textarea, textarea:visible").first
                if ta.count() > 0 and ta.is_visible():
                    ta.click(timeout=3000)
                    ta.fill(reply_txt[:295])
                    tp.wait_for_timeout(500)
                    sub = tp.locator("button").filter(has_text=re.compile(r"^提交$")).last
                    if sub.count() > 0 and sub.is_visible() and sub.is_enabled():
                        sub.click(timeout=3000)
                        tp.wait_for_timeout(2400)
                        ledger["replied_reviews"][oid] = {"at": ts_vn, "reply": reply_txt[:295], "user": row["user"]}
                        ledger["history"].append({"action": "compliant_public_review_reply", "order_id": oid, "at": ts_vn})
                        _save_json(LEDGER_PATH, ledger)
                        replied_now.append({"order_id": oid, "user": row["user"], "review_body": review_body, "reply": reply_txt[:295]})
                        print(f"  [✅ 已发合规公开售后回复] 订单={oid} ({row['user']})", flush=True)
                    else:
                        print(f"  [WARN] 未找到可点击的提交按钮 (oid={oid})", flush=True)
                else:
                    print(f"  [WARN] 点击回复后未检测到可见 textarea (oid={oid}, pages={len(page.context.pages)}, url={tp.url})", flush=True)
                if tp is not page:
                    try:
                        tp.close()
                    except Exception:
                        pass
            except Exception as exc:
                print(f"  [WARN] 公开回复订单 {oid} 异常: {exc}", flush=True)
                try:
                    page.keyboard.press("Escape")
                except Exception:
                    pass

    return {
        "stats": stats,
        "filter_clicked": clicked_filter,
        "negative_reviews": [ledger["negative_reviews_seen"][r["order_id"]] for r in found_neg if r["order_id"] in ledger["negative_reviews_seen"]],
        "replied_reviews_count": len(replied_now),
        "replied_reviews": replied_now,
    }


def _scan_and_reply_buyer_chats(page, ledger: dict, ts_vn: str, apply_replies: bool, max_chats: int = 10) -> dict:
    """Check genuine incoming buyer messages in Seller Center Chat and reply promptly (<2h SLA)."""
    page.goto(CHAT_URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(5500)

    # Click "未回复" filter tab if present
    try:
        unrep = page.get_by_text("未回复", exact=True).first
        if unrep.count() > 0 and unrep.is_visible():
            unrep.click(force=True, timeout=2500)
            page.wait_for_timeout(2200)
    except Exception:
        pass

    body = page.evaluate("() => (document.body.innerText || '').slice(0, 2500)")
    is_empty = ("Nothing here at the moment" in body) or ("暂无" in body) or ("没有" in body and "会话" in body)
    print(f"  [真实买家收件箱巡检] 未回复列表为空={is_empty}", flush=True)
    replied_chats: list[dict] = []

    if not is_empty:
        # Find conversation rows in the left sidebar (x in 140..460, y > 160)
        conv_items = page.evaluate("""() => {
            const out = [];
            for (const el of document.querySelectorAll('div, li')) {
                const r = el.getBoundingClientRect();
                const t = (el.innerText || '').trim();
                if (r.x >= 120 && r.x <= 460 && r.y >= 160 && r.y <= 880 && r.width >= 160 && r.width <= 380 && r.height >= 48 && r.height <= 115 && t.length >= 4 && t.length <= 220) {
                    if (!t.includes('收件箱') && !t.includes('未回复') && !t.includes('未分配') && !t.includes('已过期')) {
                        out.push({x: r.x + r.width / 2, y: r.y + r.height / 2, txt: t.replace(/\\s+/g, ' ')});
                    }
                }
            }
            // Deduplicate by Y bucket (40px)
            const dedup = [];
            for (const item of out) {
                if (!dedup.some(d => Math.abs(d.y - item.y) < 40)) dedup.push(item);
            }
            return dedup.slice(0, 12);
        }""")
        for ci in conv_items[:max_chats]:
            key = ci["txt"][:60]
            if not apply_replies:
                replied_chats.append({"preview": key, "dry_run": True})
                continue
            try:
                page.mouse.click(ci["x"], ci["y"])
                page.wait_for_timeout(2200)
                box = page.locator("textarea[placeholder*='消息'], textarea[placeholder*='Enter'], textarea").last
                if box.count() > 0 and box.is_visible() and not box.is_disabled():
                    reply_txt = _build_compliant_buyer_chat_reply(ci["txt"])
                    box.click(timeout=3000)
                    box.fill(reply_txt)
                    page.wait_for_timeout(400)
                    send_btn = page.locator("button").filter(has_text=re.compile(r"^(发送|Send)$")).last
                    if send_btn.count() > 0 and send_btn.is_visible() and send_btn.is_enabled():
                        send_btn.click(timeout=3000)
                    else:
                        box.press("Enter")
                    page.wait_for_timeout(1400)
                    ledger["replied_chats"][key] = {"at": ts_vn, "reply": reply_txt}
                    ledger["history"].append({"action": "compliant_buyer_cs_reply", "preview": key, "at": ts_vn})
                    _save_json(LEDGER_PATH, ledger)
                    replied_chats.append({"preview": key, "reply": reply_txt})
                    print(f"  [✅ 真实买家消息已合规秒回] {key[:50]}", flush=True)
            except Exception as exc:
                print(f"  [WARN] 回复买家会话异常: {exc}", flush=True)

    return {"inbox_empty": is_empty, "replied_chats_count": len(replied_chats), "replied_chats": replied_chats}


def run_wf28(apply_replies: bool = False, cdp_port: int = 9222) -> dict:
    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    print(f"=== 🛡️ WF28 合规买家客服 (<2h) + 差评无条件售后巡检 | apply={apply_replies} | {ts_vn} ===", flush=True)
    ledger = _load_ledger()

    with acquire_cdp_lock("WF28_CS_REVIEW", wait_timeout_s=180, port=cdp_port):
        if cdp_port == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1520, "height": 940})
            try:
                rev_res = _scan_and_handle_negative_reviews(page, ledger, ts_vn, apply_replies=apply_replies)
                chat_res = _scan_and_reply_buyer_chats(page, ledger, ts_vn, apply_replies=apply_replies)
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    _save_json(LEDGER_PATH, ledger)
    summary = {"ok": True, "ts_vn": ts_vn, "apply": apply_replies, "reviews": rev_res, "chats": chat_res}

    # Write Markdown report
    lines = [
        f"# 🛡️ WF28 合规买家客服与差评售后日报 ({ts_vn})",
        f"- **评价概况**：总评 `{rev_res['stats']['total_reviews']}` ｜ 差评 `{rev_res['stats']['negative_count']}` ｜ 商责差评率 `{rev_res['stats']['seller_fault_neg_rate']}`",
        f"- **本轮公开合规售后回复**：`{rev_res['replied_reviews_count']}` 条",
        f"- **真实买家未回复收件箱**：`{'清空无积压 ✅' if chat_res['inbox_empty'] else '已处理 ' + str(chat_res['replied_chats_count']) + ' 条'}`",
        "",
        "## 差评明细与售后跟进",
    ]
    for r in rev_res["negative_reviews"]:
        lines.append(f"- 订单 `{r['order_id']}` ({r['user']}) ｜ 内容：`{r['review_body']}`")
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(
        f"=== ✅ WF28 完成 | 差评={rev_res['stats']['negative_count']} | 公开售后回复={rev_res['replied_reviews_count']} | 真实买家客服回复={chat_res['replied_chats_count']} ===",
        flush=True,
    )
    return summary


def main():
    ap = argparse.ArgumentParser(description="WF28 Compliant Buyer CS & Unconditional After-Sales Review Guard")
    ap.add_argument("--apply", action="store_true", help="Actually send compliant public review replies and real buyer chat replies")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    run_wf28(apply_replies=args.apply, cdp_port=args.cdp_port)


if __name__ == "__main__":
    main()
