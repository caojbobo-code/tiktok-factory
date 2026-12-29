#!/usr/bin/env python3
"""
WF24C v2.0: Deep Multi-Page Multi-Country Zero-Paywall Exact-Product Video Discovery Engine.

Discovers 500-1,000+ exact-product video URLs per SKU across 10+ countries/languages:
  - Stage 1: Bing Multi-Page (`first=1, 31, 61, 91`) -> Exact 9:16 TikTok Video URLs
  - Stage 2: Meta Ad Library Deep-Scroll (`keyword_exact_phrase`, VN/US/GB/AU/ID/TH/MY/ALL)
  - Stage 3: Store A Local 43,758-Creative Vault Top-1,200-by-Orders/ROI Extractor (for shared SKUs)

Outputs cleanly merged seeds into `config/wf24b_fastmoss_video_seeds.json` and
`config/wf24b_meta_adlib_seeds.json` for `WF24B` + `WF24D` 500-Raw-Video-Per-SKU Factory.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TIKTOK_SEEDS_PATH = ROOT / "config" / "wf24b_fastmoss_video_seeds.json"
META_SEEDS_PATH = ROOT / "config" / "wf24b_meta_adlib_seeds.json"

DEFAULT_BING_QUERIES: dict[str, list[str]] = {
    "volume_magic_comb_vn": [
        "site:tiktok.com lược tạo phồng chân tóc",
        "site:tiktok.com lược làm phồng tóc",
        "site:tiktok.com lược bán nguyệt tạo phồng",
        "site:tiktok.com lược chải tóc tạo phồng",
        "site:tiktok.com lược răng phân tầng",
        "site:tiktok.com lược nâng chân tóc mái",
        "site:tiktok.com #luoctaophong",
        "site:tiktok.com lược sấy phồng tóc mái",
        "site:tiktok.com hair volume comb root lift",
        "site:tiktok.com curved vented hair brush volume",
        "site:tiktok.com fluffy hair root comb hack",
        "site:tiktok.com volumizing hair brush root lift",
        "site:tiktok.com detangling curved hair brush",
        "site:tiktok.com rib vented hair brush",
        "site:tiktok.com sisir volume rambut akar",
        "site:tiktok.com sisir penambah volume rambut",
        "site:tiktok.com sisir lengkung anti kusut rambut",
        "site:tiktok.com หวีเพิ่มวอลลุ่มผม",
        "site:tiktok.com หวีแปรงโค้ง ยกโคนผม",
        "site:tiktok.com cepillo volumen raiz cabello",
        "site:tiktok.com escova volume raiz cabelo",
        "site:tiktok.com brosse volume racine cheveux",
        "site:tiktok.com volumenbürste haaransatz",
        "site:tiktok.com ボリューム コーム 根元 立ち上げ",
        "site:tiktok.com 뿌리 볼륨 빗 헤어",
        "site:tiktok.com 高颅顶 魔力梳 蓬松梳",
    ],
    "nano_hair_remover_vn": [
        "site:tiktok.com tẩy lông thủy tinh nano",
        "site:tiktok.com cục tẩy lông nano",
        "site:tiktok.com đá tẩy lông nano không đau",
        "site:tiktok.com dụng cụ tẩy lông vật lý nano",
        "site:tiktok.com #taylongnano",
        "site:tiktok.com crystal hair eraser legs",
        "site:tiktok.com crystal hair eraser review",
        "site:tiktok.com crystal hair eraser before after",
        "site:tiktok.com #crystalhaireraser",
        "site:tiktok.com nano glass hair remover painless",
        "site:tiktok.com painless hair removal stone legs",
        "site:tiktok.com magic crystal hair epilator",
        "site:tiktok.com penghilang bulu kristal nano",
        "site:tiktok.com batu penghilang bulu tanpa sakit",
        "site:tiktok.com alat cukur bulu kristal tanpa sakit",
        "site:tiktok.com หินขัดขน นาโน",
        "site:tiktok.com ที่ขัดขน นาโน ไม่เจ็บ",
        "site:tiktok.com borrador de vello cristal nano",
        "site:tiktok.com depilador cristal nano indolor",
        "site:tiktok.com gomme epilatoire cristal",
        "site:tiktok.com kristall haarentferner schmerzfrei",
        "site:tiktok.com epilatore cristallo indolore",
        "site:tiktok.com ナノガラス 脱毛 痛くない",
        "site:tiktok.com 크리스탈 제모기 무통",
        "site:tiktok.com 纳米玻璃 脱毛器 无痛",
    ],
    "pu_lotion_applicator_vn": [
        "site:tiktok.com mút thoa kem body",
        "site:tiktok.com bông thoa kem body",
        "site:tiktok.com mút bôi kem dưỡng thể",
        "site:tiktok.com miếng mút thoa kem chống thấm",
        "site:tiktok.com mút tán kem body không hút kem",
        "site:tiktok.com mút thoa kem body chống thấm pu",
        "site:tiktok.com miếng bôi kem body da pu",
        "site:tiktok.com #mutthoakembody",
        "site:tiktok.com #bongthoakembody",
        "site:tiktok.com body lotion applicator puff",
        "site:tiktok.com body lotion applicator sponge",
        "site:tiktok.com body lotion applicator pad",
        "site:tiktok.com waterproof lotion applicator puff",
        "site:tiktok.com self tan applicator mitt sponge",
        "site:tiktok.com tanning mitt body lotion",
        "site:tiktok.com sunscreen applicator sponge puff",
        "site:tiktok.com #lotionapplicator",
        "site:tiktok.com spons aplikator body lotion",
        "site:tiktok.com puff aplikator lotion badan",
        "site:tiktok.com spons oles body lotion anti serap",
        "site:tiktok.com พัฟทาโลชั่น ทาผิว",
        "site:tiktok.com ฟองน้ำทาโลชั่น ตัว",
        "site:tiktok.com aplicador crema corporal esponja",
        "site:tiktok.com esponja aplicadora hidratante corporal",
        "site:tiktok.com gant applicateur autobronzant creme",
        "site:tiktok.com ボディローション パフ スポンジ",
        "site:tiktok.com 바디로션 퍼프 어플리케이터",
        "site:tiktok.com 身体乳 涂抹扑 粉扑 防水",
    ],
    "bathroom_magic_eraser_vn": [
        "site:tiktok.com mút tẩy cặn canxi kính nhà tắm",
        "site:tiktok.com tẩy cặn canxi vách kính",
        "site:tiktok.com miếng bọt biển tẩy cặn canxi",
        "site:tiktok.com mút nhám tẩy ố vòi sen inox",
        "site:tiktok.com vệ sinh vách kính nhà tắm bị ố",
        "site:tiktok.com #taycancanxi",
        "site:tiktok.com shower glass hard water sponge eraser",
        "site:tiktok.com magic eraser shower glass limescale",
        "site:tiktok.com hard water stains glass door hack",
        "site:tiktok.com emery sponge bathroom faucet cleaning",
        "site:tiktok.com glass water spot remover sponge",
        "site:tiktok.com bersihkan kerak air kaca kamar mandi spons",
        "site:tiktok.com spons ajaib kerak keran air",
        "site:tiktok.com ขัดคราบหินปูนกระจกห้องน้ำ ฟองน้ำ",
        "site:tiktok.com limpiar sarro mampara ducha esponja",
        "site:tiktok.com 鏡 ウロコ取り スポンジ 浴室",
        "site:tiktok.com 욕실 물때 제거 스펀지 거울",
        "site:tiktok.com 浴室 玻璃 水垢擦 魔力擦",
    ],
    "crevice_brush_vn": [
        "site:tiktok.com bàn chải cọ khe hở lông cứng",
        "site:tiktok.com bàn chải chà ron gạch nhà tắm",
        "site:tiktok.com bàn chải cọ khe cửa sổ",
        "site:tiktok.com bàn chải vệ sinh khe bếp",
        "site:tiktok.com #banchaicokhe",
        "site:tiktok.com hard bristle crevice cleaning brush",
        "site:tiktok.com crevice cleaning brush grout window track",
        "site:tiktok.com gap cleaning brush bathroom kitchen",
        "site:tiktok.com #crevicecleaningbrush",
        "site:tiktok.com grout cleaning brush stiff bristle",
        "site:tiktok.com window track cleaning brush hack",
        "site:tiktok.com sikat celah bulu keras kamar mandi",
        "site:tiktok.com sikat nat keramik celah jendela",
        "site:tiktok.com แปรงขัดร่อง แปรงขัดซอก",
        "site:tiktok.com แปรงทำความสะอาดซอกมุม",
        "site:tiktok.com cepillo limpieza ranuras grietas",
        "site:tiktok.com escova limpeza frestas janela",
        "site:tiktok.com brosse nettoyage rainures joints",
        "site:tiktok.com 隙間ブラシ 掃除 窓サッシ",
        "site:tiktok.com 틈새 청소 솔 브러쉬",
        "site:tiktok.com 缝隙刷 硬毛 窗槽 瓷砖缝",
    ],
    "peeler_stainless_y_vn": [
        "site:tiktok.com dao bào gọt vỏ rau củ inox chữ y",
        "site:tiktok.com dao bào inox nguyên khối sắc bén",
        "site:tiktok.com dao nạo gọt vỏ hoa quả inox",
        "site:tiktok.com dụng cụ bào vỏ rau củ chữ y",
        "site:tiktok.com #daobaoraucu",
        "site:tiktok.com stainless steel y peeler vegetable",
        "site:tiktok.com heavy duty y peeler potato carrot",
        "site:tiktok.com metal y shaped vegetable peeler",
        "site:tiktok.com #vegetablepeeler",
        "site:tiktok.com swiss stainless steel peeler kitchen",
        "site:tiktok.com julienne cabbage shredder y peeler",
        "site:tiktok.com pengupas buah sayur stainless steel",
        "site:tiktok.com alat kupas kentang wortel stainless",
        "site:tiktok.com มีดปอกเปลือก สแตนเลส ตัว Y",
        "site:tiktok.com ที่ปอกผลไม้ สแตนเลส คมมาก",
        "site:tiktok.com pelador acero inoxidable verduras",
        "site:tiktok.com descascador legumes aco inox",
        "site:tiktok.com eplucheur inox legumes",
        "site:tiktok.com ステンレス ピーラー 千切り 皮むき",
        "site:tiktok.com 스테인리스 감자칼 채칼",
        "site:tiktok.com 不锈钢 削皮刀 Y型 刮皮器",
    ],
}

DEFAULT_META_EXACT_QUERIES: dict[str, list[tuple[str, str]]] = {
    "volume_magic_comb_vn": [
        ("ALL", "volume comb"),
        ("ALL", "root lifting comb"),
        ("ALL", "fluffy hair comb"),
        ("ALL", "volumizing comb"),
        ("ALL", "curved hair brush"),
        ("US", "volume comb"),
        ("GB", "volume comb"),
        ("DE", "volumenbürste"),
        ("VN", "lược chải tóc làm phồng"),
        ("VN", "lược tạo phồng"),
        ("VN", "lược làm phồng"),
        ("TH", "หวีเพิ่มวอลลุ่ม"),
        ("ID", "sisir volume"),
        ("TW", "蓬鬆梳"),
        ("MY", "魔力梳"),
    ],
    "nano_hair_remover_vn": [
        ("US", "crystal hair eraser"),
        ("GB", "crystal hair eraser"),
        ("AU", "crystal hair eraser"),
        ("CA", "crystal hair eraser"),
        ("DE", "kristall haarentferner"),
        ("FR", "gomme epilatoire"),
        ("BR", "depilador cristal"),
        ("ALL", "crystal hair eraser"),
        ("ALL", "nano hair remover"),
        ("ALL", "magic crystal hair"),
        ("VN", "tẩy lông nano"),
        ("VN", "tẩy lông thủy tinh"),
        ("ID", "penghilang bulu kristal"),
        ("TH", "หินขัดขน"),
        ("TW", "奈米除毛"),
    ],
    "pu_lotion_applicator_vn": [
        ("US", "body lotion applicator"),
        ("GB", "body lotion applicator"),
        ("CA", "body lotion applicator"),
        ("AU", "lotion applicator"),
        ("US", "self tan mitt"),
        ("GB", "tanning mitt"),
        ("AU", "tanning mitt"),
        ("ALL", "body lotion applicator"),
        ("ALL", "lotion applicator"),
        ("ALL", "lotion puff"),
        ("ALL", "tanning applicator"),
        ("VN", "thoa kem body"),
        ("VN", "mút thoa kem"),
        ("VN", "bông thoa kem"),
        ("ID", "aplikator body lotion"),
        ("TH", "พัฟทาโลชั่น"),
        ("TW", "身體乳粉撲"),
        ("MY", "身体乳扑"),
    ],
    "bathroom_magic_eraser_vn": [
        ("VN", "tẩy cặn canxi"),
        ("VN", "vách kính nhà tắm"),
        ("US", "shower glass hard water"),
        ("GB", "hard water stains"),
        ("AU", "hard water stains"),
        ("ALL", "hard water stains"),
        ("ALL", "glass water spot"),
        ("ID", "kerak kaca kamar mandi"),
        ("TW", "水垢擦"),
        ("JP", "ウロコ取り"),
    ],
    "crevice_brush_vn": [
        ("VN", "bàn chải cọ khe"),
        ("VN", "chà ron gạch"),
        ("US", "crevice cleaning brush"),
        ("GB", "crevice cleaning brush"),
        ("ALL", "crevice cleaning brush"),
        ("ALL", "gap cleaning brush"),
        ("ID", "sikat celah"),
        ("TH", "แปรงขัดร่อง"),
        ("TW", "縫隙刷"),
    ],
    "peeler_stainless_y_vn": [
        ("VN", "dao bào rau củ"),
        ("VN", "dao bào inox"),
        ("US", "stainless steel peeler"),
        ("GB", "vegetable peeler"),
        ("ALL", "y peeler"),
        ("ALL", "stainless steel y peeler"),
        ("ID", "pengupas sayur stainless"),
        ("TH", "มีดปอกเปลือก"),
        ("TW", "不鏽鋼削皮刀"),
    ],
}


def sort_and_cap_store_a_seeds(max_per_sku: int = 2800) -> dict[str, int]:
    """Extract Top-N highest-converting VIDEO-only TikTok IDs from Store A's 43,758-row audit CSV."""
    csv_hits = list(Path(r"E:\TK_Video_Asset_Center\06_StoreA_Audit_20261219").rglob("素材与计划绑定.csv"))
    if not csv_hits:
        return {}
    csv_path = csv_hits[0]
    sku_rules = {
        "dishcloth_zero_vn": ["抹布", "洗碗", "khăn lưới", "rửa chén", "1736207558"],
        "eyebrow_razor_fulltest": ["修眉刀", "dao tỉa", "lông mày", "1736383984"],
        "oval_face_sponge_vn": ["洗脸", "bông rửa mặt", "bọt biển rửa mặt", "1737974311"],
        "laptop_stand_mini_vn": ["支架", "giá đỡ laptop", "đế tản nhiệt"],
        "bathroom_magic_eraser_vn": ["海绵砂", "水垢", "cặn canxi", "1738522367", "1738522414"],
    }
    scored: dict[str, dict[str, tuple[float, float, float, dict]]] = {k: {} for k in sku_rules}

    def _flt(s: str) -> float:
        try:
            return float(re.sub(r"[^0-9.\-]", "", str(s or "")) or 0.0)
        except Exception:
            return 0.0

    with csv_path.open("r", encoding="utf-8-sig", errors="ignore") as f:
        r = csv.reader(f)
        hdr = next(r, [])
        for row in r:
            if len(row) < 17:
                continue
            ctype = str(row[10] or "").lower()
            if "图" in ctype or "photo" in ctype or "carousel" in ctype:
                continue
            vid = row[3].strip()
            if not re.fullmatch(r"7\d{18}", vid):
                continue
            blob = (row[6] + " " + row[7] + " " + row[8] + " " + row[4]).lower()
            handle = (row[9] or "").lstrip("@").strip() or "tiktok"
            orders = _flt(row[13])
            roi = _flt(row[16])
            views = _flt(row[35]) if len(row) > 35 else _flt(row[17])
            for sku, kws in sku_rules.items():
                if any(kw.lower() in blob for kw in kws):
                    if sku == "laptop_stand_mini_vn" and "手机" in blob and "laptop" not in blob and "电脑" not in blob and "支架" not in row[6]:
                        continue
                    prev = scored[sku].get(vid)
                    key = (orders, roi, views)
                    if prev is None or key > prev[:3]:
                        scored[sku][vid] = (
                            orders,
                            roi,
                            views,
                            {
                                "video_id": vid,
                                "url": f"https://www.tiktok.com/@{handle}/video/{vid}",
                                "author": handle,
                                "title": f"[Ord:{int(orders)} ROI:{roi:.1f}] {(row[4] or row[6])[:60]}",
                                "source": "store_a_top_winner",
                            },
                        )

    existing = json.loads(TIKTOK_SEEDS_PATH.read_text(encoding="utf-8")) if TIKTOK_SEEDS_PATH.exists() else {}
    summary: dict[str, int] = {}
    for sku, vmap in scored.items():
        ranked = sorted(vmap.values(), key=lambda x: x[:3], reverse=True)[:max_per_sku]
        # Keep non-StoreA seeds (e.g. bing_tiktok_exact) appended after top StoreA winners
        out_list = [x[3] for x in ranked]
        seen_ids = {x["video_id"] for x in out_list}
        for old in (existing.get(sku) or []):
            vid = str(old.get("video_id") or "")
            if vid and vid not in seen_ids and old.get("source") != "store_a_csv_exact":
                out_list.append(old)
                seen_ids.add(vid)
        existing[sku] = out_list
        summary[sku] = len(out_list)
        print(f"  [STORE-A TOP] {sku:26s} -> {len(out_list):4d} sorted video-only seeds (top orders={int(ranked[0][0]) if ranked else 0})", flush=True)

    TIKTOK_SEEDS_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def _atomic_write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _detect_local_proxy() -> str:
    import socket
    for port in (7897, 7890, 10809):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return f"http://127.0.0.1:{port}"
        except OSError:
            pass
    return ""


