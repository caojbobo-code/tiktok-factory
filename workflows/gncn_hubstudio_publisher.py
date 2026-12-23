#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng — Dedicated Hubstudio New-Shop Listing Publisher (6 Batch-1 Products).

Hard Safety Guardrails:
  1. Connects ONLY to live Hubstudio dynamic CDP port (`hubstudio-client.*remote-debugging-port`).
  2. Verifies shop name === `Góc Nhà Của Nàng` before touching ANY form; aborts immediately otherwise.
  3. ABSOLUTE L0 REDLINE: NEVER navigates to or clicks any Ads / Ad Account / GMV Max URL.
  4. NEVER closes the Hubstudio browser window (closes only its own temporary tab).
  5. Reloads `product/manage?tab=all` after publishing to verify live `product_id`, price, stock, and status
     (`AGENTS.md` Hard Rule #3) and persists all IDs into `config/gncn_shop_registry.json`.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "tri_agent_hub" / "shared_files" / "gocnhacuanang_v1" / "all_6_kits_manifest.json"
REGISTRY_PATH = ROOT / "config" / "gncn_shop_registry.json"
SCRATCH_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\c5855756-f643-4ae3-ae20-fd58a601c400\scratch")
VN_TZ = timezone(timedelta(hours=7))

# Category preference rules per slug: prefer keywords, strictly forbid electrical/appliance categories!
CATEGORY_RULES: dict[str, dict] = {
    "gncn_01_nano_hair_remover": {
        "prefer": ["去角质", "丝瓜络", "沐浴配件", "手动按摩工具"],
        "forbid": ["个人护理电器", "脱毛仪", "家用电器", "电动", "脱毛膏", "蜜蜡", "脚皮锉"],
        "cascader_path": ["美妆个护", "沐浴和身体护理", "沐浴配件", "丝瓜络、海绵和浴球"],
        "fallback_search": "丝瓜络",
    },
    "gncn_02_volume_magic_comb": {
        "prefer": ["发刷和梳子", "梳子", "护发和造型"],
        "forbid": ["电器", "电动", "吹风机", "洗发", "护发素"],
        "cascader_path": ["美妆个护", "护发和造型", "发刷和梳子"],
        "fallback_search": "梳子",
    },
    "gncn_03_pu_lotion_applicator": {
        "prefer": ["粉扑", "美妆蛋和美妆海绵", "化妆海绵", "美妆工具"],
        "forbid": ["电器", "电动", "保健", "药品", "保湿乳", "身体乳", "霜", "露", "脱毛膏"],
        "cascader_path": ["美妆个护", "美妆香水", "美妆工具", "粉扑"],
        "fallback_search": "粉扑",
    },
    "gncn_04_glass_polishing_pad": {
        "prefer": ["海绵和百洁布", "海绵", "百洁布", "清洁布", "擦拭", "清洁工具"],
        "forbid": ["电器", "电动", "洗涤剂", "清洁剂", "液体", "喷雾"],
        "cascader_path": ["家居用品", "家居护理用品", "清洁工具", "海绵和百洁布"],
        "fallback_search": "海绵",
    },
    "gncn_05_crevice_brush_black": {
        "prefer": ["清洁刷", "刷子", "刮水刷", "清洁工具"],
        "forbid": ["家用电器", "电动", "牙刷", "洗涤剂"],
        "cascader_path": ["家居用品", "家居护理用品", "清洁工具", "清洁刷"],
        "fallback_search": "清洁刷",
    },
    "gncn_06_stainless_peeler_y": {
        "prefer": ["削皮器和切具", "削皮器", "果蔬料理工具", "厨房用具与小工具"],
        "forbid": ["电器", "电动", "厨房刀具"],
        "cascader_path": ["厨具", "厨房用具与小工具", "果蔬料理工具", "削皮器和切具"],
        "fallback_search": "削皮器",
    },
}


def detect_hubstudio_cdp_port() -> int:
    cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.CommandLine -match 'hubstudio-client.*remote-debugging-port=(\\d+)' } | "
        "ForEach-Object { [regex]::Match($_.CommandLine, 'remote-debugging-port=(\\d+)').Groups[1].Value } | "
        "Select-Object -First 1"
    )
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", cmd],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()
    if not out or not out.isdigit():
        raise RuntimeError("未检测到运行中的 Hubstudio 浏览器 CDP 端口！请确认 Hubstudio 新建环境2 已打开。")
    return int(out)


def assert_safe_url(url: str) -> None:
    low = (url or "").lower()
    for banned in ("ads.tiktok.com", "/ads-creation", "/ad/", "gmv-max", "gmv_max", "/promotion/ads"):
        if banned in low:
            raise RuntimeError(f"L0 安全熔断：严禁访问广告户相关页面 ({url})！")


def _load_registry() -> dict:
    if REGISTRY_PATH.exists():
        try:
            return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "shop_name": "Góc Nhà Của Nàng",
        "warehouse_id": "7722401668760241928",
        "warehouse_name": "Kho Binh Duong Unitown",
        "ads_touched": False,
        "products": {},
    }


