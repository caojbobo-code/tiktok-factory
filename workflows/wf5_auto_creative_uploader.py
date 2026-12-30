#!/usr/bin/env python3
"""
Workflow 5: Zero-Popup Local Playwright Creative Assets Auto-Uploader (本机零弹窗全自动传「创意作品」).

Uses the boss's persistent local Chrome/Edge profile (`config/seller_browser_profile/`, shared with WF2 & WF3)
so approved videos from `config/gmvmax_publish_queue.json` are uploaded directly into TikTok Shop VN
`店铺广告 -> 创意作品` (dark-post mode: public TikTok profile display OFF) with ZERO built-in browser popups!

Strict safety rules:
- NEVER touches recharge/payment pages.
- NEVER bypasses login or CAPTCHAs: if login or verification appears, pauses cleanly and notifies the boss.
- Atomically marks every confirmed uploaded video (`status="uploaded"`) in `config/gmvmax_publish_queue.json`
  so zero videos are ever double-uploaded.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock
import codex_isolation_guard as codex_guard
PROFILE_DIR = ROOT / "config/seller_browser_profile"
QUEUE_PATH = ROOT / "config/gmvmax_publish_queue.json"
STATE_PATH = ROOT / "config/wf5_uploader_state.json"
CHANNEL_ACCOUNTS_PATH = ROOT / "config/channel_accounts.json"


def _resolve_channel_account(alias: str) -> dict:
    """Resolve optional linked Official/Marketing TikTok channel account from `config/channel_accounts.json`."""
    if not CHANNEL_ACCOUNTS_PATH.exists():
        return {"alias": alias or "official_shop", "tiktok_handle": "", "role": "official"}
    try:
        cfg = json.loads(CHANNEL_ACCOUNTS_PATH.read_text(encoding="utf-8"))
        want = (alias or cfg.get("default_account") or "official_shop").strip()
        for acc in (cfg.get("accounts") or []):
            if str(acc.get("alias") or "").strip() == want:
                return acc
    except Exception:
        pass
    return {"alias": alias or "official_shop", "tiktok_handle": "", "role": "official"}

CREATIVE_URL = (
    "https://seller-vn.tiktok.com/ads-creation/manage-analyze"
    "?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video"
)

# Live Kim Cát Tâm Điện SKU -> (product_id, rotated high-CTR Vietnamese ad captions <= 95 chars)
SKU_PRODUCT_MAP: dict[str, dict] = {
    "laptop_stand_mini_vn": {
        "product_id": "1738967337902704014",
        "name_zh": "迷你折叠笔记本支架",
        "caption_vi": "Giá đỡ laptop mini gấp gọn 7mm, nâng 8-13 độ thoáng nhiệt, gọn nhẹ #giadolaptop #phukien",
        "captions_vi": [
            "Giá đỡ laptop mini gấp gọn 7mm, nâng 8-13 độ thoáng nhiệt, gọn nhẹ #giadolaptop #phukien",
            "Gõ laptop hết đau cổ mỏi vai nhờ bộ chân kê mini 7mm siêu mỏng tản nhiệt #setup #laptop",
            "Dán đáy laptop mang đi học đi làm siêu gọn, combo 2 đôi giảm sâu hôm nay #gochoctap #tech",
            "Máy tính nóng quạt kêu to? Kê ngay chân nâng tản nhiệt 7mm hợp kim chắc chắn #phukienlaptop",
            "Phụ kiện setup bàn làm việc dưới 50k mà dân văn phòng nào cũng nên có #vanphong #decor",
            "Gấp phẳng 7mm bỏ túi balo không cộm, chống trượt gõ cực êm tay #sinhvien #reviewcongnghe",
        ],
    },
    "eagle_nail_clipper_vn": {
        "product_id": "1738967389046670734",
        "name_zh": "25度鹰嘴脚趾甲钳",
        "caption_vi": "Kềm cắt khóe móng chân mũi đại bàng 25 độ thép không gỉ cắt êm #kemcatmong #chamsocmong",
    },
    "usb_mini_nightlight_vn": {
        "product_id": "1738967460431103374",
        "name_zh": "USB迷你LED小夜灯",
        "caption_vi": "Đèn ngủ LED mini cắm cổng USB nhỏ gọn ánh sáng dịu mắt siêu tiện #denngumini #giadung",
    },
    "oval_face_sponge_vn": {
        "product_id": "1738967422904927630",
        "name_zh": "椭圆带手带洗脸扑",
        "caption_vi": "Bọt biển rửa mặt oval có quai cầm, lỗ xốp siêu mịn tạo bọt êm da #botbienruamat #lamdep",
        "captions_vi": [
            "Bọt biển rửa mặt oval có quai cầm, lỗ xốp siêu mịn tạo bọt êm da #botbienruamat #lamdep",
            "Rửa mặt bằng tay không sạch hết kem chống nắng đâu! Thử ngay bọt biển có quai này #skincare",
            "Bọt biển tạo bọt dày mịn êm da nhạy cảm, combo 3 màu xinh xỉu giá hời #chamsocda #ruamat",
            "Có quai đeo ngón tay rửa mặt siêu tiện không rơi, xả nước sạch bọt khô nhanh #lamdep",
            "Bí quyết làm sạch sâu lỗ chân lông mỗi sáng chỉ từ 17k, combo 3 miếng 39k siêu tiết kiệm #beauty",
            "Bọt biển rửa mặt mềm như mây không rát da, chị em skincare nhất định phải thử #reviewmypham",
        ],
    },
    "dishcloth_zero_vn": {
        "product_id": "1738679748299097486",
        "name_zh": "不沾油加厚钢丝洗碗布(主链)",
        "caption_vi": "Khăn rửa bát lưới bạc không dính dầu mỡ, cọ sạch nồi chảo không trầy #khanruabat #giadung",
        "captions_vi": [
            "Khăn rửa bát lưới bạc không dính dầu mỡ, cọ sạch nồi chảo không trầy #khanruabat #giadung",
            "Đừng dùng miếng rửa chén cũ hôi mùi nữa! Đổi sang khăn lưới bạc xả nước trôi dầu ngay #bep",
            "Rửa chảo chống dính sạch bong không xước, lưới bạc 1 lớp bền chắc không đau tay #khanruachen #noitro",
            "Combo 20 miếng dùng cả năm cực tiết kiệm, treo lên khô nhanh sạch khuẩn #giadungthongminh",
            "Nồi cháy khét cọ nhẹ là sạch! Khăn lưới bạc viền may chắc chắn không bung sợi #meovatnhabep",
            "Deal hời hôm nay mua combo 10-20 khăn lưới bạc rửa chén freeship tận nhà #sandeal #taphoa",
        ],
    },
    "dishcloth_race2_vn": {
        "product_id": "1738988477305685390",
        "name_zh": "不沾油加厚钢丝洗碗布(赛马2链)",
        "caption_vi": "Chà 1 đường sạch bong dầu mỡ không xước chảo chống dính! Combo 10-20 miếng siêu hời #khanruabat #bep",
        "captions_vi": [
            "Chà 1 đường sạch bong dầu mỡ không xước chảo chống dính! Combo 10-20 miếng siêu hời #khanruabat #bep",
            "Giẻ rửa bát cũ ẩm mốc đầy vi khuẩn? Đổi ngay khăn lưới bạc xả nước trôi sạch dầu #giadung #noitro",
            "Combo 20 khăn lưới bạc dùng cả năm chỉ 34k! Cọ nồi cháy sạch tinh không đau tay #sandeal #review",
            "Test trực tiếp trên chảo chống dính không trầy 1 vết! Viền may 1 lớp siêu bền #khanruachen #meovat",
            "Xả dưới vòi nước trôi sạch dầu mỡ trong 3 giây, treo lên khô ngay không hôi #giadungthongminh",
            "Chị em nội trợ săn rần rần: 10 miếng 19k, 20 miếng 34k kho Bình Dương giao nhanh #taphoa #chotdon",
        ],
    },
    "bathroom_magic_eraser_vn": {
        "product_id": "1739046218178463118",
        "name_zh": "浴室玻璃水垢魔力清洁擦 V4",
        "caption_vi": "Miếng mút nhám 2 mặt tẩy cặn canxi vách kính nhà tắm chỉ cần nước sạch #giadung #nhatam",
        "captions_vi": [
            "Miếng mút nhám 2 mặt tẩy cặn canxi vách kính nhà tắm chỉ cần nước sạch #giadung #nhatam",
            "Vách kính phòng tắm mờ đục ố trắng? Nhúng nước chà nhẹ 3 giây trong veo không trầy #vesinh",
            "Không cần hóa chất mùi hắc! Mút nhám lõi xốp xanh chà sạch vòi sen inox sáng bóng #donnha",
            "Combo 2 miếng 37k, bộ 3 miếng 49k dùng cả năm cho kính, gương và vòi inox #sandeal",
            "Bí quyết giữ nhà tắm sáng như khách sạn chỉ từ 17.9k, sẵn kho Bình Dương giao nhanh #meovat",
            "Mút tẩy cặn canxi hai mặt nhám mịn không làm xước kính cường lực, chị em săn ngay #taphoa",
        ],
    },
    "eyebrow_razor_fulltest": {
        "product_id": "1738703397814371726",
        "name_zh": "淡紫色双头修眉刀",
        "caption_vi": "Dao tỉa lông mày 2 đầu kèm lược chải an toàn gọn nhẹ dễ dùng #daotialongmay #lamdep",
        "captions_vi": [
            "Dao tỉa lông mày 2 đầu kèm lược chải an toàn gọn nhẹ dễ dùng #daotialongmay #lamdep",
            "Mới tập tỉa mày sợ xước da? Dao lưới bảo vệ siêu an toàn cạo êm ru #tialongmay #makeup",
            "2 đầu tiện lợi vừa tỉa dáng mày sắc nét vừa cạo lông tơ mịn da #lamdep #goclamdep",
            "Màu tím pastel siêu xinh có nắp đậy mang theo túi makeup gọn gàng #mypham #reviewlamdep",
            "Combo 2 cây dao tỉa mày lưới an toàn giá siêu hời, chị em chốt nhanh #sandeal #beauty",
            "Tỉa gọn lông mày tại nhà 30 giây vào form chuẩn salon không đau rát #huongdanmakeup #xuhuong",
        ],
    },
    "nano_hair_remover_vn": {
        "product_id": "1739227277968115086",
        "name_zh": "#N8 纳米玻璃脱毛器",
        "caption_vi": "Đá tẩy lông thủy tinh Nano xoay nhẹ sạch lông không đau rát mịn da tức thì #taylong #lamdep",
        "captions_vi": [
            "Đá tẩy lông thủy tinh Nano xoay nhẹ sạch lông không đau rát mịn da tức thì #taylong #lamdep",
            "Không cần cạo hay wax đau rát! Đá Nano chà nhẹ 30 giây da chân tay láng mịn #chamsocda",
            "Bí quyết mặc váy tự tin không lo lông rậm hay thâm sạm, tái sử dụng lâu dài #reviewlamdep",
        ],
    },
    "volume_magic_comb_vn": {
        "product_id": "1739046694427854222",
        "name_zh": "#06 透灰双层高颅顶魔力梳",
        "caption_vi": "Lược tạo phồng chân tóc 2 tầng thần thánh chải 3 giây bồng bềnh chuẩn salon #taophongtoc #lamdep",
        "captions_vi": [
            "Lược tạo phồng chân tóc 2 tầng thần thánh chải 3 giây bồng bềnh chuẩn salon #taophongtoc #lamdep",
            "Tóc mỏng xẹp đỉnh đầu thử ngay lược 2 tầng chải đâu phồng đó không cần máy kẹp nhiệt #toctep",
            "Răng lược êm không rối tóc, tạo độ phồng tự nhiên cả ngày dài chỉ từ 44K #chamsocda #lamdeptoc",
        ],
    },
    "pu_lotion_applicator_vn": {
        "product_id": "1739046736000812430",
        "name_zh": "#04 纯色防水PU身体乳涂抹扑",
        "caption_vi": "Mút PU cỡ đại 10x15cm thoa kem dưỡng thể chống nắng đều mịn không hút kem dính tay #bodycare",
        "captions_vi": [
            "Mút PU cỡ đại 10x15cm thoa kem dưỡng thể chống nắng đều mịn không hút kem dính tay #bodycare",
            "Bôi kem body không bết dính tay, tiết kiệm kem gấp đôi nhờ miếng mút PU chống thấm #duongda",
            "Bản cỡ đại có quai đeo tay cầm siêu êm, tán kem chống nắng toàn thân 30 giây xong #lamdep",
        ],
    },
    "crevice_brush_vn": {
        "product_id": "1739046797641680270",
        "name_zh": "#14 合金夹条硬毛缝隙清洁刷",
        "caption_vi": "Bàn chải cọ khe hở lông cứng nẹp hợp kim 23cm chà sạch ron gạch ray cửa sổ bếp #giadung #donnha",
        "captions_vi": [
            "Bàn chải cọ khe hở lông cứng nẹp hợp kim 23cm chà sạch ron gạch ray cửa sổ bếp #giadung #donnha",
            "Khe gạch nhà tắm đóng rêu đen? Chà 1 đường bằng bàn chải lông cứng nẹp hợp kim sạch bong #vesinh",
            "Combo 3-10 cây bàn chải cọ khe dùng cả nhà siêu bền chỉ từ 24.9K kho Bình Dương #sandeal",
        ],
    },
    "peeler_stainless_y_vn": {
        "product_id": "1739412889486132622",
        "name_zh": "#07 加厚不锈钢宽口Y字削皮刀",
        "caption_vi": "Dao bào gọt vỏ rau củ inox nguyên khối chữ Y bản rộng 5.3cm sắc bén không gỉ #dobep #giadung",
        "captions_vi": [
            "Dao bào gọt vỏ rau củ inox nguyên khối chữ Y bản rộng 5.3cm sắc bén không gỉ #dobep #giadung",
            "Gọt dưa leo khoai tây mỏng đều không nát quả, inox đúc liền khối rửa 5 giây sạch #noitro",
            "Combo 2 dao bào inox chữ Y riêng rau củ & trái cây sale 50% kho Bình Dương giao nhanh #sandeal",
        ],
    },
}

# Legacy in-transit hold set (blocks unverified legacy WF17B outputs; Video Factory V2 `05_approved_ready` files
# with `00_sku_truth/<sku>/truth.json` -> `in_stock: true` are explicitly unlocked once warehouse arrival is confirmed!)
IN_TRANSIT_HOLD_SKUS: set[str] = {
    "nano_hair_remover_vn",
    "volume_magic_comb_vn",
    "pu_lotion_applicator_vn",
    "crevice_brush_vn",
    "peeler_stainless_y_vn",
}


def is_in_transit_hold_sku(sku: str, file_path: str = "") -> bool:
    s = str(sku or "").strip().lower()
    if s not in IN_TRANSIT_HOLD_SKUS:
        return False
    # If explicitly passing a Video Factory V2 visual-agent-approved MP4, verify V2 `truth.json` `in_stock == true`!
    fp = str(file_path or "").replace("\\", "/").lower()
    if fp and ("tk_video_factory_v2" in fp) and (f"/05_approved_ready/{s}/" in fp):
        truth_p = Path(r"E:\TK_Video_Factory_V2\00_sku_truth") / s / "truth.json"
        if truth_p.exists():
            try:
                if bool(json.loads(truth_p.read_text(encoding="utf-8-sig")).get("in_stock")):
                    return False
            except Exception:
                pass
    return True


DEFAULT_FOCUS_SKUS = [
    "dishcloth_zero_vn",
    "oval_face_sponge_vn",
    "laptop_stand_mini_vn",
    "eyebrow_razor_fulltest",
    "bathroom_magic_eraser_vn",
]

# L0 HARD ISOLATION: NEVER upload C-shop E-drive reserve vault files into B-shop Ads Creative Works!
FORBIDDEN_UPLOAD_PATH_TOKENS = (
    "07_c_shop_gocnha_reserve_vault",
    "c_vault_",
)


def is_forbidden_c_vault_path(file_path: str) -> bool:
    low = str(file_path or "").replace("\\", "/").lower()
    return any(tok in low for tok in FORBIDDEN_UPLOAD_PATH_TOKENS)

LEGACY_UPLOADED_PREFIXES = (
    "oval_face_sponge_vn_v0007_",
    "oval_face_sponge_vn_v0012_",
    "oval_face_sponge_vn_v0014_",
    "oval_face_sponge_vn_v0016_",
    "oval_face_sponge_vn_v0020_",
    "oval_face_sponge_vn_v0021_",
    "dishcloth_zero_vn_v0025_",
    "dishcloth_zero_vn_v0027_",
    "dishcloth_zero_vn_v0028_",
    "dishcloth_zero_vn_v0030_",
)


def _detect_browser_channel() -> str | None:
    if Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe").exists():
        return "chrome"
    if Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe").exists():
        return "chrome"
    if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists():
        return "msedge"
    return None


def _load_queue() -> dict:
    if not QUEUE_PATH.exists():
        return {"items": []}
    try:
        q = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        return {"items": q} if isinstance(q, list) else q
    except Exception:
        return {"items": []}


def _save_queue(q: dict):
    """Merge-safe atomic save so concurrent WF17B/WF4 enqueues are NEVER clobbered by WF5."""
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if QUEUE_PATH.exists():
        try:
            disk = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
            disk_items = disk if isinstance(disk, list) else (disk.get("items") or [])
            cur_items = q.setdefault("items", [])
            seen_keys = {(it.get("file") or it.get("path")) for it in cur_items if isinstance(it, dict)}
            for dit in disk_items:
                if isinstance(dit, dict):
                    k = dit.get("file") or dit.get("path")
                    if k and k not in seen_keys:
                        cur_items.append(dit)
                        seen_keys.add(k)
        except Exception:
            pass
    tmp = QUEUE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, QUEUE_PATH)


def _save_state(st: dict):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def sync_approved_to_queue() -> dict:
    """Ensure all approved videos across active SKUs are present in `config/gmvmax_publish_queue.json`."""
    q = _load_queue()
    items = q.setdefault("items", [])
    existing_paths = {it.get("path") for it in items if isinstance(it, dict)}

    for sku in SKU_PRODUCT_MAP:
        mp = ROOT / "products" / sku / "output" / "_output_meta.json"
        if not mp.exists():
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for fn, v in sorted(meta.items()):
            if isinstance(v, dict) and v.get("status") == "approved":
                fp = str((ROOT / "products" / sku / "output" / fn).resolve())
                if Path(fp).exists() and fp not in existing_paths:
                    items.append({
                        "sku": sku,
                        "file": fn,
                        "path": fp,
                        "status": "ready_to_upload",
                        "added_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    })
                    existing_paths.add(fp)

    for it in items:
        fn = it.get("file", "")
        if any(fn.startswith(p) for p in LEGACY_UPLOADED_PREFIXES):
            it["status"] = "uploaded"

    _save_queue(q)
    return q


def _wait_for_login(page, max_wait_s: int = 240) -> bool:
    t0 = time.time()
    warned = False
    while time.time() - t0 < max_wait_s:
        url = (page.url or "").lower()
        if "login" not in url and "account/login" not in url and "verify" not in url:
            try:
                if page.get_by_text("创意作品").first.is_visible(timeout=2500) or page.locator("button:has-text('添加')").first.is_visible(timeout=1500):
                    return True
            except Exception:
                pass
        if not warned:
            print(
                "[WF5 等待登录/验证] 请先双击运行 d:\\tk视频工作站\\一键登录商家后台_供WF2WF3复用.bat "
                "或在弹出窗口登录一次 Kim Cát Tâm Điện（绝不绕过验证码），登录后将自动继续...",
                flush=True,
            )
            warned = True
        time.sleep(4)
    return False


def _has_captcha(page) -> bool:
    try:
        for sel in (
            "iframe[src*='captcha']",
            "div[id*='captcha']",
            "text=请完成安全验证",
            "text=Verify to continue",
        ):
            if page.locator(sel).first.is_visible(timeout=500):
                return True
    except Exception:
        pass
    return False


def _upload_one_batch(page, sku: str, info: dict, batch_items: list[dict], public_profile: bool = False, account_alias: str = "") -> bool:
    pid = info["product_id"]
    first_item = batch_items[0] or {}
    eff_alias = account_alias or str(first_item.get("target_account") or "").strip()
    acc_info = _resolve_channel_account(eff_alias)
    target_handle = str(acc_info.get("tiktok_handle") or "").strip().lstrip("@")
    # 1-to-1 Unique Caption Rule: prefer per-video bilingual caption from WF17 / 30-day dedup ledger!
    caption = str(first_item.get("caption_vi") or "").strip()
    caption_zh = str(first_item.get("caption_zh") or "").strip()
    if not caption:
        try:
            sys.path.insert(0, str(ROOT / "engine"))
            import caption_dedup_ledger as _cdl
            _c = _cdl.generate_unique_bilingual_caption(
                sku,
                str(first_item.get("archetype") or "H02_INSTANT_WIPE"),
                str(first_item.get("file") or ""),
                reserve=True,
            )
            caption = _c["caption_vi"]
            caption_zh = _c["caption_zh"]
            first_item["caption_vi"] = caption
            first_item["caption_zh"] = caption_zh
        except Exception:
            pool = info.get("captions_vi") or [info["caption_vi"]]
            seed_key = str(first_item.get("file") or time.time())
            caption = pool[sum(ord(ch) for ch in seed_key) % len(pool)][:98]
    caption = caption[:98]
    files = [it["path"] for it in batch_items]
    zh_tag = f" | 中译: {caption_zh[:42]}" if caption_zh else ""
    print(f"  [WF5 上传批次] {info['name_zh']} ({pid}) | {len(files)} 条成片 | 专属文案: {caption[:45]}{zh_tag}", flush=True)

    # Always load Creative Assets page cleanly before every batch to avoid stale modal/file-input state from previous batch
    page.goto(CREATIVE_URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(3000)

    if _has_captcha(page):
        print("  [安全暂停] 检测到平台验证弹窗，停止自动操作并等待人工处理。", flush=True)
        return False

    # Close any leftover modal
    try:
        done_btn = page.get_by_role("button", name="完成")
        if done_btn.first.is_visible(timeout=1000):
            done_btn.first.click()
            page.wait_for_timeout(800)
    except Exception:
        pass

    # 1) Click "+ 添加" -> menuitem "上传视频"
    add_btn = page.locator("button:has-text('添加')").first
    add_btn.wait_for(state="visible", timeout=20000)
    add_btn.click()
    upload_item = page.get_by_role("menuitem", name="上传视频").first
    upload_item.wait_for(state="visible", timeout=10000)
    upload_item.click()
    page.wait_for_timeout(1200)

    # 2) Select product ID & click 下一步
    sel_prod = page.get_by_role("button", name="选择商品").first
    sel_prod.wait_for(state="visible", timeout=15000)
    sel_prod.click()
    search_input = page.get_by_placeholder("搜索商品名称或 ID").first
    search_input.wait_for(state="visible", timeout=10000)
    search_input.fill(pid)
    page.wait_for_timeout(1200)
    opt = page.get_by_role("option").filter(has_text=pid).first
    opt.wait_for(state="visible", timeout=10000)
    opt.click()
    page.wait_for_timeout(600)
    page.get_by_role("button", name="下一步").first.click()
    page.wait_for_timeout(1200)

    # 3) Step 1 of 3: Attach MP4 files (ZERO built-in browser popup! Fallback to direct input[type=file] if chooser stalls)
    dropzone = page.get_by_text("拖拽文件到此处，或点击上传").first
    dropzone.wait_for(state="visible", timeout=15000)
    try:
        with page.expect_file_chooser(timeout=15000) as fc_info:
            dropzone.click()
        fc_info.value.set_files(files, timeout=60000)
    except Exception:
        fi = page.locator("input[type='file']").first
        fi.set_input_files(files, timeout=60000)
    print(f"    -> 已选定 {len(files)} 个本地 MP4，等待前端校验...", flush=True)

    # Wait for 下一步 button to become enabled
    next_btn = page.get_by_role("button", name="下一步").last
    enabled = False
    for _ in range(45):
        try:
            if next_btn.is_visible() and not next_btn.is_disabled():
                enabled = True
                break
        except Exception:
            pass
        page.wait_for_timeout(1000)
    if not enabled:
        print("  [WARN] 等待视频校验超时，跳过本批次。", flush=True)
        return False
    next_btn.click()
    print("    -> 校验通过，正在上传至 TikTok Shop 服务器...", flush=True)

    # 4) Step 3: Wait for all files to finish uploading -> click 确定
    confirm_btn = page.get_by_role("button", name="确定").last
    uploaded_ok = False
    for sec in range(180):
        try:
            if confirm_btn.is_visible() and not confirm_btn.is_disabled():
                uploaded_ok = True
                break
        except Exception:
            pass
        if sec % 15 == 14:
            print(f"    -> 上传中 ({sec + 1}s)...", flush=True)
        page.wait_for_timeout(1000)
    if not uploaded_ok:
        print("  [WARN] 上传至服务器超时 (180s)，跳过本批次。", flush=True)
        return False
    confirm_btn.click()
    page.wait_for_timeout(1500)

    # 5) Final Details: Caption + Dark-Post (Public Profile OFF) + Apply to all ON -> 保存
    cap_box = page.get_by_placeholder("输入广告创意文案").first
    cap_box.wait_for(state="visible", timeout=15000)

    # Ensure "应用于所有上传的视频" switch is ON when >1 video
    if len(files) > 1:
        try:
            sw = page.get_by_role("switch").first
            if sw.is_visible() and sw.get_attribute("aria-checked") == "false":
                sw.click()
                page.wait_for_timeout(300)
        except Exception:
            pass

    # Toggle "在公开的 TikTok 主页显示": ON for curated elite WF17 videos (organic likes/comments!), OFF for dark-post ads
    try:
        pub_row = page.locator("label:has-text('在公开的 TikTok 主页显示'), div:has-text('在公开的 TikTok 主页显示')").last
        pub_cb = pub_row.locator("input[type='checkbox']").first
        if pub_cb.count() > 0:
            if public_profile and not pub_cb.is_checked():
                pub_cb.check(force=True)
                page.wait_for_timeout(300)
                print("    -> 已开启「在公开的 TikTok 主页显示」（同步吃自然流点赞评论背书！）", flush=True)
            elif (not public_profile) and pub_cb.is_checked():
                pub_cb.uncheck(force=True)
                page.wait_for_timeout(300)
    except Exception:
        pass

    # Optional Multi-Channel Account Selection (Boss's 2-3 VN lifestyle 0%-commission Marketing accounts!)
    if target_handle:
        try:
            acc_sel = page.locator("div:has-text('TikTok 账号'), div:has-text('TikTok account')").locator("div[role='combobox'], button, input").first
            if acc_sel.is_visible(timeout=2000):
                acc_sel.click()
                page.wait_for_timeout(600)
                opt_acc = page.locator(f"li:has-text('{target_handle}'), div[role='option']:has-text('{target_handle}')").first
                if opt_acc.is_visible(timeout=3000):
                    opt_acc.click()
                    page.wait_for_timeout(400)
                    print(f"    -> 已切换渠道发布账号: @{target_handle} ({acc_info.get('alias')})", flush=True)
        except Exception as acc_exc:
            print(f"    -> [渠道号切换提示] 未找到 @{target_handle} 下拉项（使用默认主号）: {acc_exc}", flush=True)

    cap_box.fill(caption)
    page.wait_for_timeout(800)

    save_btn = page.get_by_role("button", name="保存").last
    for _ in range(15):
        if not save_btn.is_disabled():
            break
        page.wait_for_timeout(500)
    save_btn.click()

    # 6) Verify 视频上传成功
    page.get_by_text("视频上传成功").first.wait_for(state="visible", timeout=45000)
    print(f"  [SUCCESS ✅] {info['name_zh']} 批次 {len(files)} 条 -> 视频上传成功！", flush=True)

    # Dismiss completion dialog cleanly
    try:
        done_btn = page.get_by_role("button", name="完成").first
        if done_btn.is_visible(timeout=3000):
            done_btn.click()
            page.wait_for_timeout(1000)
    except Exception:
        page.goto(CREATIVE_URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2000)
    return True


def run_uploader(
    skus: list[str] | None = None,
    batch_size: int = 10,
    max_per_sku: int = 20,
    include_razor: bool = False,
    headless: bool = False,
    login_wait_s: int = 180,
    public_profile: bool = False,
    cdp_port: int = 9222,
    account_alias: str = "",
) -> dict:
    from playwright.sync_api import sync_playwright

    q = sync_approved_to_queue()
    items = q.get("items") or []
    allowed_skus = set(skus) if skus else set(DEFAULT_FOCUS_SKUS)
    if include_razor:
        allowed_skus.add("eyebrow_razor_fulltest")

    # Group pending items by SKU
    by_sku: dict[str, list[dict]] = {}
    for it in items:
        s = it.get("sku", "")
        fp = str(it.get("path", "") or "")
        if s not in allowed_skus or s not in SKU_PRODUCT_MAP:
            continue
        if is_in_transit_hold_sku(s, fp):
            continue
        if is_forbidden_c_vault_path(fp):
            continue
        if it.get("status") == "ready_to_upload" and Path(fp).exists():
            by_sku.setdefault(s, []).append(it)

    pending_total = sum(min(len(v), max_per_sku) for v in by_sku.values())
    print(
        f"=== 🚀 WF5 本机零弹窗「创意作品」自动上传启动 | 待传={pending_total}条 | 分布={{ {', '.join(f'{k}:{len(v)}' for k,v in by_sku.items())} }} ===",
        flush=True,
    )
    if pending_total == 0:
        _save_state({"status": "idle", "uploaded_last_run": 0, "pending": 0, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")})
        return {"ok": True, "uploaded": 0, "message": "暂无待上传成片"}

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    channel = _detect_browser_channel()
    uploaded_total = 0
    errors: list[str] = []

    with acquire_cdp_lock("WF5", wait_timeout_s=600, port=cdp_port):
        # Re-read queue AFTER acquiring lock so queued/waiting WF5 instances NEVER double-upload!
        q = sync_approved_to_queue()
        items = q.get("items") or []
        by_sku = {}
        for it in items:
            s = it.get("sku", "")
            fp = str(it.get("path", "") or "")
            if s not in allowed_skus or s not in SKU_PRODUCT_MAP:
                continue
            if is_in_transit_hold_sku(s, fp):
                continue
            if is_forbidden_c_vault_path(fp):
                continue
            if it.get("status") == "ready_to_upload" and Path(fp).exists():
                by_sku.setdefault(s, []).append(it)
        if not by_sku:
            print("=== ℹ️ WF5 拿到锁后队列已被前序批次清空，直接安全退出（0 重复上传） ===", flush=True)
            _save_state({"status": "idle", "uploaded_last_run": 0, "pending": 0, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")})
            return {"ok": True, "uploaded": 0, "message": "队列已被前序批次清空"}
        with sync_playwright() as p:
            launch_kwargs = dict(
                user_data_dir=str(PROFILE_DIR),
                headless=headless,
                viewport={"width": 1366, "height": 860},
                args=["--disable-blink-features=AutomationControlled", "--start-maximized", f"--remote-debugging-port={cdp_port}"],
            )
            if channel:
                launch_kwargs["channel"] = channel
            attached = False
            try:
                # Close any stale leftover manage-analyze tabs on target CDP port via raw HTTP so connect_over_cdp never hangs!
                import urllib.request as _ur
                _tabs = json.loads(_ur.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=3).read())
                _pages = [t for t in _tabs if t.get("type") == "page"]
                for _t in _pages:
                    if "manage-analyze" in (_t.get("url") or "") and len(_pages) > 1:
                        try:
                            _ur.urlopen(f"http://127.0.0.1:{cdp_port}/json/close/{_t['id']}", timeout=2).read()
                        except Exception:
                            pass
            except Exception:
                pass
            for _cdp_try in range(2):
                try:
                    # Prefer attaching to the boss's already-logged-in Chrome (session cookies survive, zero relaunch)
                    browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
                    ctx = browser.contexts[0]
                    attached = True
                    print(f"[WF5] 已接管老板已登录的专用 Chrome (CDP {cdp_port})", flush=True)
                    break
                except Exception as cdp_err:
                    if _cdp_try == 1:
                        print(f"[WF5 WARN] CDP {cdp_port} 连接失败 ({cdp_err})，尝试独立上下文...", flush=True)
                    else:
                        time.sleep(1.5)
            try:
                if not attached:
                    ctx = p.chromium.launch_persistent_context(**launch_kwargs)
            except Exception as exc:
                msg = f"浏览器 Profile 被占用或启动失败（请先关闭占用 config/seller_browser_profile 的 Chrome 窗口）：{exc}"
                print(f"[ERROR] {msg}", flush=True)
                _save_state({"status": "error", "error": msg, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")})
                return {"ok": False, "uploaded": 0, "error": msg}

            try:
                page = ctx.new_page() if attached else (ctx.pages[0] if ctx.pages else ctx.new_page())
                page.goto(CREATIVE_URL, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(3000)

                if not _wait_for_login(page, max_wait_s=login_wait_s):
                    msg = "未检测到商家后台登录态：请双击 一键登录商家后台_供WF2WF3复用.bat 登录一次 Kim Cát Tâm Điện 后关闭窗口，WF5 即可永久零弹窗自动传片！"
                    print(f"[NEED_LOGIN] {msg}", flush=True)
                    _save_state({"status": "need_login", "error": msg, "pending": pending_total, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")})
                    return {"ok": False, "uploaded": 0, "need_login": True, "error": msg}

                for sku, sku_items in by_sku.items():
                    info = SKU_PRODUCT_MAP[sku]
                    pid_chk = str(info.get("product_id") or "")
                    blk_cx, why_cx = codex_guard.is_codex_protected(pid_chk)
                    # Respect Video Factory V2 dynamic unlock (`05_approved_ready/<sku>/*.mp4` + `truth.json in_stock=true`):
                    # only apply legacy in-transit PID block if ANY queued item is still held by `is_in_transit_hold_sku`.
                    blk_tr, why_tr = codex_guard.is_in_transit_protected(pid_chk)
                    if blk_tr and sku_items and all(not is_in_transit_hold_sku(sku, str(it.get("path") or "")) for it in sku_items):
                        blk_tr, why_tr = False, ""
                    if blk_cx or blk_tr:
                        print(f"  [WF5 ISOLATION SKIP] sku={sku} pid={pid_chk} ({why_cx or why_tr})", flush=True)
                        continue
                    todo = sku_items[:max_per_sku]
                    # 1-to-1 Unique Caption Protection: if items carry individual unique captions, force 1 video/call so TikTok never stamps 1 caption onto multiple videos!
                    has_unique_caps = any(bool(it.get("caption_vi")) for it in todo)
                    eff_batch_size = 1 if has_unique_caps else batch_size
                    # When attached via CDP, Playwright caps each set_files() transfer at 50MB total -> chunk by <= 45MB
                    chunks: list[list[dict]] = []
                    if attached:
                        cur: list[dict] = []
                        cur_bytes = 0
                        max_bytes = 45 * 1024 * 1024
                        for it in todo:
                            sz = Path(it["path"]).stat().st_size if Path(it["path"]).exists() else 0
                            if cur and (cur_bytes + sz > max_bytes or len(cur) >= eff_batch_size):
                                chunks.append(cur)
                                cur = []
                                cur_bytes = 0
                            cur.append(it)
                            cur_bytes += sz
                        if cur:
                            chunks.append(cur)
                    else:
                        chunks = [todo[i : i + eff_batch_size] for i in range(0, len(todo), eff_batch_size)]

                    for bi, chunk in enumerate(chunks, 1):
                        try:
                            auto_pub = public_profile or any(str(it.get("source") or "") == "wf17_hook_elite_studio_v2" for it in chunk)
                            ok = _upload_one_batch(page, sku, info, chunk, public_profile=auto_pub, account_alias=account_alias)
                            if ok:
                                now_str = time.strftime("%Y-%m-%d %H:%M:%S")
                                for it in chunk:
                                    it["status"] = "uploaded"
                                    it["uploaded_at"] = now_str
                                _save_queue(q)
                                uploaded_total += len(chunk)
                                _save_state({
                                    "status": "running",
                                    "last_sku": sku,
                                    "uploaded_last_run": uploaded_total,
                                    "updated_at": now_str,
                                })
                            else:
                                errors.append(f"{sku} batch {bi} paused/skipped")
                                break
                        except Exception as exc:
                            err = f"{sku} batch failed: {exc}"
                            print(f"  [ERROR] {err}", flush=True)
                            errors.append(err)
                            # Reload cleanly before next SKU
                            try:
                                page.goto(CREATIVE_URL, wait_until="domcontentloaded", timeout=30000)
                                page.wait_for_timeout(2000)
                            except Exception:
                                pass
                            break
            finally:
                try:
                    if attached:
                        page.close()
                    else:
                        ctx.close()
                except Exception:
                    pass

    rem = sum(1 for it in (q.get("items") or []) if it.get("status") == "ready_to_upload" and it.get("sku") != "eyebrow_razor_fulltest")
    _save_state({
        "status": "done" if not errors else "partial",
        "uploaded_last_run": uploaded_total,
        "pending": rem,
        "errors": errors,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    print(f"=== ✅ WF5 本轮结束 | 成功零弹窗上传={uploaded_total} 条 | 队列剩余={rem} 条 ===", flush=True)
    if uploaded_total > 0:
        try:
            import disk_janitor
            c_res = disk_janitor.run_cleanup(
                dry_run=False,
                keep_samples=5,
                upload_grace_hours=24,
                reject_days=3,
                include_delisted=False,
                include_sliced_raw=False,
            )
            if c_res.get("freed_mb", 0) > 0:
                print(f"  [Disk Janitor] 上传后自动归档瘦身释放 {c_res['freed_mb']} MB (D: 剩 {c_res['drive_after']['free_gb']} GB)", flush=True)
        except Exception as exc:
            print(f"  [Disk Janitor WARN] {exc}", flush=True)
    return {"ok": len(errors) == 0, "uploaded": uploaded_total, "remaining": rem, "errors": errors}


def main():
    ap = argparse.ArgumentParser(description="Workflow 5: Zero-Popup Local Creative Assets Uploader")
    ap.add_argument("--skus", default="", help="Comma-separated SKU folder names (default: all non-razor active SKUs)")
    ap.add_argument("--batch-size", type=int, default=10, help="Videos per upload batch (max 20, safe default 10)")
    ap.add_argument("--max-per-sku", type=int, default=20, help="Max videos to upload per SKU in one run")
    ap.add_argument("--include-razor", action="store_true", help="Also upload remaining eyebrow_razor_fulltest videos")
    ap.add_argument("--headless", action="store_true", help="Run Chrome headless (only works after initial login)")
    ap.add_argument("--login-wait", type=int, default=120, help="Seconds to wait for login if session expired")
    ap.add_argument("--public-profile", action="store_true", help="Also publish curated elite videos to public TikTok shop profile for organic likes/comments")
    ap.add_argument("--cdp-port", type=int, default=9222, help="Chrome CDP port (default 9222)")
    ap.add_argument("--account", default="", help="Optional linked Official/Marketing TikTok channel account alias from config/channel_accounts.json")
    args = ap.parse_args()
    skus = [s.strip() for s in args.skus.split(",") if s.strip()] or None
    res = run_uploader(
        skus=skus,
        batch_size=max(1, min(20, args.batch_size)),
        max_per_sku=args.max_per_sku,
        include_razor=args.include_razor,
        headless=args.headless,
        login_wait_s=args.login_wait,
        public_profile=args.public_profile,
        cdp_port=args.cdp_port,
        account_alias=args.account,
    )
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
