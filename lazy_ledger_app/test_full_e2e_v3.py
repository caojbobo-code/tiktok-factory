"""Comprehensive V3 E2E regression test: multipart/form-data images (bytearray bug guard), digital PDF contract, scanned PDF, Excel export."""
from __future__ import annotations

import asyncio
import io
import json
import os
import sys
from pathlib import Path

import fitz
from aiohttp import FormData
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image, ImageDraw, ImageFont

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

os.environ["LAZY_LEDGER_OCR_ONLY"] = "1"

import db  # noqa: E402
import excel_exporter  # noqa: E402
import server  # noqa: E402
import vision_extractor as ve  # noqa: E402

SAMPLE_ORDER_IMG = Path(
    r"C:/Users/Administrator/.gemini/antigravity/brain/e9d5a6ea-f19d-40be-a044-027843771c08/.user_uploaded/media_1798102765852_9f51025f.png"
)
SAMPLE_TRANSFER_IMG = Path(
    r"C:/Users/Administrator/.gemini/antigravity/brain/e9d5a6ea-f19d-40be-a044-027843771c08/.user_uploaded/media_1798102769269_05ddd315.jpg"
)


def make_digital_contract_pdf() -> bytes:
    """Create a realistic Chinese sales contract PDF with embedded text + table."""
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    font_path = "C:/Windows/Fonts/msyh.ttc"
    page.insert_font(fontname="zh", fontfile=font_path)
    lines = [
        (220, 50, "商品购销合同", 18),
        (45, 90, "合同编号：HT2026122401", 11),
        (320, 90, "签订日期：2026-12-24", 11),
        (45, 115, "甲方（需方）：义乌Q贸易商行", 11),
        (45, 138, "乙方（供方）：永康聚格食品厂", 11),
        (45, 180, "货品名称", 11),
        (230, 180, "单价", 11),
        (310, 180, "数量", 11),
        (385, 180, "单位", 11),
        (460, 180, "金额", 11),
        (45, 210, "黑芝麻丸礼盒装", 11),
        (230, 210, "18.5", 11),
        (310, 210, "200", 11),
        (385, 210, "盒", 11),
        (460, 210, "3700", 11),
        (45, 238, "虎皮凤爪大礼包", 11),
        (230, 238, "22", 11),
        (310, 238, "100", 11),
        (385, 238, "盒", 11),
        (460, 238, "2200", 11),
        (45, 268, "合计", 11),
        (460, 268, "5900", 11),
        (45, 315, "一、付款方式：签约预付30%定金，发货前付清70%尾款。", 11),
        (45, 342, "二、交货时间：2026-12-28 义乌仓库自提。", 11),
        (45, 369, "三、质量标准：符合国家食品安全标准，保质期不少于9个月。", 11),
    ]
    for x, y, txt, sz in lines:
        page.insert_text((x, y), txt, fontsize=sz, fontname="zh")
    raw = doc.tobytes()
    doc.close()
    return raw


def make_scanned_pdf() -> bytes:
    """Create an image-only (scanned) PDF containing the boss's real sales order PNG."""
    doc = fitz.open()
    img_bytes = SAMPLE_ORDER_IMG.read_bytes()
    im = Image.open(io.BytesIO(img_bytes))
    page = doc.new_page(width=im.width, height=im.height)
    page.insert_image(fitz.Rect(0, 0, im.width, im.height), stream=img_bytes)
    raw = doc.tobytes()
    doc.close()
    return raw


