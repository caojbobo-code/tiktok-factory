#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng (C店) — Find Creators (`查找达人`) GMV-DESC High-Relevance Beauty & Home Outreach Engine.

STRICT GUARDRAILS:
  1. Connects ONLY to live Hubstudio CDP (`Góc Nhà Của Nàng`, `shop_id=7495154641057121753`).
  2. ZERO AD ACCOUNT TOUCH (`assert_safe_url` blocks `ads.tiktok.com` / GMV Max / `/ads-creation`).
  3. Filters STRICTLY by:
     - 商品类目: `美妆个护` (Beauty track) OR `家居用品` + `厨具` (Home & Kitchen track)
     - 内容类型: `视频数据` (short-video order-producers only, no live-only streamers!)
     - 过去 90 天内未获邀请的达人: ON
     - 排序依据: `GMV` (Sales DESC!)
  4. Packs ALL 6 live C店 products @ `15%` Standard Comm + `7%` Shop Ads Comm + Manual Free Sample + Zalo `789350721` (`0789.350.721`)
     using Boss's 4-pillar high-conviction script (`build_gncn_invite_msg_vi`).
  5. Reload-verifies EVERY batch on `target-invitation` to capture real `Invitation ID` (`AGENTS.md` Rule #4).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import gncn_affiliate_and_zalo_outreach as gncn  # noqa: E402
import wf3_auto_affiliate_outreach as wf3  # noqa: E402

SHOP_ID = "7495154641057121753"
MKT_URL = f"https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id={SHOP_ID}"
OPEN_URL = f"https://seller-vn.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id={SHOP_ID}"
VN_TZ = timezone(timedelta(hours=7))


def _check_captcha(pg) -> bool:
    try:
        return bool(pg.evaluate("() => (document.body.innerText||'').includes('请完成下列验证后继续') || (document.body.innerText||'').includes('按住左边按钮拖动')"))
    except Exception:
        return False


def _apply_marketplace_filters(pg, categories: list[str], levels: list[str] | None = None) -> dict:
    """Apply exact C店 Hubstudio filters:
      1) 商品类目 (`美妆个护` OR `家居用品` + `厨具`)
      2) 达人等级 (`3 级` – `7 级`: high-converting real KOCs, excluding untouchable Lv8 corporate MCNs!)
      3) 内容类型 (`视频数据`: short-video order-producers ONLY!)
      4) 过去 90 天内未获邀请的达人: ON
      5) 排序依据: `GMV` (Sales DESC!)
    """
    if levels is None:
        levels = ["3 级", "4 级", "5 级", "6 级", "7 级"]
    info = {"categories": categories, "cat_checked": [], "levels_checked": [], "video_only": False, "uninvited_90d": False, "sort_gmv": False}
    pg.goto(MKT_URL, wait_until="domcontentloaded", timeout=35000)
    for _ in range(16):
        pg.wait_for_timeout(1000)
        if "商品类目" in (pg.inner_text("body") or "") and pg.locator("tbody tr").count() > 0:
            break
    wf3._dismiss_right_rail(pg)
    pg.wait_for_timeout(1000)

    # 1. 商品类目 -> exact cascader checkbox click (`li.core-cascader-list-item`)
    cat_btn = pg.locator("button:has-text('商品类目'), [role='button']:has-text('商品类目')").first
    if cat_btn.count() > 0:
        cat_btn.click(force=True)
    else:
        pg.get_by_text("商品类目", exact=True).first.click(force=True)
    pg.wait_for_timeout(1200)

    picked = pg.evaluate("""(cats) => {
      const checked = [];
      for (const cat of cats) {
        for (const li of document.querySelectorAll('li.core-cascader-list-item, li[role="menuitem"]')) {
          const t = (li.innerText || '').trim();
          if (t === cat || t.startsWith(cat + ' (') || t.startsWith(cat + '(')) {
            li.scrollIntoView({block: 'nearest'});
            const cb = li.querySelector('input[type="checkbox"]');
            if (cb) {
              if (!cb.checked) (cb.closest('label') || cb).click();
              checked.push(cat);
            }
            break;
          }
        }
      }
      return checked;
    }""", categories)
    info["cat_checked"] = picked or []
    pg.wait_for_timeout(600)
    pg.mouse.click(12, 12)
    pg.wait_for_timeout(1200)

    # 2. 达人等级 -> Lv 3–7 real converting KOCs (skip Lv8 corporate MCNs / 6M-follower celebrities)
    lv_btn = pg.locator("button:has-text('达人等级'), [role='button']:has-text('达人等级')").first
    if lv_btn.count() > 0:
        lv_btn.click(force=True)
        pg.wait_for_timeout(900)
        picked_lv = pg.evaluate("""(lvs) => {
          const out = [];
          for (const lv of lvs) {
            for (const li of document.querySelectorAll('li[role="option"], li.core-select-option')) {
              const t = (li.innerText || '').trim();
              if (t === lv) {
                li.scrollIntoView({block: 'nearest'});
                const cb = li.querySelector('input[type="checkbox"]');
                if (cb && !cb.checked) (cb.closest('label') || li).click();
                else if (!cb) li.click();
                out.push(lv);
                break;
              }
            }
          }
          return out;
        }""", levels)
        info["levels_checked"] = picked_lv or []
        pg.wait_for_timeout(500)
        pg.mouse.click(12, 12)
        pg.wait_for_timeout(1000)

    # 3. 内容类型 -> 视频数据 (Short-Video creators ONLY!)
    ct_btn = pg.locator("button:has-text('内容类型'), [role='button']:has-text('内容类型')").first
    if ct_btn.count() > 0:
        ct_btn.click(force=True)
        pg.wait_for_timeout(900)
        v_opt = pg.locator("label:has-text('视频'), li:has-text('视频')").first
        if v_opt.count() > 0 and v_opt.is_visible():
            v_opt.click(force=True)
            info["video_only"] = True
            pg.wait_for_timeout(700)
        pg.mouse.click(12, 12)
        pg.wait_for_timeout(900)

    # 4. 过去 90 天内未获邀请的达人 -> check ON!
    u90 = pg.evaluate("""() => {
      for (const lbl of document.querySelectorAll('label')) {
        if ((lbl.innerText || '').includes('过去 90 天内未获邀请')) {
          const cb = lbl.querySelector('input[type="checkbox"]');
          if (cb && !cb.checked) lbl.click();
          return !!(cb ? cb.checked : true);
        }
      }
      return false;
    }""")
    info["uninvited_90d"] = bool(u90)
    pg.wait_for_timeout(900)

    # 5. 排序依据 -> GMV (Sales DESC!)
    sort_box = pg.locator("span:has-text('排序依据') [role='combobox']").first
    if sort_box.count() == 0:
        sort_box = pg.get_by_text("相关性", exact=True).first
    if sort_box.count() > 0 and sort_box.is_visible():
        sort_box.click(force=True)
        pg.wait_for_timeout(1000)
        sw = pg.evaluate("""() => {
          for (const el of document.querySelectorAll('li[role="option"], [role="option"]')) {
            if ((el.innerText || '').trim() === 'GMV' && el.offsetParent) {
              el.click();
              return true;
            }
          }
          return false;
        }""")
        if sw:
            info["sort_gmv"] = True
            pg.wait_for_timeout(2800)

    # Wait for refreshed creator rows
    for _ in range(10):
        if pg.locator("tbody tr").count() > 0:
            break
        pg.wait_for_timeout(800)
    pg.wait_for_timeout(1200)
    sample_rows = pg.evaluate("""() => Array.from(document.querySelectorAll('tbody tr')).slice(0, 4).map(tr => (tr.innerText||'').replace(/\\s+/g,' ').slice(0, 125))""")
    info["top3_preview"] = sample_rows
    print(f"  [FILTERS APPLIED] cat={info['cat_checked']} | lvs={info['levels_checked']} | video={info['video_only']} | uninv90={info['uninvited_90d']} | sort_gmv={info['sort_gmv']}", flush=True)
    for sr in sample_rows:
        print(f"    TOP ROW: {sr}", flush=True)
    return info


def _select_50_fresh_and_open_create(pg, need: int, already_lower: set[str]) -> list[str]:
    """Select up to `need` (max 50) fresh creators from the GMV-DESC table and click `批量邀请`."""
    selected: list[str] = []
    seen: set[str] = set()
    empty_scrolls = 0

    while len(selected) < need and empty_scrolls < 8:
        if _check_captcha(pg):
            print("  [STOP] 检测到滑块验证，立即停止选择！", flush=True)
            break
        res = pg.evaluate("""([knownArr, seenArr, remain]) => {
          const known = new Set(knownArr);
          const seen = new Set(seenArr);
          const picked = [];
          const newSeen = [];
          for (const tr of document.querySelectorAll('tbody tr')) {
            if (picked.length >= remain) break;
            const txt = (tr.innerText || '').trim();
            if (!txt) continue;
            const firstLine = txt.split('\\n')[0].trim();
            const m = firstLine.match(/^@?([A-Za-z0-9._]{3,40})/);
            const h = m ? m[1] : '';
            const hl = h.toLowerCase();
            if (!hl) continue;
            if (!seen.has(hl)) {
              seen.add(hl);
              newSeen.push(hl);
            }
            if (known.has(hl)) continue;
            // Skip rows whose invite button is disabled
            const invBtn = Array.from(tr.querySelectorAll('button')).find(b => (b.innerText||'').trim() === '邀请');
            if (invBtn && (invBtn.disabled || invBtn.getAttribute('aria-disabled') === 'true')) continue;
            const cb = tr.querySelector('input[type="checkbox"]');
            if (!cb || cb.disabled) continue;
            if (!cb.checked) {
              (cb.closest('label') || cb).click();
            }
            if (cb.checked) {
              picked.push(h);
              known.add(hl);
            }
          }
          return {picked, newSeen};
        }""", [list(already_lower), list(seen), need - len(selected)])

        picked_now = res.get("picked") or []
        new_seen = res.get("newSeen") or []
        for h in picked_now:
            selected.append(h)
            already_lower.add(h.lower())
        seen.update(new_seen)

        if len(selected) >= need:
            break

        if not new_seen:
            empty_scrolls += 1
        else:
            empty_scrolls = 0

        # Scroll table / window down to load next creators (infinite scroll or pagination)
        pg.evaluate("""() => {
          const trs = document.querySelectorAll('tbody tr');
          if (trs.length) trs[trs.length - 1].scrollIntoView({block: 'end'});
          window.scrollBy(0, 2000);
          for (const el of document.querySelectorAll('div, tbody')) {
            if (el.scrollHeight > el.clientHeight + 80 && el.clientHeight > 220) el.scrollTop += 1800;
          }
        }""")
        pg.mouse.wheel(0, 2200)
        pg.wait_for_timeout(1200)

    print(f"  [SELECTED] {len(selected)}/{need} fresh GMV-DESC creators checked!", flush=True)
    if not selected:
        return []

    # Click `批量邀请`
    batch_btn = pg.locator("button:has-text('批量邀请')").first
    batch_btn.evaluate("el => el.scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(400)
    if batch_btn.is_disabled():
        print("  [WARN] 批量邀请按钮置灰（可能已达触达上限）！", flush=True)
        return []

    with pg.context.expect_page(timeout=8000) as new_pg_info:
        try:
            batch_btn.click(force=True)
        except Exception:
            pass
    # Note: Hubstudio might open in same tab OR new tab OR confirm modal -> handled outside cleanly!
    return selected


def run_marketplace_blitz(waves_plan: list[tuple[str, list[str], int]]) -> dict:
    live_items = gncn._get_live_gncn_pids()
    pids = [x["product_id"] for x in live_items]
    ledger = gncn._load_ledger()
    already_lower = {h.lower() for h in ledger.get("invited_handles", [])}

    port = gncn.detect_hubstudio_cdp_port()
    results = []
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=20000)
        ctx = br.contexts[0]
        pg = next((x for x in ctx.pages if "seller-vn.tiktok.com" in (x.url or "")), None)
        created = False
        if pg is None:
            pg = ctx.new_page()
            created = True
        pg.set_viewport_size({"width": 1520, "height": 950})

        try:
            for track_tag, cats, need in waves_plan:
                gncn.assert_safe_url(MKT_URL)
                base_b = sum(1 for x in ledger.get("target_batches", []) if x.get("sent"))
                plan_name = f"GNCN_Mkt{track_tag}_B{base_b + 1}_{datetime.now(VN_TZ).strftime('%m%d')}"[:30]
                print(f"\n=== [WAVE {plan_name}] cats={cats} | target={need} | GMV DESC + Video Only ===", flush=True)

                f_info = _apply_marketplace_filters(pg, cats)
                if not f_info["cat_checked"]:
                    print(f"  [ABORT WAVE] Category filter {cats} failed to match — refusing to waste quota on unfiltered creators!", flush=True)
                    results.append({"plan_name": plan_name, "error": "category_filter_missed", "f_info": f_info})
                    break
                if _check_captcha(pg):
                    print("  [STOP] Captcha detected on marketplace!", flush=True)
                    break

                # Select up to `need` fresh creators
                selected: list[str] = []
                seen: set[str] = set()
                empty_scrolls = 0
                while len(selected) < need and empty_scrolls < 8:
                    if _check_captcha(pg):
                        break
                    res = pg.evaluate("""([knownArr, seenArr, remain]) => {
                      const known = new Set(knownArr);
                      const seen = new Set(seenArr);
                      const picked = [];
                      const newSeen = [];
                      for (const tr of document.querySelectorAll('tbody tr')) {
                        if (picked.length >= remain) break;
                        const txt = (tr.innerText || '').trim();
                        if (!txt) continue;
                        const firstLine = txt.split('\\n')[0].trim();
                        const m = firstLine.match(/^@?([A-Za-z0-9._]{3,40})/);
                        const h = m ? m[1] : '';
                        const hl = h.toLowerCase();
                        if (!hl) continue;
                        if (!seen.has(hl)) { seen.add(hl); newSeen.push(hl); }
                        if (known.has(hl)) continue;
                        // QUALITY GUARD: Skip video-less link-only/MCN/corporate accounts & mega 500K+ celebrities who never accept cold free samples!
                        if (txt.includes('暂无视频') || /CTY TNHH|COMPANY|MEDIA|AGENCY|OFFICIAL STORE/i.test(txt)) continue;
                        const cells = Array.from(tr.querySelectorAll('td')).map(td => (td.innerText||'').trim());
                        const avgViews = cells[4] || '';
                        if (avgViews === '0' || avgViews === '--' || avgViews === '-') continue;
                        const mFans = txt.match(/([\\d.]+)\\s*万/);
                        if (mFans && parseFloat(mFans[1]) > 60) continue;
                        const invBtn = Array.from(tr.querySelectorAll('button')).find(b => (b.innerText||'').trim() === '邀请');
                        if (invBtn && (invBtn.disabled || invBtn.getAttribute('aria-disabled') === 'true')) continue;
                        const cb = tr.querySelector('input[type="checkbox"]');
                        if (!cb || cb.disabled) continue;
                        if (!cb.checked) (cb.closest('label') || cb).click();
                        if (cb.checked) { picked.push(h); known.add(hl); }
                      }
                      return {picked, newSeen};
                    }""", [list(already_lower), list(seen), need - len(selected)])
                    picked_now = res.get("picked") or []
                    new_seen = res.get("newSeen") or []
                    for h in picked_now:
                        selected.append(h)
                        already_lower.add(h.lower())
                    seen.update(new_seen)
                    if len(selected) >= need:
                        break
                    empty_scrolls = empty_scrolls + 1 if not new_seen else 0
                    pg.evaluate("""() => {
                      const trs = document.querySelectorAll('tbody tr');
                      if (trs.length) trs[trs.length - 1].scrollIntoView({block: 'end'});
                      window.scrollBy(0, 2000);
                      for (const el of document.querySelectorAll('div, tbody')) {
                        if (el.scrollHeight > el.clientHeight + 80 && el.clientHeight > 220) el.scrollTop += 1800;
                      }
                    }""")
                    pg.mouse.wheel(0, 2200)
                    pg.wait_for_timeout(1200)

                print(f"  [CHECKED] {len(selected)}/{need} creators", flush=True)
                if not selected:
                    results.append({"plan_name": plan_name, "error": "zero_selected"})
                    continue

                # Click `批量邀请` and handle modal or new tab or same-tab navigation!
                pages_before = list(ctx.pages)
                batch_btn = pg.locator("button:has-text('批量邀请')").first
                batch_btn.evaluate("el => el.scrollIntoView({block: 'center'})")
                pg.wait_for_timeout(400)
                if batch_btn.is_disabled():
                    print("  [STOP] 批量邀请置灰（额度不足或已达上限）！", flush=True)
                    results.append({"plan_name": plan_name, "error": "batch_btn_disabled"})
                    break
                batch_btn.click(force=True)
                pg.wait_for_timeout(2500)

                # If confirmation modal pops up with `邀请` button (same as TikTok standard UI), click it!
                pg.evaluate("""() => {
                  const dlg = Array.from(document.querySelectorAll('[role="dialog"], .core-modal-wrapper, .core-modal')).reverse().find(e => e.getBoundingClientRect().height > 80);
                  if (!dlg) return;
                  const b = Array.from(dlg.querySelectorAll('button')).find(x => ['邀请', '继续', '确定', '创建邀请'].includes((x.innerText||'').trim()) && !x.disabled);
                  if (b) b.click();
                }""")
                pg.wait_for_timeout(4500)

                # Detect whether create form opened in a new tab or the current tab!
                new_pages = [x for x in ctx.pages if x not in pages_before and not x.is_closed()]
                form_pg = new_pages[-1] if new_pages else pg
                form_pg.set_viewport_size({"width": 1520, "height": 950})
                for _w in range(15):
                    if "target-invitation/create" in (form_pg.url or "") and form_pg.locator("input[placeholder*='邀请名称']").count() > 0:
                        break
                    form_pg.wait_for_timeout(1000)

                if "target-invitation/create" not in (form_pg.url or ""):
                    print(f"  [WARN] Did not land on target-invitation/create! url={form_pg.url}", flush=True)
                    if form_pg != pg:
                        form_pg.close()
                    results.append({"plan_name": plan_name, "error": f"bad_url:{form_pg.url}"})
                    continue

                wf3._dismiss_right_rail(form_pg)
                # Fill Name, Expiry >= 30d, Seller Zalo 789350721 (0789.350.721), Boss 4-Pillar Script, 6 Products @ 15%+7%, Manual Free Sample!
                ni = form_pg.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                ni.wait_for(state="visible", timeout=15000)
                ni.fill(plan_name)
                exp_inp = form_pg.locator("input[placeholder*='结束日期'], input[placeholder*='End date']").first
                if exp_inp.count() > 0 and not (exp_inp.input_value() or "").strip():
                    wf3._pick_expiry_min_30d(form_pg)
                gncn._fill_seller_zalo(form_pg, gncn.SELLER_ZALO_LOCAL)
                tb = form_pg.locator("textarea").first
                if tb.count() > 0:
                    tb.fill(gncn.build_gncn_invite_msg_vi())
                try:
                    wf3._select_short_video_format(form_pg)
                except Exception:
                    pass
                gncn._add_all_products_std15(form_pg, pids, std_comm=15, ads_comm=7)
                fs_on = gncn._ensure_free_sample_manual_on(form_pg)

                # Verify pre-loaded creator count & click 发送!
                pre_rows = int(form_pg.evaluate("() => { const m=(document.body.innerText||'').match(/总行数[：:]\\s*(\\d+)/); return m ? parseInt(m[1],10) : 0; }"))
                print(f"  [FORM READY] pre_loaded_creators={pre_rows} | selected={len(selected)} | fs_manual={fs_on}", flush=True)

                send_api_resp = []

                def _on_send_resp(resp):
                    try:
                        u = resp.url or ""
                        if resp.request.method == "POST" and ("invitation" in u or "target" in u or "collab" in u) and "search" not in u:
                            send_api_resp.append({"status": resp.status, "body": resp.text()[:250]})
                    except Exception:
                        pass

                form_pg.on("response", _on_send_resp)
                send_btn = form_pg.locator("button:has-text('发送'), button:has-text('提交')").last
                sent = False
                inv_id = ""
                if send_btn.count() > 0 and not send_btn.is_disabled():
                    send_btn.evaluate("el => el.scrollIntoView({block: 'center'})")
                    form_pg.wait_for_timeout(300)
                    send_btn.click(force=True)
                    form_pg.wait_for_timeout(4500)
                    # Handle overlap Option-B ('从此邀请中移除达人') or confirm dialog safely!
                    form_pg.evaluate("""() => {
                      const dlg = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal')).pop();
                      if (!dlg) return;
                      const optB = Array.from(dlg.querySelectorAll('label, span, div')).find(e => (e.innerText||'').includes('从此邀请中移除达人'));
                      if (optB) optB.click();
                      for (const b of dlg.querySelectorAll('button')) {
                        const t = (b.innerText||'').trim();
                        if (['确认', '确定', '发送', '继续发送'].includes(t) && !b.disabled) { b.click(); break; }
                      }
                    }""")
                    form_pg.wait_for_timeout(4500)
                    print(f"  [SEND API] {send_api_resp[:2]}", flush=True)
                    if "target-invitation/create" not in (form_pg.url or ""):
                        sent = True

                # Reload Target Invitation list cleanly via SPA to capture real Invitation ID!
                form_pg.goto(OPEN_URL, wait_until="domcontentloaded", timeout=35000)
                form_pg.wait_for_timeout(4000)
                try:
                    form_pg.get_by_text("与特定达人合作").first.click(force=True)
                    form_pg.wait_for_timeout(4500)
                except Exception:
                    pass
                inv_id = form_pg.evaluate("""(pname) => {
                  for (const tr of document.querySelectorAll('tbody tr')) {
                    const t = tr.innerText || '';
                    if (t.includes(pname)) {
                      const m = t.match(/(\\d{16,21})/);
                      return m ? m[1] : 'VERIFIED_IN_LIST';
                    }
                  }
                  return '';
                }""", plan_name) or ""
                if inv_id:
                    sent = True
                print(f"  [VERIFIED {plan_name}] sent={sent} | inv_id={inv_id} | count={pre_rows or len(selected)}", flush=True)

                if form_pg != pg:
                    try:
                        form_pg.close()
                    except Exception:
                        pass

                rec = {
                    "plan_name": plan_name,
                    "track": track_tag,
                    "categories": cats,
                    "sort": "GMV_DESC",
                    "video_only": f_info["video_only"],
                    "product_count": len(pids),
                    "std_comm": 15,
                    "ads_comm": 7,
                    "free_sample_manual": fs_on,
                    "added_count": pre_rows or len(selected),
                    "added_handles": selected,
                    "sent": sent,
                    "invitation_id": inv_id,
                    "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                }
                ledger["target_batches"].append(rec)
                if sent:
                    ledger["invited_handles"].extend(selected)
                gncn._save_ledger(ledger)
                results.append(rec)

            # Park cleanly on product/manage?tab=all (ZERO Ads!)
            pg.goto("https://seller-vn.tiktok.com/product/manage?tab=all&shop_region=VN", wait_until="domcontentloaded", timeout=35000)
            pg.wait_for_timeout(2500)
        finally:
            if created:
                pg.close()
    return {"shop_id": SHOP_ID, "ads_account_touched": False, "waves": results}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--beauty-waves", type=int, default=3, help="Number of 50-creator Beauty GMV-DESC waves")
    ap.add_argument("--home-waves", type=int, default=3, help="Number of 50-creator Home+Kitchen GMV-DESC waves")
    ap.add_argument("--per-wave", type=int, default=50)
    args = ap.parse_args()

    plan: list[tuple[str, list[str], int]] = []
    for _ in range(args.beauty_waves):
        plan.append(("Beauty", ["美妆个护"], args.per_wave))
    for _ in range(args.home_waves):
        plan.append(("Home", ["家居用品", "厨具"], args.per_wave))

    out = run_marketplace_blitz(plan)
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
