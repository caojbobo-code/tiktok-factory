#!/usr/bin/env python3
"""
WF6B: VIP Converting Creator 18% Exclusive Repeat-Video Invitation Bot
(出单爆款达人 VIP 专属高佣复拍邀约助手，如 Quyền Gia Dụng 68 / @quyengiadung2000).

Uses Find Creators exact search + DOM `.click()` on the creator's `邀请` button (immune to
`<aside id="workbench-right-rail">` Seller Assistant overlay!) to create a VIP Exclusive
Targeted Invitation with 18% commission, free samples, +35d expiry, Short Video format,
and personalized Vietnamese VIP repeat-video script (automatically delivered into the creator's
TikTok Affiliate IM inbox!).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser
import wf3_auto_affiliate_outreach as wf3

VIP_LEDGER = ROOT / "config/vip_creators.json"
CORE4_PIDS = ["1738679748299097486", "1738967422904927630", "1738703397814371726", "1738967337902704014"]

VIP_MSG_TEMPLATE = (
    "Chào anh/chị {name} ạ ❤️ Shop Kim Cát Tâm Điện (kho 5.000m² Bình Dương) rất ấn tượng với video ra đơn vừa rồi của kênh!\n"
    "🌟 Shop mở riêng GÓI VIP cho kênh:\n"
    "• Hoa hồng VIP {comm}% (ưu đãi riêng cao hơn mặt bằng chung) + Tặng MẪU MIỄN PHÍ hỏa tốc 24h cả 4 mã chủ lực "
    "(Khăn lưới bạc dày dặn, Dao tỉa lông mày 2 đầu, Bọt biển rửa mặt oval, Giá đỡ laptop 7mm).\n"
    "• Rất mong anh/chị quay thêm 2–3 video góc quay mới (test chảo cháy không xước / xả nước trôi dầu 3s / mở combo 20 miếng) — "
    "Shop cam kết bơm thẳng ngân sách Ads GMV Max 500.000₫/ngày vào clip mới của kênh để nhân đôi đơn & hoa hồng!"
)


def send_vip_invitation(
    creator_name: str,
    handle: str,
    commission_pct: int = 18,
    product_ids: list[str] | None = None,
    cdp_port: int = 9222,
    proof_dir: Path | None = None,
) -> dict:
    from playwright.sync_api import sync_playwright

    pids = product_ids or CORE4_PIDS
    proof_dir = proof_dir or (ROOT / "config/logs")
    proof_dir.mkdir(parents=True, exist_ok=True)
    vip_msg = VIP_MSG_TEMPLATE.format(name=creator_name, comm=commission_pct)
    plan_name = f"VIP{commission_pct}_{handle[:14]}_{time.strftime('%m%d')}"

    print(f"=== 🌟 WF6B VIP 达人专属复拍邀约 | {creator_name} (@{handle}) | 佣金={commission_pct}% | CDP={cdp_port} ===", flush=True)
    ensure_cdp_browser(port=cdp_port, sync_from_port=9222)

    res = {
        "creator": creator_name,
        "handle": handle,
        "plan_name": plan_name,
        "commission_pct": commission_pct,
        "invitation_id": "",
        "sent": False,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    with acquire_cdp_lock("WF6B_VIP", wait_timeout_s=120, port=cdp_port), sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=10000)
        ctx = br.contexts[0]
        pg = ctx.new_page()
        target_pg = None
        try:
            pg.set_viewport_size({"width": 1440, "height": 920})
            try:
                pg.goto(wf3.FIND_CREATORS_URL, wait_until="commit", timeout=25000)
            except Exception:
                pass
            time.sleep(6)
            # Hide Seller Assistant right-rail if open so clicks & screenshots are unobstructed
            pg.evaluate("() => { const a = document.getElementById('workbench-right-rail'); if (a) a.style.display = 'none'; }")

            inp = pg.locator("input[placeholder*='搜索'], input[placeholder*='姓名']").first
            inp.wait_for(state="visible", timeout=15000)
            inp.click()
            inp.fill(handle)
            inp.press("Enter")
            time.sleep(5)
            pg.keyboard.press("Escape")
            time.sleep(1)

            row = pg.locator("tr").filter(has_text=handle).first
            inv_btn = row.locator("button:has-text('邀请')").first
            inv_btn.wait_for(state="attached", timeout=10000)
            inv_btn.evaluate("el => el.click()")
            time.sleep(2.0)

            # Handle '创建新邀请' modal cleanly (identical to WF3 SOP v4.0!)
            modal = pg.locator("[role='dialog'], .arco-modal, body > div").last
            create_tab = modal.get_by_text("创建新邀请", exact=True)
            if create_tab.count() > 0:
                create_tab.click(timeout=5000)
                time.sleep(0.8)
            modal_inv = modal.get_by_role("button", name="邀请", exact=True)
            if modal_inv.count() > 0:
                modal_inv.click(timeout=6000)
            pg.wait_for_url("**/target-invitation/create**", timeout=20000)
            time.sleep(2.5)
            target_pg = pg
            target_pg.evaluate("() => { const a = document.getElementById('workbench-right-rail'); if (a) a.style.display = 'none'; }")
            print(f"  [VIP Plan URL] {target_pg.url}", flush=True)

            name_inp = target_pg.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
            name_inp.wait_for(state="visible", timeout=15000)
            name_inp.fill(plan_name)
            exp_val = wf3._pick_expiry_min_30d(target_pg)
            msg_box = target_pg.locator("textarea").first
            if msg_box.count() > 0:
                msg_box.fill(vip_msg)
            fmt_val = wf3._select_short_video_format(target_pg)

            added_pids = []
            for pid in pids:
                try:
                    wf3._add_single_product_and_commission(target_pg, pid, commission_pct)
                    added_pids.append(pid)
                except Exception as exc:
                    print(f"  [add pid {pid} note] {exc}", flush=True)

            target_pg.screenshot(path=str(proof_dir / f"vip_{handle}_pre_send.png"))
            send_btn = target_pg.get_by_role("button", name="发送", exact=True).last
            send_btn.wait_for(state="attached", timeout=10000)
            resp_data = None
            try:
                with target_pg.expect_response(
                    lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                    timeout=20000,
                ) as ri:
                    send_btn.evaluate("el => el.click()")
                resp_data = ri.value.json()
            except Exception:
                time.sleep(3)

            # For a 1-creator VIP upgrade (15% -> 18%), if TikTok asks overlap resolution for THIS creator ONLY,
            # select Option A (replace/upgrade this single VIP creator's invitation to 18%) or Option B if upgrading not needed.
            if target_pg.locator("text=解决重叠问题").count() > 0:
                target_pg.screenshot(path=str(proof_dir / f"vip_{handle}_overlap.png"))
                opt_a = target_pg.locator("label").filter(has_text="替换").first
                if opt_a.count() == 0:
                    opt_a = target_pg.locator("label").first
                opt_a.evaluate("el => el.click()")
                go_btn = target_pg.locator("button:has-text('去解决'), button:has-text('确认'), button:has-text('确定')").last
                if go_btn.count() > 0:
                    go_btn.evaluate("el => el.click()")
                    time.sleep(2.5)
                if "target-invitation/create" in (target_pg.url or ""):
                    try:
                        with target_pg.expect_response(
                            lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                            timeout=20000,
                        ) as ri2:
                            send_btn.evaluate("el => el.click()")
                        resp_data = ri2.value.json()
                    except Exception:
                        time.sleep(3)

            time.sleep(3)
            target_pg.screenshot(path=str(proof_dir / f"vip_{handle}_post_send.png"))
            inv_id = ""
            if isinstance(resp_data, dict):
                inv_id = str(
                    ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                    or (resp_data.get("data") or {}).get("invitation_group_id")
                    or ""
                )
            res["invitation_id"] = inv_id or ("nav_confirmed" if "target-invitation/create" not in (target_pg.url or "") else "")
            res["expiry"] = exp_val
            res["format"] = fmt_val
            res["products"] = added_pids
            res["sent"] = bool(res["invitation_id"])
            print(f"  {'✅ VIP 18% 复拍邀约已发送！' if res['sent'] else '⚠️ 待检查截图'} ID={res['invitation_id']} | URL={target_pg.url}", flush=True)
        finally:
            try:
                if target_pg is not None and target_pg is not pg:
                    target_pg.close()
                pg.close()
            except Exception:
                pass

    ledger = {"vips": []}
    if VIP_LEDGER.exists():
        try:
            ledger = json.loads(VIP_LEDGER.read_text(encoding="utf-8"))
        except Exception:
            pass
    ledger.setdefault("vips", []).append(res)
    VIP_LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--creator", required=True)
    ap.add_argument("--handle", required=True)
    ap.add_argument("--commission", type=int, default=18)
    ap.add_argument("--products", default="1738679748299097486", help="Comma-separated product IDs (default single hero SKU)")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--proof-dir", default="")
    args = ap.parse_args()
    send_vip_invitation(
        creator_name=args.creator,
        handle=args.handle,
        commission_pct=args.commission,
        product_ids=[x.strip() for x in args.products.split(",") if x.strip()],
        cdp_port=args.cdp_port,
        proof_dir=Path(args.proof_dir) if args.proof_dir else None,
    )


if __name__ == "__main__":
    main()