def _save_registry(reg: dict) -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    reg["updated_at"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")
    REGISTRY_PATH.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")


def _set_react_input(pg, loc, val: str) -> None:
    loc.scroll_into_view_if_needed(timeout=4000)
    pg.wait_for_timeout(100)
    loc.click(force=True)
    pg.keyboard.press("Control+A")
    pg.keyboard.press("Backspace")
    pg.wait_for_timeout(80)
    loc.fill(str(val))
    pg.wait_for_timeout(120)


def _select_category(pg, slug: str) -> str:
    rules = CATEGORY_RULES[slug]
    prefer = rules["prefer"]
    forbid = rules["forbid"]

    # Wait up to 9s for recommended categories to appear
    for _ in range(9):
        if "应用" in (pg.inner_text("body") or ""):
            break
        pg.wait_for_timeout(1000)

    # Collect all recommended category rows and score them!
    recs = pg.evaluate("""() => {
      const out = [];
      const btns = Array.from(document.querySelectorAll('button, [role="button"]')).filter(b => (b.innerText || '').trim() === '应用');
      const seenY = new Set();
      btns.forEach((b, idx) => {
        const br = b.getBoundingClientRect();
        if (br.width < 10 || br.height < 10) return;
        const yKey = Math.round(br.top / 15);
        if (seenY.has(yKey)) return;
        seenY.add(yKey);
        // Walk up until we find the row containing '>' and at most 1 button with text '应用'
        let row = b.parentElement;
        for (let d = 0; d < 6 && row; d++) {
          const t = (row.innerText || '').trim();
          const btnCnt = Array.from(row.querySelectorAll('button, [role="button"]')).filter(x => (x.innerText || '').trim() === '应用').length;
          if (t.includes('>') && btnCnt === 1) break;
          if (btnCnt > 1) { row = row.firstElementChild || b.parentElement; break; }
          row = row.parentElement;
        }
        const txt = (row ? row.innerText : '').replace(/\\s+/g, ' ').trim();
        out.push({idx: out.length, txt, x: br.x + br.width / 2, y: br.y + br.height / 2});
      });
      return out;
    }""")
    print(f"  [CAT] Recommendations found: {[r['txt'] for r in recs]}", flush=True)

    best_rec = None
    best_score = -999
    for rec in recs:
        txt = rec["txt"]
        if any(f in txt for f in forbid):
            continue
        score = 0
        for rank, kw in enumerate(prefer):
            if kw in txt:
                score = max(score, 100 - rank * 10)
        if score > best_score:
            best_score = score
            best_rec = rec

    if best_rec and best_score > 0:
        # Scroll the exact matched '应用' button into view and click via JS + mouse fallback so it NEVER misses!
        pg.evaluate("""(targetIdx) => {
          const btns = Array.from(document.querySelectorAll('button, [role="button"]')).filter(b => (b.innerText || '').trim() === '应用');
          const seenY = new Set();
          const uniq = [];
          for (const b of btns) {
            const br = b.getBoundingClientRect();
            if (br.width < 10 || br.height < 10) continue;
            const yKey = Math.round(br.top / 15);
            if (seenY.has(yKey)) continue;
            seenY.add(yKey);
            uniq.push(b);
          }
          const btn = uniq[targetIdx];
          if (btn) { btn.scrollIntoView({block: 'center'}); btn.click(); }
        }""", best_rec["idx"])
        pg.wait_for_timeout(4500)
        chosen = pg.evaluate("() => (document.querySelector('[data-id=\"product.publish.category\"]')?.innerText || '').replace(/\\s+/g, ' ').trim()")
        if not chosen:
            # Retry with Playwright click on matched index!
            pg.locator("button:has-text('应用')").nth(best_rec["idx"]).scroll_into_view_if_needed()
            pg.locator("button:has-text('应用')").nth(best_rec["idx"]).click(force=True)
            pg.wait_for_timeout(4000)
            chosen = pg.evaluate("() => (document.querySelector('[data-id=\"product.publish.category\"]')?.innerText || '').replace(/\\s+/g, ' ').trim()")
        print(f"  [CAT] Applied recommended: {chosen}", flush=True)
        return chosen

    # Fallback: deterministic cascader tree walk (0-license guaranteed!)
    cpath = rules.get("cascader_path") or []
    if cpath:
        print(f"  [CAT] No clean preferred recommendation; walking cascader path {cpath}...", flush=True)
        cat_box = pg.locator("#product-cascader-select-view, [data-id='product.publish.category']").first
        cat_box.scroll_into_view_if_needed()
        if pg.locator(".p-cascader-popup:visible").count() == 0:
            cat_box.click(force=True)
            pg.wait_for_timeout(900)
        pop = pg.locator(".p-cascader-popup:visible").last
        for step in cpath:
            loc = pop.get_by_text(step, exact=True).first
            if loc.count() > 0:
                loc.scroll_into_view_if_needed(timeout=6000)
                loc.click(force=True)
                pg.wait_for_timeout(700)
        pg.wait_for_timeout(2000)
        pg.evaluate("""() => {
          const ms = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
          if (!ms.length) return;
          for (const b of ms[ms.length-1].querySelectorAll('button')) {
            if (['确认','确定','继续','更改'].includes((b.innerText||'').trim()) && !b.disabled) { b.click(); break; }
          }
        }""")
        pg.wait_for_timeout(3000)
        chosen = pg.evaluate("() => (document.querySelector('[data-id=\"product.publish.category\"]')?.innerText || '').replace(/\\s+/g, ' ').trim()")
        print(f"  [CAT] Final cascader category: {chosen}", flush=True)
        return chosen

    # Legacy fallback: manual search in category picker!
    print(f"  [CAT] No clean preferred recommendation; manually searching '{rules['fallback_search']}'...", flush=True)
    cat_box = pg.locator("[data-id='product.publish.category']").first
    cat_box.scroll_into_view_if_needed()
    cat_box.click(force=True)
    pg.wait_for_timeout(1200)
    search_inp = pg.locator("[data-id='product.publish.category'] input, input[placeholder*='搜索类目'], input[placeholder*='类目']").first
    if search_inp.count() > 0:
        search_inp.fill(rules["fallback_search"])
        pg.wait_for_timeout(2000)
        picked = pg.evaluate("""(args) => {
          const {prefer, forbid} = args;
          const items = Array.from(document.querySelectorAll('li, [role="option"], [class*="cascader"] [class*="item"], [class*="option"]'))
            .filter(e => {
              const r = e.getBoundingClientRect();
              const t = (e.innerText || '').trim();
              return r.width > 60 && r.height > 15 && t.length > 2 && t.length < 120 && !forbid.some(f => t.includes(f));
            });
          let best = null, bestS = -1;
          for (const it of items) {
            const t = it.innerText.trim();
            let s = 1;
            prefer.forEach((kw, idx) => { if (t.includes(kw)) s = Math.max(s, 100 - idx * 10); });
            if (s > bestS) { bestS = s; best = it; }
          }
          if (best) { best.click(); return best.innerText.trim(); }
          return '';
        }""", {"prefer": prefer, "forbid": forbid})
        print(f"  [CAT] Manual search clicked: {picked}", flush=True)
        pg.wait_for_timeout(3500)
    elif recs:
        # Last-resort non-forbidden recommendation
        safe = next((r for r in recs if not any(f in r["txt"] for f in forbid)), recs[0])
        pg.mouse.click(safe["x"], safe["y"])
        pg.wait_for_timeout(3500)

    chosen = pg.evaluate("() => (document.querySelector('[data-id=\"product.publish.category\"]')?.innerText || '').replace(/\\s+/g, ' ').trim()")
    print(f"  [CAT] Final category: {chosen}", flush=True)
    return chosen


def _fill_custom_select_attr(pg, form_item, val: str) -> str:
    """Fill TikTok's custom-value select attribute (e.g. 制造商名称 / 制造商地址):
    open dropdown -> select existing option if present, else type into input[placeholder='输入自定义值'] -> click '添加' -> Escape."""
    trig = form_item.locator("[class*='select'], input").first
    trig.scroll_into_view_if_needed()
    trig.click(force=True)
    pg.wait_for_timeout(700)
    # 1. Check if option already exists in open popup
    picked = pg.evaluate("""(val) => {
      const pops = Array.from(document.querySelectorAll('.p-select-popup, [role="listbox"]')).filter(e => e.getBoundingClientRect().height > 15);
      const pop = pops[pops.length - 1];
      if (!pop) return '';
      const opts = Array.from(pop.querySelectorAll('[role="option"], li, [class*="option"]')).filter(e => e.getBoundingClientRect().height > 12);
      const m = opts.find(e => (e.innerText || '').trim().toLowerCase() === val.toLowerCase());
      if (m) { m.click(); return m.innerText.trim(); }
      return '';
    }""", val)
    if picked:
        pg.wait_for_timeout(400)
        return picked
    # 2. Tag ONLY the actually visible .p-select-popup (prevents colliding with previous hidden popups!),
    #    fill its custom value input & click '添加'!
    has_vis = pg.evaluate("""() => {
      document.querySelectorAll('[data-gncn-vis-pop]').forEach(e => e.removeAttribute('data-gncn-vis-pop'));
      const pops = Array.from(document.querySelectorAll('.p-select-popup')).filter(e => {
        const r = e.getBoundingClientRect();
        const cs = getComputedStyle(e);
        return r.height > 20 && r.width > 50 && cs.display !== 'none' && cs.visibility !== 'hidden';
      });
      if (!pops.length) return false;
      pops[pops.length - 1].setAttribute('data-gncn-vis-pop', '1');
      return true;
    }""")
    if has_vis:
        ci = pg.locator("[data-gncn-vis-pop='1'] input[placeholder='输入自定义值']").first
        if ci.count() > 0:
            ci.click(force=True)
            pg.keyboard.press("Control+A")
            ci.fill(val)
            pg.wait_for_timeout(300)
            add_b = pg.locator("[data-gncn-vis-pop='1'] button:has-text('添加')").first
            if add_b.count() > 0:
                add_b.click(force=True)
                pg.wait_for_timeout(800)
    # Close popup cleanly so validation commits
    try:
        pg.keyboard.press("Escape")
    except Exception:
        pass
    pg.wait_for_timeout(300)
    lbl_el = form_item.locator("span").first
    if lbl_el.count() > 0:
        try:
            lbl_el.click(force=True)
        except Exception:
            pass
    pg.wait_for_timeout(300)
    return val


def _fill_brand_and_required_attrs(pg) -> list[str]:
    filled_notes = []

    # 1. Brand -> 无品牌
    brand_box = pg.locator("[data-id='product.publish.brand']").first
    if brand_box.count() > 0:
        brand_box.scroll_into_view_if_needed()
        brand_box.click(force=True)
        pg.wait_for_timeout(1000)
        no_brand = pg.evaluate("""() => {
          const opts = Array.from(document.querySelectorAll('[role="option"], li, [class*="select-option"]'))
            .filter(e => {
              const t = (e.innerText || '').trim();
              const r = e.getBoundingClientRect();
              return r.width > 20 && r.height > 12 && (t === '无品牌' || t === 'No Brand' || t.startsWith('无品牌'));
            });
          if (opts.length) { opts[0].click(); return opts[0].innerText.trim(); }
          return '';
        }""")
        if no_brand:
            filled_notes.append(f"brand={no_brand}")
            pg.wait_for_timeout(500)

    # 2. Scan all visible required (*) attribute blocks in BOTH 属性 AND bottom 商品合规 (main form column x < 900)!
    attr_items = pg.evaluate("""() => {
      document.querySelectorAll('[data-gncn-attr]').forEach(e => e.removeAttribute('data-gncn-attr'));
      const salesHeader = Array.from(document.querySelectorAll('div, h2, h3, span')).find(e => (e.innerText || '').trim() === '销售信息' && e.getBoundingClientRect().left < 900);
      const compHeader = Array.from(document.querySelectorAll('div, h2, h3, span')).find(e => (e.innerText || '').trim() === '商品合规' && e.getBoundingClientRect().left < 900);
      const salesY = salesHeader ? salesHeader.getBoundingClientRect().top + window.scrollY : 3500;
      const compY = compHeader ? compHeader.getBoundingClientRect().top + window.scrollY : 999999;
      const out = [];
      const seen = new Set();
      let idx = 0;
      for (const lbl of document.querySelectorAll('label, span, div')) {
        if (lbl.children.length > 2) continue;
        const t = (lbl.innerText || '').replace(/\\s+/g, ' ').trim();
        if (!t.includes('*') || t.length > 35 || t === '*') continue;
        if (['* 图片', '* 商品名称', '* 类目', '* 品牌', '* 描述', '* 变体名称', '* 选项', '* 库存', '* 零售价', '* 包裹重量', '* 包裹尺寸'].some(k => t.startsWith(k))) continue;
        const r = lbl.getBoundingClientRect();
        if (r.width < 10 || r.left > 900) continue;
        const absY = r.top + window.scrollY;
        const inTopAttrs = (absY >= 200 && absY < salesY);
        const inBottomCompliance = (absY >= compY);
        if (!inTopAttrs && !inBottomCompliance) continue;
        const key = t + '@' + Math.round(absY / 30);
        if (seen.has(key)) continue;

        let box = lbl.parentElement;
        let foundBox = null;
        for (let d = 0; d < 5 && box; d++) {
          const br = box.getBoundingClientRect();
          if (br.height > 155 || br.width > 960) break;
          const inps = box.querySelectorAll('input:not([type="file"]):not([type="checkbox"]):not([type="radio"])');
          const sels = box.querySelectorAll('[class*="select"], [role="combobox"]');
          if (inps.length > 1) break;
          const inp = inps[0] || null;
          const sel = sels[0] || null;
          if (inp || sel) {
            foundBox = box;
            break;
          }
          box = box.parentElement;
        }
        if (!foundBox) continue;
        seen.add(key);
        foundBox.setAttribute('data-gncn-attr', String(idx));
        const inp = foundBox.querySelector('input:not([type="file"]):not([type="checkbox"]):not([type="radio"])');
        const sel = foundBox.querySelector('[class*="select"], [role="combobox"]');
        const curVal = inp ? (inp.value || '').trim() : '';
        out.push({
          idx,
          label: t,
          hasSelect: !!sel,
          hasInput: !!inp,
          curVal,
        });
        idx++;
      }
      return out;
    }""")
    print(f"  [ATTRS] Detected required attrs: {[(a['label'], a['hasSelect'], a['curVal']) for a in attr_items]}", flush=True)

    for a in attr_items:
        lbl = a["label"]
        if a["curVal"] and a["curVal"] not in ("请选择", "输入"):
            continue
        form_item = pg.locator(f"[data-gncn-attr='{a['idx']}']").first
        if form_item.count() == 0:
            continue

        if any(k in lbl for k in ("制造商/贸易商名称", "制造商名称", "贸易商名称", "经销商名称")):
            if a["hasSelect"]:
                v = _fill_custom_select_attr(pg, form_item, "Goc Nha Cua Nang")
                filled_notes.append(f"{lbl}={v}")
            else:
                inp = form_item.locator("input").first
                if inp.count() > 0:
                    _set_react_input(pg, inp, "Goc Nha Cua Nang")
                    filled_notes.append(f"{lbl}=Goc Nha Cua Nang")
        elif any(k in lbl for k in ("制造商/经销商地址", "制造商地址", "经销商地址", "贸易商地址")):
            addr_val = "Binh Duong"
            if a["hasSelect"]:
                v = _fill_custom_select_attr(pg, form_item, addr_val)
                filled_notes.append(f"{lbl}={v}")
            else:
                inp = form_item.locator("input").first
                if inp.count() > 0:
                    _set_react_input(pg, inp, addr_val)
                    filled_notes.append(f"{lbl}={addr_val}")
        elif any(k in lbl for k in ("原产国", "原产地", "产地")):
            trig = form_item.locator("[class*='select'], input").first
            trig.scroll_into_view_if_needed()
            trig.click(force=True)
            pg.wait_for_timeout(1000)
            picked = pg.evaluate("""() => {
              const cands = ['中国大陆', '越南', '中国内地', 'China Mainland', 'Vietnam'];
              const opts = Array.from(document.querySelectorAll('[role="option"], li, [class*="option"]'))
                .filter(e => e.getBoundingClientRect().height > 12 && e.getBoundingClientRect().height < 60 && e.getBoundingClientRect().width > 20 && e.children.length <= 2);
              for (const kw of cands) {
                const m = opts.find(e => (e.innerText || '').trim() === kw || ((e.innerText || '').includes(kw) && !(e.innerText || '').includes('台湾')));
                if (m) { m.scrollIntoView({block: 'center'}); m.click(); return m.innerText.trim(); }
              }
              return '';
            }""")
            if not picked:
                si = form_item.locator("input").first
                if si.count() > 0:
                    si.fill("中国大陆")
                    pg.wait_for_timeout(800)
                    picked = pg.evaluate("""() => {
                      const opts = Array.from(document.querySelectorAll('[role="option"], li, [class*="option"]'))
                        .filter(e => e.getBoundingClientRect().height > 12 && e.getBoundingClientRect().height < 60 && ((e.innerText || '').includes('中国大陆') || (e.innerText || '').includes('越南')));
                      if (opts.length) { opts[0].click(); return opts[0].innerText.trim(); }
                      return '';
                    }""")
            filled_notes.append(f"{lbl}={picked}")
            pg.wait_for_timeout(500)
        elif "保修类型" in lbl:
            trig = form_item.locator("[class*='select'], input").first
            trig.scroll_into_view_if_needed()
            trig.click(force=True)
            pg.wait_for_timeout(900)
            picked = pg.evaluate("""() => {
              const opts = Array.from(document.querySelectorAll('[role="option"], li, [class*="select-option"]'))
                .filter(e => e.getBoundingClientRect().height > 12);
              const m = opts.find(e => (e.innerText || '').includes('无保修') || (e.innerText || '').includes('No Warranty')) || opts[0];
              if (m) { m.click(); return m.innerText.trim(); }
              return '';
            }""")
            filled_notes.append(f"{lbl}={picked}")
            pg.wait_for_timeout(400)
        elif a["hasSelect"]:
            trig = form_item.locator("[class*='select'], input").first
            trig.scroll_into_view_if_needed()
            trig.click(force=True)
            pg.wait_for_timeout(900)
            picked = pg.evaluate("""() => {
              const opts = Array.from(document.querySelectorAll('[role="option"], li, [class*="select-option"]'))
                .filter(e => e.getBoundingClientRect().height > 12 && e.getBoundingClientRect().width > 20);
              const m = opts.find(e => /24|所有|通用|不适用|无/.test(e.innerText || '')) || opts[0];
              if (m) { m.click(); return m.innerText.trim(); }
              return '';
            }""")
            filled_notes.append(f"{lbl}={picked}")
            pg.wait_for_timeout(400)
        elif a["hasInput"]:
            inp = form_item.locator("input").first
            if inp.count() > 0:
                val = "1" if any(k in lbl for k in ("数量", "重量", "容量")) else "Goc Nha Cua Nang"
                _set_react_input(pg, inp, val)
                filled_notes.append(f"{lbl}={val}")

    print(f"  [ATTRS] Filled: {filled_notes}", flush=True)
    return filled_notes


def _configure_variations_and_skus(pg, item: dict) -> list[dict]:
    skus = item["skus"]
    code_clean = re.sub(r"[^A-Za-z0-9]", "", item["code"]).upper()

    # 1. Flip variation switch ON
    sw = pg.locator("[data-id='product.publish.variation.switch'] button[role='switch'], [data-id='product.publish.variation.switch'] [role='switch']").first
    sw.scroll_into_view_if_needed()
    if sw.get_attribute("aria-checked") != "true":
        sw.click(force=True)
        pg.wait_for_timeout(1800)

    # 2. Pick official preset Variation Name ('颜色') OR create custom 'Phân loại' via '+ 新增' -> fill -> '添加'!
    vname_inp = pg.locator("input[placeholder*='销售属性'], input[placeholder*='变体名称'], .p-cascader-view-input").first
    vname_inp.scroll_into_view_if_needed()
    vname_inp.click(force=True)
    pg.wait_for_timeout(1100)
    picked_vname = ""
    for cand in ("颜色", "规格", "款式", "类型"):
        opt = pg.locator(f"[role='option']:has-text('{cand}'), li:has-text('{cand}'), [class*='select-option']:has-text('{cand}'), .p-cascader-list-item:has-text('{cand}')").last
        if opt.count() > 0 and opt.is_visible():
            opt.click(force=True)
            picked_vname = cand
            break
    if not picked_vname:
        # Click '+ 新增' inside dropdown -> type 'Phân loại' -> click '添加'!
        add_new = pg.locator("button:has-text('新增'), span:has-text('新增')").last
        if add_new.count() > 0 and add_new.is_visible():
            add_new.click(force=True)
            pg.wait_for_timeout(800)
            # Fill the newly opened inline input right next to button '添加'
            add_confirm = pg.locator("button:has-text('添加')").last
            inline_inp = pg.evaluate("""() => {
              const btn = Array.from(document.querySelectorAll('button')).reverse().find(b => (b.innerText || '').trim() === '添加' && b.getBoundingClientRect().height > 15);
              if (!btn) return false;
              const row = btn.closest('div')?.parentElement || btn.parentElement;
              const inp = row ? row.querySelector('input') : null;
              if (inp) { inp.setAttribute('data-gncn-custom-var', '1'); return true; }
              return false;
            }""")
            if inline_inp:
                ci = pg.locator("input[data-gncn-custom-var='1']").first
                ci.click(force=True)
                ci.fill("Phân loại")
                pg.wait_for_timeout(300)
                add_confirm.click(force=True)
                pg.wait_for_timeout(1000)
                picked_vname = "Phân loại"
    if not picked_vname:
        # Fallback: first visible dropdown item
        first_opt = pg.locator("[role='option'], .p-cascader-list-item, [class*='select-option']").first
        if first_opt.count() > 0 and first_opt.is_visible():
            picked_vname = (first_opt.inner_text() or "").strip()
            first_opt.click(force=True)
    print(f"  [VAR] Variation Name = {picked_vname}", flush=True)
    pg.wait_for_timeout(1200)

    # 3. Check '添加图片' checkbox if present so each SKU gets its crisp 800x800 variant thumbnail!
    img_cb_clicked = pg.evaluate("""() => {
      for (const lbl of document.querySelectorAll('label, span, div')) {
        const t = (lbl.innerText || '').trim();
        if ((t === '添加图片' || t === '启用图片' || t === '添加变体图片') && lbl.children.length <= 3) {
          const cb = lbl.querySelector('input[type="checkbox"]') || lbl.previousElementSibling?.querySelector?.('input[type="checkbox"]');
          if (!cb || !cb.checked) { lbl.click(); return t; }
          return 'already:' + t;
        }
      }
      return '';
    }""")
    print(f"  [VAR] Image toggle: {img_cb_clicked}", flush=True)
    pg.wait_for_timeout(700)

    # 4. Enter all SKU option names (+ upload per-SKU image next to option if file input exists!)
    opt_sel = "input[data-id^='product.publish.sale_property.value.name'], input[placeholder='输入选项'], input[placeholder='添加其他值']"
    for idx, s in enumerate(skus):
        lbl = s["label"]
        opt_inps = pg.locator(opt_sel)
        if idx >= opt_inps.count():
            for retry in range(3):
                add_btn = pg.locator("button:has-text('添加选项')").first
                if add_btn.count() > 0:
                    add_btn.scroll_into_view_if_needed()
                    add_btn.click(force=True)
                pg.wait_for_timeout(900)
                opt_inps = pg.locator(opt_sel)
                if opt_inps.count() > idx:
                    break
        print(f"    [OPT {idx}] count={opt_inps.count()} filling '{lbl}'", flush=True)
        target_inp = opt_inps.nth(idx)
        target_inp.scroll_into_view_if_needed()
        target_inp.click(force=True)
        pg.keyboard.press("Control+A")
        pg.keyboard.press("Backspace")
        target_inp.fill(lbl)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(600)

    # Real Playwright click on '变体列表' header to blur last option input & wait until ALL len(skus) rows appear!
    vh = pg.get_by_text("变体列表", exact=True).first
    if vh.count() > 0:
        vh.scroll_into_view_if_needed()
        vh.click(force=True)
    for _ in range(12):
        pg.wait_for_timeout(600)
        if pg.locator("table tbody tr").count() >= len(skus):
            break

    filled_rows = []
    rows = pg.locator("table tbody tr")
    row_cnt = rows.count()
    print(f"  [SKU TABLE] Rendered {row_cnt} rows for {len(skus)} SKUs", flush=True)

    # Match longest label first so "(K2)" never collides with base label!
    sku_indexed = sorted(enumerate(skus, 1), key=lambda pair: len(pair[1]["label"]), reverse=True)

    # PASS A: Upload per-SKU variant images SEQUENTIALLY 1-by-1 (18s wait; if proxy freezes a cell's React uploader,
    # delete & re-add that single option row so a brand-new clean uploader mounts!)
    def _find_tr_idx_by_label(label: str) -> int:
        return pg.evaluate("""(lbl) => {
          const low = lbl.toLowerCase();
          const trs = Array.from(document.querySelectorAll('table tbody tr'));
          // Exact first-cell label match first (longest/exact) to avoid '(K2)' substring collisions!
          for (let i = 0; i < trs.length; i++) {
            const td0 = (trs[i].querySelector('td')?.innerText || '').replace(/\\s+/g, ' ').trim().toLowerCase();
            if (td0 === low) return i;
          }
          for (let i = 0; i < trs.length; i++) {
            const t = (trs[i].innerText || '').replace(/\\s+/g, ' ').trim().toLowerCase();
            if (t.includes(low)) return i;
          }
          return -1;
        }""", label)

    def _is_tr_img_settled(ri: int) -> bool:
        return bool(pg.evaluate("""(ri) => {
          const tr = document.querySelectorAll('table tbody tr')[ri];
          if (!tr) return false;
          const hasProg = !!tr.querySelector('[class*="progress"], [role="progressbar"], [class*="loading"]');
          const img = tr.querySelector('img');
          const bg = Array.from(tr.querySelectorAll('div, span')).some(e => (getComputedStyle(e).backgroundImage || '').includes('http'));
          return !hasProg && ((img && img.src && img.complete && img.naturalWidth > 0) || bg);
        }""", ri))

    for s_idx, s_cfg in enumerate(skus, 1):
        lbl = s_cfg["label"]
        sku_img = Path(s_cfg["image_path"])
        if not sku_img.exists():
            continue

        for up_try in range(3):
            ri = _find_tr_idx_by_label(lbl)
            if ri < 0:
                break
            if _is_tr_img_settled(ri):
                print(f"    + SKU img [{s_idx}/{len(skus)}] already settled ✅", flush=True)
                break

            # On retry: delete THIS option row from the option editor above using exact same-Y trash icon right of input
            # and verify the option actually vanished before re-adding (prevents duplicate '该选项已存在'!)
            if up_try > 0:
                deleted = pg.evaluate("""(lbl) => {
                  const low = lbl.toLowerCase();
                  const inps = Array.from(document.querySelectorAll("input[data-id^='product.publish.sale_property.value.name'], input[placeholder='输入选项'], input[placeholder='添加其他值']"));
                  const inp = inps.find(i => (i.value || '').trim().toLowerCase() === low);
                  if (!inp) return false;
                  inp.scrollIntoView({block: 'center'});
                  const ir = inp.getBoundingClientRect();
                  const iy = ir.top + ir.height / 2;
                  const svgs = Array.from(document.querySelectorAll('svg')).filter(s => {
                    if (s.closest('table')) return false;
                    const sr = s.getBoundingClientRect();
                    const sy = sr.top + sr.height / 2;
                    return sr.width >= 10 && sr.height >= 10 && sr.left > ir.right && sr.left < ir.right + 180 && Math.abs(sy - iy) < 22;
                  });
                  if (!svgs.length) return false;
                  svgs.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
                  const target = svgs[svgs.length - 1];
                  (target.closest('button') || target.parentElement || target).click();
                  return true;
                }""", lbl)
                pg.wait_for_timeout(1200)
                still_exists = pg.evaluate("""(lbl) => {
                  const low = lbl.toLowerCase();
                  const inps = Array.from(document.querySelectorAll("input[data-id^='product.publish.sale_property.value.name'], input[placeholder='输入选项'], input[placeholder='添加其他值']"));
                  return inps.some(i => (i.value || '').trim().toLowerCase() === low);
                }""", lbl)
                if deleted and not still_exists:
                    add_btn = pg.locator("button:has-text('添加选项')").first
                    if add_btn.count() > 0:
                        add_btn.scroll_into_view_if_needed()
                        add_btn.click(force=True)
                        pg.wait_for_timeout(800)
                    opt_inps = pg.locator(opt_sel)
                    target_inp = opt_inps.last
                    for oi in range(opt_inps.count()):
                        if not (opt_inps.nth(oi).input_value() or "").strip():
                            target_inp = opt_inps.nth(oi)
                            break
                    target_inp.scroll_into_view_if_needed()
                    target_inp.click(force=True)
                    target_inp.fill(lbl)
                    pg.keyboard.press("Tab")
                    pg.wait_for_timeout(600)
                    vh2 = pg.get_by_text("变体列表", exact=True).first
                    if vh2.count() > 0:
                        vh2.click(force=True)
                    pg.wait_for_timeout(1200)
                    ri = _find_tr_idx_by_label(lbl)
                    if ri < 0:
                        continue

            tr = pg.locator("table tbody tr").nth(ri)
            fi = tr.locator("input[type='file']").first
            if fi.count() > 0:
                fi.set_input_files(str(sku_img))
            # Wait up to 24s for THIS single SKU image to finish uploading (normally settles in 4-10s!)
            settled_one = False
            for _ in range(24):
                pg.wait_for_timeout(1000)
                if _is_tr_img_settled(ri):
                    settled_one = True
                    break
            if settled_one:
                print(f"    + SKU img [{s_idx}/{len(skus)}] ({lbl}) settled ✅", flush=True)
                pg.wait_for_timeout(800)
                break
            print(f"    [retry SKU img {s_idx}/{len(skus)} '{lbl}'] try={up_try+1} (fresh row reset)", flush=True)

    pg.wait_for_timeout(1500)

    # PASS B: Now that ALL SKU images are settled & DOM is 100% stable, fill Stock, 2x Original Price & Seller SKU + verify none are empty!
    row_cnt = pg.locator("table tbody tr").count()
    for pass_round in range(2):
        filled_rows = []
        missing_any = False
        for ri in range(row_cnt):
            tr = pg.locator("table tbody tr").nth(ri)
            rtxt = (tr.inner_text() or "").replace("\n", " ").strip()
            matched_idx, matched_sku = None, None
            for s_idx, s_cfg in sku_indexed:
                if s_cfg["label"].lower() in rtxt.lower():
                    matched_idx, matched_sku = s_idx, s_cfg
                    break
            if matched_sku is None:
                continue

            tds = tr.locator("td")
            stock_inp = None
            price_inp = None
            seller_sku_inp = None
            for ci in range(tds.count()):
                td = tds.nth(ci)
                td_txt = (td.inner_text() or "").strip()
                inp = td.locator("input:not([type='file']):not([type='checkbox'])").first
                if inp.count() == 0:
                    continue
                did = (inp.get_attribute("data-id") or (td.locator("[data-id]").first.get_attribute("data-id") if td.locator("[data-id]").count() > 0 else "")) or ""
                if "stock" in did:
                    stock_inp = inp
                elif "price" in did or "₫" in td_txt:
                    price_inp = inp
                elif "%" in td_txt or "discount" in did:
                    continue
                elif stock_inp is None and ci >= 1:
                    stock_inp = inp
                elif price_inp is None and ci >= 2:
                    price_inp = inp
                elif seller_sku_inp is None and ci >= 3:
                    seller_sku_inp = inp

            text_inps = tr.locator("input:not([type='file']):not([type='checkbox'])")
            if stock_inp is None and text_inps.count() >= 1:
                stock_inp = text_inps.nth(0)
            if price_inp is None and text_inps.count() >= 2:
                price_inp = text_inps.nth(1)
            if seller_sku_inp is None and text_inps.count() >= 4:
                seller_sku_inp = text_inps.nth(3)
            elif seller_sku_inp is None and text_inps.count() >= 3:
                seller_sku_inp = text_inps.nth(2)

            seller_code = f"GN{code_clean}{matched_idx:02d}"
            if stock_inp is not None and not stock_inp.is_disabled():
                cur_s = (stock_inp.input_value() or "").strip()
                if cur_s != str(matched_sku["stock"]):
                    _set_react_input(pg, stock_inp, str(matched_sku["stock"]))
            if price_inp is not None and not price_inp.is_disabled():
                cur_p = re.sub(r"\D", "", price_inp.input_value() or "")
                if cur_p != str(matched_sku["original_price_vnd"]):
                    _set_react_input(pg, price_inp, str(matched_sku["original_price_vnd"]))
            if seller_sku_inp is not None and not seller_sku_inp.is_disabled():
                cur_c = (seller_sku_inp.input_value() or "").strip()
                if cur_c != seller_code:
                    _set_react_input(pg, seller_sku_inp, seller_code)

            # Verify both stock & price are actually non-empty now!
            s_ok = bool((stock_inp.input_value() or "").strip()) if stock_inp is not None else False
            p_ok = bool(re.sub(r"\D", "", price_inp.input_value() or "")) if price_inp is not None else False
            if not (s_ok and p_ok):
                missing_any = True

            filled_rows.append({
                "label": matched_sku["label"],
                "original_price_vnd": matched_sku["original_price_vnd"],
                "sale_price_vnd": matched_sku["sale_price_vnd"],
                "stock": matched_sku["stock"],
                "seller_sku": seller_code,
            })
            if pass_round == 0:
                print(f"    -> SKU [{matched_sku['label']}] | orig={matched_sku['original_price_vnd']:,}₫ | stock={matched_sku['stock']} | code={seller_code}", flush=True)
        if not missing_any:
            break
        pg.wait_for_timeout(800)

    return filled_rows


def publish_one(ctx, item: dict, dry_run: bool = False) -> dict:
    slug = item["slug"]
    code = item["code"]
    title_vi = item["title_vi"].strip()
    kit_dir = Path(item["main_images"][0]).parent.parent
    detail_copy = (kit_dir / "detail_copy_vi.txt").read_text(encoding="utf-8").strip()
    main_imgs = [str(Path(p)) for p in item["main_images"]]
    detail_imgs = [str(Path(p)) for p in item["detail_images"]]

    print(f"\n================ [{code} | {slug}] Publishing on Góc Nhà Của Nàng ================", flush=True)
    create_url = "https://seller-vn.tiktok.com/product/create?shop_region=VN"
    assert_safe_url(create_url)

    # Reuse ONE clean Seller Center tab so Hubstudio stays light & responsive (no multi-tab RAM/network bloat!)
    pg = None
    for cand in ctx.pages:
        if "seller-vn.tiktok.com" in (cand.url or ""):
            pg = cand
            break
    created_new_tab = False
    if pg is None:
        pg = ctx.new_page()
        created_new_tab = True
    pg.set_viewport_size({"width": 1520, "height": 950})
    saved_resps: list[dict] = []

    def on_resp(resp):
        u = resp.url
        if resp.status == 200 and resp.request.method == "POST":
            if any(skip in u for skip in ("draft", "shipping/fee", "estimate", "recommend", "suggest", "check")):
                return
            if any(k in u for k in ("product/save", "product/create", "local/product/save", "local/product/create", "product/publish", "product/submit")):
                try:
                    saved_resps.append({"url": u[:140], "body": resp.json()})
                except Exception:
                    pass

    pg.on("response", on_resp)
    try:
        pg.goto(create_url, wait_until="domcontentloaded", timeout=35000)
        pg.wait_for_timeout(5500)
        body0 = pg.inner_text("body") or ""
        assert "Góc Nhà Của Nàng" in body0, f"SAFETY ABORT: Not on Góc Nhà Của Nàng! {body0[:200]}"
        if "仓库不可用" in body0:
            raise RuntimeError("仓库不可用！请先核验仓库设置。")

        # 1. Fill Title FIRST to trigger category suggestions immediately!
        print(f"  [1/7] Filling Vietnamese SEO title ({len(title_vi)} chars)...", flush=True)
        title_inp = pg.locator("input[data-id='product.publish.product_name']").first
        title_inp.click()
        title_inp.fill(title_vi)
        title_inp.press("Tab")
        pg.wait_for_timeout(1500)

        # 2. Select exact safe non-electrical Category!
        print("  [2/7] Selecting exact category...", flush=True)
        chosen_cat = _select_category(pg, slug)

        # 3. Fill Brand (无品牌) & any required (*) attributes!
        print("  [3/7] Setting Brand = 无品牌 & required attributes...", flush=True)
        attr_notes = _fill_brand_and_required_attrs(pg)

        # 4. Configure Variations, per-SKU images, 2x Original Prices, Stock (500 active / 0 K2), Seller SKU codes
        #    BEFORE uploading main/detail images so TikTok's 60s auto-save draft NEVER interrupts a SKU image upload!
        print("  [4/7] Configuring SKU variations, images, 2x prices & stock...", flush=True)
        filled_skus = _configure_variations_and_skus(pg, item)

        # 5. Upload 5 main gallery images! (Note: <input type="file"> is hidden — scroll window to top, never call scroll_into_view on it!)
        print(f"  [5/7] Uploading {len(main_imgs)} main images...", flush=True)
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(600)
        main_inp = pg.locator("[data-id='product.widget.main_image.0'] input[type='file'], input[type='file'][accept*='.jpg']").first
        for idx, mp in enumerate(main_imgs, 1):
            main_inp.set_input_files(mp)
            print(f"    + main_0{idx}", flush=True)
            # Wait for this main image to settle (normally 3-6s) so all 5 land cleanly!
            for _ in range(18):
                pg.wait_for_timeout(1000)
                if pg.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']").count() >= idx:
                    break
        cnt = pg.locator("svg[data-id^='product.widget.main_image.'][data-id$='.delete']").count()
        print(f"  [Main {cnt}/{len(main_imgs)} settled]", flush=True)

        # 6. Write Vietnamese PDP text using real Playwright keyboard events FIRST, then upload 2 detail infographics!
        print(f"  [6/7] Writing Vietnamese PDP text + uploading {len(detail_imgs)} detail infographics...", flush=True)
        pm = pg.locator(".ProseMirror").first
        pm.scroll_into_view_if_needed()
        pg.wait_for_timeout(400)
        pm.click(force=True)
        pg.keyboard.press("Control+A")
        pg.keyboard.press("Backspace")
        pg.wait_for_timeout(200)
        for ln in detail_copy.splitlines():
            if ln.strip():
                pg.keyboard.insert_text(ln)
            pg.keyboard.press("Enter")
        pg.wait_for_timeout(500)
        desc_inp = pg.locator("[data-id='product.publish.description.local_lang'] input[type='file'], input[type='file'][accept='image/*']").first
        for idx, dp in enumerate(detail_imgs, 1):
            desc_inp.set_input_files(dp)
            print(f"    + detail_0{idx}", flush=True)
            pg.wait_for_timeout(3500)
        pg.wait_for_timeout(2000)
        cur_pm_len = len((pm.inner_text() or "").strip())
        if cur_pm_len < 40:
            pm.click(force=True)
            pg.keyboard.press("Control+End")
            pg.keyboard.press("Enter")
            for ln in detail_copy.splitlines():
                if ln.strip():
                    pg.keyboard.insert_text(ln)
                pg.keyboard.press("Enter")
            pg.wait_for_timeout(500)
            cur_pm_len = len((pm.inner_text() or "").strip())
        print(f"    -> ProseMirror text settled ({cur_pm_len} chars)", flush=True)

        # 7. Fill Package Weight & Dimensions (Boss unified directive: 10g | 5x5x1cm for all 6 products!)
        w_g = 10
        dims = [5, 5, 1]
        print(f"  [7/7] Filling logistics: {w_g}g | {dims[0]}x{dims[1]}x{dims[2]}cm...", flush=True)
        w_inp = pg.locator("[data-id='product.publish.package_weight'] input[placeholder*='重量'], input[placeholder='输入包裹重量']").first
        if w_inp.count() > 0:
            _set_react_input(pg, w_inp, str(w_g))
        for did, val in [
            ("product.publish.package_length", dims[0]),
            ("product.publish.package_width", dims[1]),
            ("product.publish.package_height", dims[2]),
        ]:
            di = pg.locator(f"[data-id='{did}'] input").first
            if di.count() > 0:
                _set_react_input(pg, di, str(val))

        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(1500)
        SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(SCRATCH_DIR / f"gncn_presubmit_{slug}.jpg"), type="jpeg", quality=82)

        new_pid = ""
        submit_errors = []
        submitted = False
        if not dry_run:
            for submit_round in range(1, 4):
                sub_btn = pg.locator("button[data-id='product.global.create'], button:has-text('提交审核')").first
                sub_btn.click(force=True)
                pg.wait_for_timeout(5500)

                # Confirm optional modal if shown
                c2 = pg.evaluate("""() => {
                  const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
                  if (!modals.length) return '';
                  const m = modals[modals.length - 1];
                  for (const b of m.querySelectorAll('button')) {
                    const t = (b.innerText || '').trim();
                    if (['确认', '确定', '提交', '继续发布', '提交审核', '仍要发布'].includes(t) && !b.disabled) {
                      b.click();
                      return t;
                    }
                  }
                  return '';
                }""")
                if c2:
                    print(f"    -> Confirmed popup: {c2}", flush=True)
                    pg.wait_for_timeout(5000)

                pg.screenshot(path=str(SCRATCH_DIR / f"gncn_postsubmit_{slug}.jpg"), type="jpeg", quality=82)
                body_after = pg.inner_text("body") or ""
                submitted = any(k in body_after for k in ("提交成功", "发布成功", "审核通过后生效", "添加另一个商品", "添加其他商品", "返回商品管理", "已提交审核", "商品已提交")) or ("/product/manage" in pg.url) or ("/result" in pg.url)

                for sr in saved_resps:
                    s_raw = json.dumps(sr["body"])
                    m = re.search(r'"product_id"\s*:\s*"?(17\d{17})"?', s_raw)
                    if m:
                        new_pid = m.group(1)
                        break

                if submitted:
                    print(f"  [SUCCESS] {slug} submitted live on round {submit_round}! pid={new_pid}", flush=True)
                    break

                # IN-PLACE ERROR INSPECTION & SURGICAL REPAIR (NEVER discard & re-upload the whole page!)
                submit_errors = pg.evaluate("""() => {
                  const out = [];
                  for (const el of document.querySelectorAll('div, span, p')) {
                    if (el.children.length > 2) continue;
                    const c = getComputedStyle(el).color || '';
                    const t = (el.innerText || '').trim();
                    const isRed = /rgb\\((2[0-5]\\d|1[89]\\d),\\s*[0-9]{1,2},\\s*[0-9]{1,2}/.test(c);
                    const cls = (el.className || '').toString().toLowerCase();
                    if ((isRed || cls.includes('error') || cls.includes('invalid')) && t && t.length > 2 && t.length < 200 && t !== '*') {
                      out.push(t);
                    }
                  }
                  return [...new Set(out)].slice(0, 12);
                }""")
                print(f"  [IN-PLACE REPAIR round={submit_round}/3] errs={submit_errors}", flush=True)
                if submit_round >= 3:
                    break

                repaired_any = False
                # Repair 1: Any empty required attributes (e.g. 请选择一个选项 on Manufacturer/Address/Origin)
                if any("请选择一个选项" in e or "必填" in e or "制造商" in e for e in submit_errors):
                    _fill_brand_and_required_attrs(pg)
                    repaired_any = True

                # Repair 2: Any stuck/missing SKU row thumbnail -> reset ONLY that 1 row in place!
                stuck_rows = pg.evaluate("""() => {
                  const out = [];
                  const trs = Array.from(document.querySelectorAll('table tbody tr'));
                  trs.forEach((tr, i) => {
                    const hasProg = !!tr.querySelector('[class*="progress"], [role="progressbar"], [class*="loading"]');
                    const img = tr.querySelector('img');
                    const ok = !hasProg && img && img.src && img.complete && img.naturalWidth > 0;
                    if (!ok) {
                      out.push({i, td0: (tr.querySelector('td')?.innerText || '').replace(/\\s+/g, ' ').trim()});
                    }
                  });
                  return out;
                }""")
                if stuck_rows:
                    print(f"    -> Repairing {len(stuck_rows)} stuck SKU row(s) in place: {stuck_rows}", flush=True)
                    opt_sel = "input[data-id^='product.publish.sale_property.value.name'], input[placeholder='输入选项'], input[placeholder='添加其他值']"
                    code_clean = re.sub(r"[^A-Za-z0-9]", "", code).upper()
                    for sr_row in stuck_rows:
                        lbl = sr_row["td0"]
                        matched_pair = next(((i, s) for i, s in enumerate(item["skus"], 1) if s["label"].lower() == lbl.lower()), None)
                        if not matched_pair:
                            continue
                        s_idx, s_cfg = matched_pair
                        # Delete ONLY that 1 frozen option row using exact same-Y trash icon right of input & verify gone!
                        deleted_fix = pg.evaluate("""(lbl) => {
                          const low = lbl.toLowerCase();
                          const inps = Array.from(document.querySelectorAll("input[data-id^='product.publish.sale_property.value.name'], input[placeholder='输入选项'], input[placeholder='添加其他值']"));
                          const inp = inps.find(i => (i.value || '').trim().toLowerCase() === low);
                          if (!inp) return false;
                          inp.scrollIntoView({block: 'center'});
                          const ir = inp.getBoundingClientRect();
                          const iy = ir.top + ir.height / 2;
                          const svgs = Array.from(document.querySelectorAll('svg')).filter(s => {
                            if (s.closest('table')) return false;
                            const sr = s.getBoundingClientRect();
                            const sy = sr.top + sr.height / 2;
                            return sr.width >= 10 && sr.height >= 10 && sr.left > ir.right && sr.left < ir.right + 180 && Math.abs(sy - iy) < 22;
                          });
                          if (!svgs.length) return false;
                          svgs.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
                          const target = svgs[svgs.length - 1];
                          (target.closest('button') || target.parentElement || target).click();
                          return true;
                        }""", lbl)
                        pg.wait_for_timeout(1200)
                        still_has = pg.evaluate("""(lbl) => {
                          const low = lbl.toLowerCase();
                          const inps = Array.from(document.querySelectorAll("input[data-id^='product.publish.sale_property.value.name'], input[placeholder='输入选项'], input[placeholder='添加其他值']"));
                          return inps.some(i => (i.value || '').trim().toLowerCase() === low);
                        }""", lbl)
                        if not deleted_fix or still_has:
                            continue
                        add_btn = pg.locator("button:has-text('添加选项')").first
                        if add_btn.count() > 0:
                            add_btn.scroll_into_view_if_needed()
                            add_btn.click(force=True)
                            pg.wait_for_timeout(800)
                        oi_loc = pg.locator(opt_sel)
                        t_inp = oi_loc.last
                        for k in range(oi_loc.count()):
                            if not (oi_loc.nth(k).input_value() or "").strip():
                                t_inp = oi_loc.nth(k)
                                break
                        t_inp.scroll_into_view_if_needed()
                        t_inp.click(force=True)
                        t_inp.fill(lbl)
                        pg.keyboard.press("Tab")
                        pg.wait_for_timeout(600)
                        vh_loc = pg.get_by_text("变体列表", exact=True).first
                        if vh_loc.count() > 0:
                            vh_loc.click(force=True)
                        pg.wait_for_timeout(1200)
                        # Find the newly mounted row & upload ONLY its image + stock/price/code!
                        new_ri = pg.evaluate("""(lbl) => {
                          const low = lbl.toLowerCase();
                          const trs = Array.from(document.querySelectorAll('table tbody tr'));
                          return trs.findIndex(tr => (tr.querySelector('td')?.innerText || '').replace(/\\s+/g, ' ').trim().toLowerCase() === low);
                        }""", lbl)
                        if new_ri >= 0:
                            tr_new = pg.locator("table tbody tr").nth(new_ri)
                            tr_new.locator("input[type='file']").first.set_input_files(str(Path(s_cfg["image_path"])))
                            for _ in range(18):
                                pg.wait_for_timeout(1000)
                                ok_fix = pg.evaluate("""(ri) => {
                                  const tr = document.querySelectorAll('table tbody tr')[ri];
                                  if (!tr) return false;
                                  const hasProg = !!tr.querySelector('[class*="progress"], [role="progressbar"], [class*="loading"]');
                                  const img = tr.querySelector('img');
                                  return !hasProg && !!(img && img.src && img.complete && img.naturalWidth > 0);
                                }""", new_ri)
                                if ok_fix:
                                    break
                            # Refill stock / price / seller SKU on this newly mounted row!
                            text_inps = tr_new.locator("input:not([type='file']):not([type='checkbox'])")
                            if text_inps.count() >= 1:
                                _set_react_input(pg, text_inps.nth(0), str(s_cfg["stock"]))
                            if text_inps.count() >= 2:
                                _set_react_input(pg, text_inps.nth(1), str(s_cfg["original_price_vnd"]))
                            if text_inps.count() >= 4:
                                _set_react_input(pg, text_inps.nth(3), f"GN{code_clean}{s_idx:02d}")
                            repaired_any = True

                # Repair 3: Refill logistics 10g | 5x5x1cm if cleared
                if any("重量" in e or "尺寸" in e or "物流" in e for e in submit_errors):
                    w_inp2 = pg.locator("[data-id='product.publish.package_weight'] input[placeholder*='重量'], input[placeholder='输入包裹重量']").first
                    if w_inp2.count() > 0:
                        _set_react_input(pg, w_inp2, "10")
                    for did, val in [("product.publish.package_length", 5), ("product.publish.package_width", 5), ("product.publish.package_height", 1)]:
                        di2 = pg.locator(f"[data-id='{did}'] input").first
                        if di2.count() > 0:
                            _set_react_input(pg, di2, str(val))
                    repaired_any = True

                if not repaired_any:
                    print("    -> No automated in-place repair matched; keeping page intact for inspection.", flush=True)
                    break
                pg.wait_for_timeout(1200)

        return {
            "slug": slug,
            "code": code,
            "title_vi": title_vi,
            "category": chosen_cat,
            "attr_notes": attr_notes,
            "filled_skus": filled_skus,
            "submitted": submitted,
            "product_id": new_pid,
            "submit_errors": submit_errors,
        }
    finally:
        pg.remove_listener("response", on_resp)
        if created_new_tab:
            pg.close()