def _get_kept_creator_queries(sku: str, existing_tt: dict, max_creators: int = 12) -> list[str]:
    """Snowball exact TikTok creators whose videos ALREADY passed 4080 VLM for this SKU."""
    e_map = {
        "volume_magic_comb_vn": "07_volume_magic_comb_vn_高颅顶魔力梳",
        "pu_lotion_applicator_vn": "08_pu_lotion_applicator_vn_PU身体乳涂抹扑",
        "nano_hair_remover_vn": "06_nano_hair_remover_vn_纳米玻璃脱毛器",
        "bathroom_magic_eraser_vn": "02_bathroom_magic_eraser_vn_浴室魔力擦",
    }
    sub = e_map.get(sku)
    if not sub:
        return []
    raw_dir = Path(r"E:\TK_Video_Asset_Center\02_Product_Shot_Libraries") / sub / "00_raw_videos"
    if not raw_dir.exists():
        return []
    kept_vids = set()
    for f in raw_dir.glob("*.mp4"):
        m = re.search(r"(7\d{18})", f.stem)
        if m:
            kept_vids.add(m.group(1))
    if not kept_vids:
        return []
    authors: list[str] = []
    seen_a: set[str] = set()
    for row in (existing_tt.get(sku) or []):
        vid = str(row.get("video_id") or "")
        auth = str(row.get("author") or "").lstrip("@").strip()
        if vid in kept_vids and auth and auth.lower() not in ("tiktok", "") and auth not in seen_a:
            seen_a.add(auth)
            authors.append(f"site:tiktok.com/@{auth}")
            if len(authors) >= max_creators:
                break
    return authors


