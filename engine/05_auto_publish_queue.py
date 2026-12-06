#!/usr/bin/env python3
"""Step 5: Direct GMV Max Creative Upload Queue (NO organic TikTok posting, NO yellow cart needed!).

Verified Native Upload Path inside Vietnam TikTok Shop Seller Center (`seller-vn.tiktok.com`):
  1. Open Creatives tab:
     https://seller-vn.tiktok.com/ads-creation/manage-analyze?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video
  2. Click top-right teal button `+ 添加` -> `上传视频`
  3. Pre-step:
     - TikTok Identity defaults to Official Account `Kim Cát Tâm Điện` (@kimcat.tamdien91)
     - Product (`选择商品`): select target SKU product_id (e.g. Eyebrow Razor 1738703397814371726 or Dishcloth 1738679748299097486)
  4. Step 1/3 (`选择文件`): batch-select multiple `.mp4` files (<=500MB each, 9:16 supported) via `<input type="file" multiple>`
  5. Videos linked to that product automatically feed into Product GMV Max (`自动选择` mode) OR can be pinned
     under Campaign `1883103175555169` -> `修改 -> 管理创意作品 -> + 添加作品 -> 添加自定义作品` (up to 200 creatives/campaign).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
QUEUE_PATH = ROOT / "config/gmvmax_publish_queue.json"

UPLOAD_PAGE_URL = "https://seller-vn.tiktok.com/ads-creation/manage-analyze?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video"
DEFAULT_SHOP_IDENTITY = "Kim Cát Tâm Điện (@kimcat.tamdien91)"
DEFAULT_CAMPAIGN_ID = "1883103175555169"

PRODUCT_MAP = {
    "eyebrow_razor_zero_vn": {
        "product_id": "1738703397814371726",
        "product_label": "Dao Tỉa Lông Mày 2 Đầu (淡紫双头修眉刀)",
        "campaign_id": DEFAULT_CAMPAIGN_ID,
    },
    "eyebrow_razor_vn": {
        "product_id": "1738703397814371726",
        "product_label": "Dao Tỉa Lông Mày 2 Đầu (淡紫双头修眉刀)",
        "campaign_id": DEFAULT_CAMPAIGN_ID,
    },
    "silver_dishcloth_vn": {
        "product_id": "1738679748299097486",
        "product_label": "Khăn Lưới Kim Loại Ánh Bạc (20x20cm银丝洗碗布)",
        "campaign_id": DEFAULT_CAMPAIGN_ID,
    },
}


def load_queue() -> dict:
    if QUEUE_PATH.exists():
        try:
            data = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
            if data.get("mode") == "direct_gmvmax_creative_upload":
                return data
        except Exception:
            pass
    return {
        "mode": "direct_gmvmax_creative_upload",
        "upload_url": UPLOAD_PAGE_URL,
        "identity": DEFAULT_SHOP_IDENTITY,
        "requires_yellow_cart": False,
        "supports_multi_file_batch": True,
        "items": [],
    }


def save_queue(data: dict):
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def enqueue_sku_outputs(sku_id: str, product_id: str = "", campaign_id: str = "", max_add: int = 50, reset: bool = False) -> dict:
    sku_dir = PRODUCTS_DIR / sku_id
    out_dir = sku_dir / "output"
    if not out_dir.exists():
        return {"ok": False, "error": f"No output dir for {sku_id}"}

    q = load_queue()
    if reset:
        q["items"] = []
    existing_paths = {it["video_path"] for it in q["items"]}
    pinfo = PRODUCT_MAP.get(sku_id, {"product_id": "", "product_label": sku_id, "campaign_id": DEFAULT_CAMPAIGN_ID})
    pid = product_id or pinfo["product_id"]
    cid = campaign_id or pinfo["campaign_id"]

    added = []
    for idx, mp4 in enumerate(sorted(out_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime)):
        if len(added) >= max_add:
            break
        vpath = str(mp4.resolve())
        if vpath in existing_paths:
            continue
        size_mb = round(mp4.stat().st_size / (1024 * 1024), 2)
        if size_mb > 500:
            continue
        item = {
            "id": len(q["items"]) + 1,
            "sku_id": sku_id,
            "product_id": pid,
            "product_label": pinfo["product_label"],
            "campaign_id": cid,
            "video_name": mp4.name,
            "video_path": vpath,
            "size_mb": size_mb,
            "ad_title": f"{pinfo['product_label'][:26]} - {mp4.stem[-18:]}",
            "queued_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "ready_for_direct_upload",
        }
        q["items"].append(item)
        added.append(item)

    save_queue(q)
    return {
        "ok": True,
        "mode": "direct_gmvmax_creative_upload",
        "upload_url": UPLOAD_PAGE_URL,
        "sku_id": sku_id,
        "product_id": pid,
        "campaign_id": cid,
        "newly_queued": len(added),
        "total_queue": len(q["items"]),
        "queue_file": str(QUEUE_PATH),
    }


def main():
    ap = argparse.ArgumentParser(description="Enqueue rendered TikTok Factory MP4s for direct GMV Max Creative upload (no yellow cart)")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--product-id", default="")
    ap.add_argument("--campaign-id", default="")
    ap.add_argument("--max-add", type=int, default=50)
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()
    res = enqueue_sku_outputs(args.sku, args.product_id, args.campaign_id, args.max_add, args.reset)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