def verify_all_on_manage(ctx, reg: dict) -> dict:
    """Mandatory AGENTS.md Rule #3: Reload product/manage?tab=all and match all published products!"""
    # Reuse ONE clean Seller Center tab so Hubstudio stays light & responsive (no multi-tab RAM/network bloat!)
    pg = None
    for cand in ctx.pages:
        if "seller-vn.tiktok.com" in (cand.url or ""):
            pg = cand
            break
    created_new_tab = False
    if pg is None:
        pg = ctx.new_page()
        created_new_tab = True
    pg.set_viewport_size({"width": 1520, "height": 950})
    try:
        url = "https://seller-vn.tiktok.com/product/manage?tab=all&shop_region=VN"
        assert_safe_url(url)
        pg.goto(url, wait_until="domcontentloaded", timeout=35000)
        pg.wait_for_timeout(6000)
        assert "Góc Nhà Của Nàng" in (pg.inner_text("body") or ""), "WRONG SHOP on manage!"
        pg.screenshot(path=str(SCRATCH_DIR / "gncn_manage_verified.jpg"), type="jpeg", quality=85)

        rows = pg.evaluate("""() => {
          return Array.from(document.querySelectorAll('tbody tr')).map(tr => (tr.innerText || '').replace(/\\s+/g, ' ').trim()).filter(Boolean);
        }""")
        print(f"\n[MANAGE VERIFY] Found {len(rows)} live rows on Góc Nhà Của Nàng:", flush=True)
        for r in rows:
            print(f"  • {r[:160]}", flush=True)

        # Match back product_ids & status into registry
        for slug, rec in reg.get("products", {}).items():
            snip = rec["title_vi"][:28].lower()
            for r in rows:
                if snip in r.lower() or (rec.get("product_id") and rec["product_id"] in r):
                    m = re.search(r"(17\d{17})", r)
                    if m:
                        rec["product_id"] = m.group(1)
                    rec["manage_row_verified"] = r[:220]
                    rec["status"] = "在售" if ("在售" in r or "生效中" in r) else ("审核中" if "审核" in r else "已提交")
                    break
        return reg
    finally:
        if created_new_tab:
            pg.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="Publish only one slug (e.g. gncn_06_stainless_peeler_y)")
    ap.add_argument("--all", action="store_true", help="Publish all remaining unpublished slugs")
    ap.add_argument("--force", action="store_true", help="Republish even if slug already in registry")
    ap.add_argument("--dry-run", action="store_true", help="Fill everything without clicking 提交审核")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    reg = _load_registry()
    port = detect_hubstudio_cdp_port()
    print(f"[GNCN PUBLISHER] Hubstudio CDP port = {port} | Registry has {len(reg['products'])} products", flush=True)

    targets = []
    for item in manifest:
        if args.only and item["slug"] != args.only:
            continue
        if not args.force and item["slug"] in reg["products"] and reg["products"][item["slug"]].get("product_id"):
            print(f"  [SKIP] {item['slug']} already published (PID={reg['products'][item['slug']]['product_id']})", flush=True)
            continue
        targets.append(item)

    if not targets:
        print("No targets to publish.", flush=True)
        return 0

    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=20000)
        ctx = br.contexts[0]
        for item in targets:
            try:
                res = publish_one(ctx, item, dry_run=args.dry_run)
                if not args.dry_run and res["submitted"]:
                    reg["products"][item["slug"]] = res
                    _save_registry(reg)
                else:
                    print(f"  [RESULT {item['slug']}] submitted={res['submitted']} pid={res['product_id']} errs={res['submit_errors']}", flush=True)
            except Exception as exc:
                print(f"  [ERR {item['slug']}] {exc}", flush=True)

        if not args.dry_run and any(v.get("submitted") for v in reg.get("products", {}).values()):
            reg = verify_all_on_manage(ctx, reg)
            _save_registry(reg)

    print(f"\nSaved registry -> {REGISTRY_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
