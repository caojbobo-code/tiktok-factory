#!/usr/bin/env python3
"""
WF3E: FastMoss Vietnam Multi-Category High-GMV Creator Asset Harvester (CDP 9222).

Uses the boss's already-logged-in FastMoss session on CDP 9222 (`fastmoss.com`), queries Vietnam
top-selling creators across core categories (家居用品 / 厨具 / 美妆个护 / 3C数码 / 居家清洁),
captures structured XHR JSON + DOM creator cards, extracts any Vietnam Zalo phone numbers in bios,
upserts into `config/koc_zalo_crm.db`, and automatically refreshes:
  `E:\\TK_Video_Asset_Center\\05_Creator_Assets\\全类目高销达人资产总表_latest.xlsx`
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
FASTMOSS_CREATOR_BOARDS = [
    ("带货达人榜", "https://www.fastmoss.com/zh/influencer/tiktok/commerceTop", None),
    ("黑马达人榜", "https://www.fastmoss.com/zh/influencer/tiktok/potentialTop", None),
    ("居家日用", "https://www.fastmoss.com/zh/influencer/search?shop_window=1", "居家日用"),
    ("美妆个护", "https://www.fastmoss.com/zh/influencer/search?shop_window=1", "美妆个护"),
    ("手机与数码", "https://www.fastmoss.com/zh/influencer/search?shop_window=1", "手机与数码"),
    ("家居家电", "https://www.fastmoss.com/zh/influencer/search?shop_window=1", "家居、家具和电器"),
]
PHONE_RE = re.compile(r"(?:\+?84|0)(?:3|5|7|8|9)[\s.\-]?(\d{2,3})[\s.\-]?(\d{3})[\s.\-]?(\d{2,3})")


def _extract_vn_phone(text: str) -> str:
    if not text:
        return ""
    m = PHONE_RE.search(text)
    if not m:
        return ""
    digits = re.sub(r"\D", "", m.group(0))
    if digits.startswith("84") and len(digits) >= 11:
        digits = "0" + digits[2:11]
    return digits[:10] if len(digits) >= 10 else ""


def _parse_money_to_vnd(val) -> int:
    if isinstance(val, (int, float)):
        v = float(val)
        # If looks like USD (< 100,000), keep or scale; FastMoss VN often returns VND or USD string
        return int(v)
    s = str(val or "").strip().replace(",", "").replace("₫", "").replace("đ", "").replace("VND", "").strip()
    if not s or s == "-":
        return 0
    is_usd = "$" in s or "usd" in s.lower()
    s = re.sub(r"[$usdUSD\s]", "", s)
    mult = 1.0
    if s.endswith(("万", "w", "W")):
        mult = 10_000.0
        s = s[:-1]
    elif s.endswith(("k", "K")):
        mult = 1_000.0
        s = s[:-1]
    elif s.endswith(("m", "M", "百万")):
        mult = 1_000_000.0
        s = re.sub(r"(?:m|M|百万)$", "", s)
    elif s.endswith(("亿", "b", "B")):
        mult = 100_000_000.0
        s = s[:-1]
    try:
        n = float(s) * mult
        if is_usd:
            n *= 25_400.0
        return int(round(n))
    except Exception:
        return 0


def _as_cat_str(val) -> str:
    if isinstance(val, list):
        return "/".join(str(x).strip() for x in val if x)[:40]
    return str(val or "").strip()[:40]


def _walk_extract_creators(obj, out: list[dict]) -> None:
    if isinstance(obj, dict):
        uid = obj.get("unique_id") or obj.get("handle") or obj.get("author_unique_id") or obj.get("tiktok_id")
        if isinstance(uid, str) and 2 <= len(uid.strip()) <= 40 and " " not in uid.strip():
            fol = (
                obj.get("follower_count")
                or obj.get("follower_cnt")
                or obj.get("followers")
                or obj.get("fans_count")
                or 0
            )
            gmv = (
                obj.get("d28_sale_amount")
                or obj.get("total_amount")
                or obj.get("gmv")
                or obj.get("video_sale_amount")
                or obj.get("sale_amount")
                or obj.get("total_gmv")
                or 0
            )
            vid_gmv = obj.get("video_sale_amount") or obj.get("video_amount") or 0
            units = (
                obj.get("video_sold_count")
                or obj.get("total_sold_count")
                or obj.get("sold_count")
                or obj.get("sale_count")
                or obj.get("sales")
                or 0
            )
            nick = obj.get("nickname") or obj.get("author_name") or obj.get("nick") or uid
            bio = str(obj.get("signature") or obj.get("bio") or "")
            contact_raw = obj.get("contact")
            contact_tags = []
            if isinstance(contact_raw, list):
                for c in contact_raw:
                    if isinstance(c, dict) and c.get("name"):
                        contact_tags.append(str(c.get("name")))
                    elif isinstance(c, str):
                        contact_tags.append(c)
            elif isinstance(contact_raw, str) and contact_raw:
                contact_tags.append(contact_raw)
            cat = (
                _as_cat_str(obj.get("market_category_l1_name"))
                or _as_cat_str(obj.get("category_name"))
                or _as_cat_str(obj.get("category"))
                or _as_cat_str(obj.get("main_category"))
            )
            avg_play = _parse_money_to_vnd(obj.get("avg_play_count") or 0)
            inter = str(obj.get("interact_rate") or "").strip()
            if fol or gmv or units:
                out.append(
                    {
                        "handle": uid.strip().lstrip("@"),
                        "nick": str(nick).strip()[:40],
                        "followers": _parse_money_to_vnd(fol),
                        "gmv_vnd": _parse_money_to_vnd(gmv),
                        "video_gmv_vnd": _parse_money_to_vnd(vid_gmv),
                        "units": _parse_money_to_vnd(units),
                        "avg_play": avg_play,
                        "interact_rate": inter,
                        "category": cat,
                        "contact_tags": ",".join(contact_tags[:4]),
                        "zalo_phone": _extract_vn_phone(bio + " " + str(nick) + " " + " ".join(contact_tags)),
                        "bio": bio[:120],
                    }
                )
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _walk_extract_creators(v, out)
    elif isinstance(obj, list):
        for it in obj:
            if isinstance(it, (dict, list)):
                _walk_extract_creators(it, out)


def harvest_fastmoss(cdp_port: int = 9222, max_pages: int = 2) -> dict:
    collected: dict[str, dict] = {}
    with acquire_cdp_lock("WF3E_FASTMOSS", wait_timeout_s=180, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            try:
                page.set_viewport_size({"width": 1440, "height": 900})
                for lbl, url, chip_text in FASTMOSS_CREATOR_BOARDS:
                    raw_hits: list[dict] = []

                    def _on_resp(resp, _rh=raw_hits):
                        if resp.status == 200 and "fastmoss.com/api/" in resp.url:
                            if any(k in resp.url for k in ("author/search", "ecommerce/rank", "potential/rank")):
                                try:
                                    _walk_extract_creators(resp.json(), _rh)
                                except Exception:
                                    pass

                    page.on("response", _on_resp)
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=35000)
                    except Exception:
                        pass
                    page.wait_for_timeout(4500)

                    # Ensure Vietnam region is active and optional category chip is clicked
                    if chip_text:
                        try:
                            vn_chip = page.locator("span, a, div").filter(has_text=re.compile(r"^越南$")).first
                            if vn_chip.count() > 0 and vn_chip.is_visible():
                                vn_chip.click(force=True, timeout=2000)
                                page.wait_for_timeout(1500)
                        except Exception:
                            pass
                        try:
                            cat_chip = page.locator("span, a, div").filter(has_text=re.compile(rf"^{re.escape(chip_text)}$")).first
                            if cat_chip.count() > 0 and cat_chip.is_visible():
                                before_snap = list(raw_hits)
                                raw_hits.clear()
                                cat_chip.click(force=True, timeout=2500)
                                page.wait_for_timeout(4500)
                                if not raw_hits:
                                    raw_hits.extend(before_snap)
                        except Exception:
                            pass

                    for _p in range(1, max_pages):
                        page.mouse.wheel(0, 1400)
                        page.wait_for_timeout(1000)
                        nxt = page.locator("li.ant-pagination-next:not(.ant-pagination-disabled), button:has-text('下一页')").first
                        if nxt.count() > 0 and nxt.is_visible():
                            try:
                                nxt.click(force=True, timeout=3000)
                                page.wait_for_timeout(4000)
                            except Exception:
                                break
                        else:
                            break

                    page.remove_listener("response", _on_resp)

                    for h in raw_hits:
                        hl = h["handle"].lower()
                        if hl not in collected or h["gmv_vnd"] > collected[hl]["gmv_vnd"]:
                            h["board"] = lbl
                            if not h.get("category"):
                                h["category"] = lbl
                            collected[hl] = h
                    print(f"  [WF3E FASTMOSS] {lbl}: captured {len(raw_hits)} raw -> unique total {len(collected)}", flush=True)
            finally:
                page.close()

    conn = init_db(DB_PATH)
    upserted = 0
    zalo_found = 0
    for hl, c in collected.items():
        gmv = int(c.get("gmv_vnd") or 0)
        fol = int(c.get("followers") or 0)
        tier = "S" if (gmv >= 30_000_000 or fol >= 50_000) else ("A" if (gmv >= 5_000_000 or fol >= 10_000) else "B")
        if c.get("zalo_phone"):
            zalo_found += 1
        extra_bits = [f"FastMoss({c.get('board')})"]
        if c.get("video_gmv_vnd"):
            extra_bits.append(f"视频GMV {int(c['video_gmv_vnd']):,}₫")
        if c.get("units"):
            extra_bits.append(f"销量{c['units']}")
        if c.get("avg_play"):
            extra_bits.append(f"均播{c['avg_play']:,}")
        if c.get("interact_rate"):
            extra_bits.append(f"互动{c['interact_rate']}")
        if c.get("contact_tags"):
            extra_bits.append(f"联系:{c['contact_tags']}")
        upsert_creator(
            conn,
            {
                "handle": c["handle"],
                "nick": c["nick"],
                "tier": tier,
                "gmv_vnd": gmv,
                "followers": fol,
                "zalo_phone": c["zalo_phone"],
                "products_cooperated": f"{c.get('board') or ''} | {c.get('category') or ''}".strip(" |"),
                "source": f"fastmoss_{c.get('board') or 'vn'}",
                "notes": " | ".join(extra_bits)[:140],
            },
        )
        upserted += 1
    conn.commit()
    conn.close()

    excel_res = wf3d.build_creator_asset_workbook()
    out = {
        "ok": True,
        "harvested_unique": len(collected),
        "upserted_crm": upserted,
        "zalo_phones_extracted": zalo_found,
        "excel": excel_res,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3E: FastMoss Multi-Category Creator Harvester")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--max-pages", type=int, default=2)
    args = ap.parse_args()
    harvest_fastmoss(cdp_port=args.cdp_port, max_pages=args.max_pages)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