def discover_exact_videos(
    skus: list[str],
    bing_pages: int = 6,
    meta_scrolls: int = 8,
    video_scrolls: int | None = None,
) -> dict[str, dict[str, int]]:
    scrolls_bing = max(3, int(video_scrolls if video_scrolls is not None else bing_pages))
    existing_tt = json.loads(TIKTOK_SEEDS_PATH.read_text(encoding="utf-8")) if TIKTOK_SEEDS_PATH.exists() else {}
    existing_meta = json.loads(META_SEEDS_PATH.read_text(encoding="utf-8")) if META_SEEDS_PATH.exists() else {}

    tt_by_sku = {s: {str(x.get("video_id") or ""): x for x in (existing_tt.get(s) or []) if x.get("video_id")} for s in skus}
    meta_by_sku = {s: {str(x.get("video_id") or ""): x for x in (existing_meta.get(s) or []) if x.get("video_id")} for s in skus}

    proxy_url = _detect_local_proxy()
    launch_kw: dict = {"channel": "chrome", "headless": True}
    if proxy_url:
        launch_kw["proxy"] = {"server": proxy_url}
    print(f"[WF24C v2.2] Proxy={proxy_url or 'direct'} | video_scrolls={scrolls_bing} | meta_scrolls={meta_scrolls} | skus={skus}", flush=True)

    summary: dict[str, dict[str, int]] = {}
    with sync_playwright() as p:
        br = p.chromium.launch(**launch_kw)
        ctx = br.new_context(
            viewport={"width": 1440, "height": 900},
            locale="en-US",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        page = ctx.new_page()

        for sku in skus:
            # Stage 1: Bing VIDEOS Infinite-Scroll (`bing.com/videos/search`) + Creator Snowballing!
            queries = _get_kept_creator_queries(sku, existing_tt, max_creators=12) + list(DEFAULT_BING_QUERIES.get(sku, []))
            for q in queries:
                ep = f"https://www.bing.com/videos/search?q={urllib.parse.quote(q)}"
                try:
                    page.goto(ep, wait_until="domcontentloaded", timeout=22000)
                    page.wait_for_timeout(1400)
                    for _ in range(scrolls_bing):
                        page.evaluate("window.scrollTo(0, (document.body || document.documentElement).scrollHeight || 5000)")
                        page.wait_for_timeout(850)
                    html = page.content()
                    q_hits = 0
                    for blob in (html, urllib.parse.unquote(html)):
                        for m in re.finditer(r"https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9._-]+)/video/(\d{18,20})", blob):
                            handle, vid = m.group(1), m.group(2)
                            if vid not in tt_by_sku[sku]:
                                tt_by_sku[sku][vid] = {
                                    "video_id": vid,
                                    "url": f"https://www.tiktok.com/@{handle}/video/{vid}",
                                    "author": handle,
                                    "keyword": q,
                                    "source": "bing_videos_deep",
                                }
                                q_hits += 1
                    if q_hits:
                        print(f"  [BING-VID] {sku:24s} | {q[:38]:38s} -> +{q_hits:3d} (total={len(tt_by_sku[sku])})", flush=True)
                except Exception:
                    pass

            # Flush TikTok seeds immediately per SKU so live WF24D waves pick them up without waiting!
            cur_tt = json.loads(TIKTOK_SEEDS_PATH.read_text(encoding="utf-8")) if TIKTOK_SEEDS_PATH.exists() else {}
            cur_tt[sku] = list(tt_by_sku[sku].values())
            _atomic_write_json(TIKTOK_SEEDS_PATH, cur_tt)

            # Stage 2: Meta Ad Library Deep-Scroll Exact Phrase (via Clash proxy)
            for country, kw in DEFAULT_META_EXACT_QUERIES.get(sku, []):
                url = (
                    "https://www.facebook.com/ads/library/"
                    f"?active_status=all&ad_type=all&country={country}"
                    f"&q={urllib.parse.quote(kw)}&media_type=video&search_type=keyword_exact_phrase"
                )
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(5500)
                    for _ in range(meta_scrolls):
                        page.evaluate("window.scrollTo(0, (document.body || document.documentElement).scrollHeight || 5000)")
                        page.wait_for_timeout(1400)
                    vids = page.evaluate(
                        """() => {
                            const out = [];
                            const seen = new Set();
                            for (const v of document.querySelectorAll('video')) {
                                const s = v.currentSrc || v.src || (v.querySelector('source') ? v.querySelector('source').src : '');
                                if (s && s.startsWith('http') && !seen.has(s)) {
                                    seen.add(s);
                                    const card = v.closest('[role="article"]') || v.parentElement?.parentElement?.parentElement;
                                    const txt = card ? (card.innerText || '').replace(/\\s+/g, ' ').slice(0, 140) : '';
                                    out.push({url: s, title: txt});
                                }
                            }
                            return out;
                        }"""
                    )
                    added = 0
                    for v in vids:
                        vid = "fbx_" + hashlib.md5(v["url"].split("?")[0].encode("utf-8")).hexdigest()[:14]
                        if vid not in meta_by_sku[sku]:
                            meta_by_sku[sku][vid] = {
                                "video_id": vid,
                                "video_stream_url": v["url"],
                                "url": v["url"],
                                "title": v["title"][:90],
                                "region": country,
                                "keyword": kw,
                                "source": f"meta_deep_{country}",
                            }
                            added += 1
                    if added:
                        print(f"  [META-DEEP] {sku:24s} | {country:3s} | \"{kw}\" -> +{added:3d} (total={len(meta_by_sku[sku])})", flush=True)
                except Exception:
                    pass

            # Flush Meta seeds immediately per SKU
            cur_meta = json.loads(META_SEEDS_PATH.read_text(encoding="utf-8")) if META_SEEDS_PATH.exists() else {}
            cur_meta[sku] = list(meta_by_sku[sku].values())
            _atomic_write_json(META_SEEDS_PATH, cur_meta)
            summary[sku] = {"tiktok_exact": len(tt_by_sku[sku]), "meta_exact": len(meta_by_sku[sku])}
            print(f"=== [WF24C SKU DONE] {sku:24s} -> TikTok={len(tt_by_sku[sku])} | Meta={len(meta_by_sku[sku])} ===", flush=True)
        br.close()
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24C v2.1 Deep Multi-Country Exact Video Discovery (Bing Videos + Meta Exact + Proxy)")
    ap.add_argument("--skus", default=",".join(DEFAULT_BING_QUERIES.keys()))
    ap.add_argument("--bing-pages", type=int, default=6, help="Alias for --video-scrolls (kept for WF0 cron compatibility)")
    ap.add_argument("--video-scrolls", type=int, default=None, help="Infinite-scroll steps on bing.com/videos/search")
    ap.add_argument("--meta-scrolls", type=int, default=8)
    ap.add_argument("--sort-store-a", action="store_true", help="Also sort & cap Store A's 43,758-row CSV by Orders/ROI")
    args = ap.parse_args()
    if args.sort_store_a:
        sort_and_cap_store_a_seeds(max_per_sku=2800)
    skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    if skus:
        res = discover_exact_videos(
            skus,
            bing_pages=args.bing_pages,
            meta_scrolls=args.meta_scrolls,
            video_scrolls=args.video_scrolls,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
