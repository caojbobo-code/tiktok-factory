#!/usr/bin/env python3
"""
Shared Asset & Staged Sending Policy for Kim Cát KOC Trust Pack v1 (Boss-Approved 2026-12-23).

Approved sending rhythm:
  - Zalo S0/S1_ICEBREAK: 0 images (warm human greeting only; never spam on accept)
  - Zalo S2_RAPPORT (creator replied to icebreaker):
      [07_zalo_4grid_trust_overview_vi.jpg, 02_warehouse_packing_line_raw.jpg] (ONCE per creator)
  - Zalo S3_SOFT_VALUE / S4_COLLAB_CLOSE (creator asks collab/products/commission/samples):
      [09_koc_4hero_free_sample_card_vi.jpg, 06_proof_koc_video_boost_desensitized_vi.jpg] (ONCE per creator)
  - TikTok In-App Affiliate IM (WF31D / WF3G):
      ONLY [08_tiktok_im_safe_single_card_vi.jpg] (0 Zalo / 0 phone / 0 QR / 0 off-platform words; ONCE per creator)
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRUST_PACK_DIR = ROOT / "tri_agent_hub" / "shared_files" / "koc_trust_pack_v1"

IMG_01_WAREHOUSE_SHELVES = TRUST_PACK_DIR / "01_warehouse_shelves_raw.jpg"
IMG_02_WAREHOUSE_PACKING = TRUST_PACK_DIR / "02_warehouse_packing_line_raw.jpg"
IMG_03_WAREHOUSE_SCANNER = TRUST_PACK_DIR / "03_warehouse_scanner_dispatch_raw.jpg"
IMG_04_PROOF_30D_SALES = TRUST_PACK_DIR / "04_proof_30d_sales_desensitized_vi.jpg"
IMG_05_PROOF_GMVMAX_ADS = TRUST_PACK_DIR / "05_proof_gmvmax_ads_spend_desensitized_vi.jpg"
IMG_06_PROOF_KOC_BOOST = TRUST_PACK_DIR / "06_proof_koc_video_boost_desensitized_vi.jpg"
IMG_07_ZALO_4GRID = TRUST_PACK_DIR / "07_zalo_4grid_trust_overview_vi.jpg"
IMG_08_TIKTOK_IM_SAFE = TRUST_PACK_DIR / "08_tiktok_im_safe_single_card_vi.jpg"
IMG_09_4HERO_CATALOG = TRUST_PACK_DIR / "09_koc_4hero_free_sample_card_vi.jpg"
LEGACY_CATALOG_FALLBACK = ROOT / "tri_agent_hub" / "shared_files" / "koc_4hero_v5_catalog_card_vi.jpg"

ZALO_S1_TRUST_PACK: tuple[Path, ...] = (
    IMG_07_ZALO_4GRID,
    IMG_02_WAREHOUSE_PACKING,
)

ZALO_S2_COLLAB_PACK: tuple[Path, ...] = (
    IMG_09_4HERO_CATALOG,
    IMG_06_PROOF_KOC_BOOST,
)

ZALO_VIP_EXTRA_PACK: tuple[Path, ...] = (
    IMG_01_WAREHOUSE_SHELVES,
    IMG_03_WAREHOUSE_SCANNER,
    IMG_04_PROOF_30D_SALES,
    IMG_05_PROOF_GMVMAX_ADS,
)

S2_COLLAB_VISUAL_TRIGGERS: tuple[str, ...] = (
    "xem trước", "xem sản phẩm", "xem mẫu", "cho xem", "gửi hình", "gửi ảnh", "hình ảnh",
    "sản phẩm mẫu", "có những mã nào", "mã nào", "mặt hàng", "sản phẩm gì", "link sp", "xem thử",
    "hoa hồng", "xin mẫu", "nhận mẫu", "gửi mẫu", "mẫu miễn phí", "mẫu free", "sample",
    "gửi link", "xin link", "hợp tác", "bơm ads", "chạy ads", "gmv max", "kịch bản",
)


def plan_zalo_trust_images(
    stage: str,
    trigger_text: str,
    state: dict,
    zkey: str,
    force: bool = False,
) -> tuple[str, list[Path]]:
    """Determine which Boss-approved Zalo Trust Pack bundle to send (max 2 images per turn, strict dedup).

    Returns `(bucket_key, [existing_image_paths])`.
      - bucket_key == "trust_pack_s1_sent"  -> S1 trust pack ([图7 4宫格, 图2 大仓打包])
      - bucket_key == "catalog_poster_sent" -> S2 collab pack ([图9 4品免费样卡, 图6 单条KOC投流战绩])
      - bucket_key == ""                    -> send nothing this turn
    """
    if not zkey:
        return "", []

    s1_sent: dict = state.setdefault("trust_pack_s1_sent", {})
    s2_sent: dict = state.setdefault("catalog_poster_sent", {})
    low = (trigger_text or "").lower()

    # Never send images during S0/S1_ICEBREAK or S5_NURTURE unless forced
    if not force and stage in ("S0", "S1_ICEBREAK", "S5_NURTURE"):
        return "", []

    # Priority 1: S3/S4 collab/sample stage -> S2 Collab Pack ([图9 选品卡, 图6 单条KOC投流战绩])
    if force or stage in ("S3_SOFT_VALUE", "S4_COLLAB_CLOSE"):
        wants_collab_visual = force or stage == "S4_COLLAB_CLOSE" or any(k in low for k in S2_COLLAB_VISUAL_TRIGGERS)
        if wants_collab_visual and zkey not in s2_sent:
            imgs = [p for p in ZALO_S2_COLLAB_PACK if p.exists()]
            if not imgs and LEGACY_CATALOG_FALLBACK.exists():
                imgs = [LEGACY_CATALOG_FALLBACK]
            if imgs:
                return "catalog_poster_sent", imgs

    # Priority 2: S2_RAPPORT (creator responded after icebreaker) OR S3 fallback if S1 not yet sent -> S1 Trust Pack ([图7, 图2])
    if stage in ("S2_RAPPORT", "S3_SOFT_VALUE") and zkey not in s1_sent:
        imgs = [p for p in ZALO_S1_TRUST_PACK if p.exists()]
        if imgs:
            return "trust_pack_s1_sent", imgs

    return "", []


def send_tiktok_im_safe_image(page, img_path: Path | None = None) -> bool:
    """Attach ONLY our TikTok-compliant single safe card (0 Zalo / 0 phone / 0 QR) in an active Affiliate IM thread.

    Gracefully returns False if the Seller IM UI does not expose an image upload control so text flow never breaks.
    """
    target = img_path or IMG_08_TIKTOK_IM_SAFE
    if not target.exists():
        return False
    try:
        # Path 1: Direct hidden file input in Seller Affiliate IM toolbar
        f_inp = page.locator("input[type='file'][accept*='image'], input[type='file']").first
        if f_inp.count() > 0:
            f_inp.set_input_files(str(target))
            page.wait_for_timeout(2000)
            # Some TikTok IM versions auto-send on upload; others expose a Send/Confirm button
            for sel in (
                "button:has-text('发送')",
                "button:has-text('Send')",
                "button:has-text('确认')",
            ):
                btn = page.locator(sel).last
                if btn.count() > 0 and btn.is_visible() and not btn.is_disabled():
                    try:
                        btn.click(force=True, timeout=2500)
                        page.wait_for_timeout(1200)
                    except Exception:
                        pass
                    break
            return True

        # Path 2: Click image toolbar icon via file chooser
        for icon_sel in (
            "[aria-label*='图片']",
            "[aria-label*='image' i]",
            "[title*='图片']",
            "[title*='Image' i]",
            "button:has(svg[class*='image' i])",
        ):
            ico = page.locator(icon_sel).first
            if ico.count() > 0 and ico.is_visible():
                with page.expect_file_chooser(timeout=5000) as fc_info:
                    ico.click(force=True)
                fc_info.value.set_files(str(target))
                page.wait_for_timeout(2000)
                return True
    except Exception as exc:
        print(f"  [TIKTOK IM IMAGE WARN] {target.name}: {exc}", flush=True)
    return False