async def run_all() -> None:
    # 1. Direct bytearray guard test
    b1 = bytearray(SAMPLE_ORDER_IMG.read_bytes())
    b2 = bytearray(SAMPLE_TRANSFER_IMG.read_bytes())
    res_ba = ve.extract_from_files([(b1, "order.png", "image/png"), (b2, "transfer.jpg", "image/jpeg")])
    assert res_ba["items"][0]["product_name"] == "乐奈爆浆芝麻丸100g白盒"
    assert res_ba["items"][0]["amount"] == 31248.0
    assert res_ba["match_status"] == "matched"
    print("[1] bytearray guard + RapidOCR on boss 31248 images: PASSED")

    # 2. Digital PDF contract extraction test
    pdf_bytes = make_digital_contract_pdf()
    res_pdf = ve.extract_from_files([(pdf_bytes, "q_contract.pdf", "application/pdf")])
    print("[2] Digital PDF contract parsed:")
    print("    items:", [(x["product_name"], x["unit_price"], x["quantity"], x["amount"]) for x in res_pdf["items"]])
    print("    contract_info:", json.dumps(res_pdf["contract_info"], ensure_ascii=False))
    assert len(res_pdf["items"]) == 2
    assert res_pdf["order_total"] == 5900.0
    assert res_pdf["contract_info"]["is_contract"] is True
    assert "HT2026122401" in res_pdf["contract_info"]["contract_no"]
    assert "30%" in res_pdf["contract_info"]["payment_terms"]
    print("[2] Digital PDF contract + clauses extraction: PASSED")

    # 3. Scanned image-only PDF extraction test
    scanned_pdf = make_scanned_pdf()
    res_scan = ve.extract_from_files([(scanned_pdf, "scanned_order.pdf", "application/pdf")])
    assert len(res_scan["items"]) == 1
    assert res_scan["items"][0]["amount"] == 31248.0
    print("[3] Scanned image-only PDF auto-OCR extraction: PASSED")

    # 4. Real aiohttp multipart/form-data HTTP server test (exact iPhone Safari codepath!)
    app = server.create_app()
    async with TestClient(TestServer(app)) as client:
        # Multipart upload of 2 images (exact iPhone PWA upload path)
        fd = FormData()
        fd.add_field("source", "pwa")
        fd.add_field("customer", "q")
        fd.add_field("files", SAMPLE_ORDER_IMG.read_bytes(), filename="sales_order.png", content_type="image/png")
        fd.add_field("files", SAMPLE_TRANSFER_IMG.read_bytes(), filename="wechat_pay.jpg", content_type="image/jpeg")
        resp = await client.post("/api/ingest?source=pwa&customer=q", data=fd)
        assert resp.status == 200, await resp.text()
        data1 = await resp.json()
        assert data1["ok"] and data1["customer_tag"] == "q"
        assert data1["items_added"][0]["line_total"] == 31248.0
        print("[4] Real aiohttp multipart/form-data (2 images -> q): PASSED")

        # Multipart upload of PDF contract
        fd2 = FormData()
        fd2.add_field("source", "pwa")
        fd2.add_field("customer", "邦哥")
        fd2.add_field("files", pdf_bytes, filename="合同_20261224.pdf", content_type="application/pdf")
        resp2 = await client.post("/api/ingest?source=pwa&customer=%E9%82%A6%E5%93%A5", data=fd2)
        assert resp2.status == 200, await resp2.text()
        data2 = await resp2.json()
        assert data2["ok"] and data2["customer_tag"] == "邦哥" and len(data2["items_added"]) == 2
        pdf_voucher_name = data2["vouchers"][0]["filename"]
        assert pdf_voucher_name.endswith(".pdf")

        # Verify PDF voucher serves with application/pdf
        vresp = await client.get(f"/vouchers/{pdf_voucher_name}")
        assert vresp.status == 200 and "pdf" in vresp.headers.get("Content-Type", "").lower()

        # Verify Excel export does NOT crash when PDF vouchers exist
        xresp = await client.get("/api/export/xlsx")
        assert xresp.status == 200 and len(await xresp.read()) > 5000
        print("[5] Real aiohttp multipart PDF contract + voucher serve + Excel export: PASSED")

        # Clean up synthetic test items created during this test so local DB stays clean
        for it in data1["items_added"] + data2["items_added"]:
            dresp = await client.delete(f"/api/items/{it['id']}")
            assert dresp.status == 200
        print("[6] Cleanup of test rows complete.")

    print("\nALL V3 MULTIPART + PDF CONTRACT + SCANNED PDF REGRESSION TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_all())
