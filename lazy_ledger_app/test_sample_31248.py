"""End-to-end verification script using the boss's real 31248 sales order + WeChat transfer images."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from openpyxl import load_workbook

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

import db  # noqa: E402
import excel_exporter  # noqa: E402
import server  # noqa: E402

SAMPLE_ORDER_IMG = Path(
    r"C:/Users/Administrator/.gemini/antigravity/brain/e9d5a6ea-f19d-40be-a044-027843771c08/.user_uploaded/media_1798102765852_9f51025f.png"
)
SAMPLE_TRANSFER_IMG = Path(
    r"C:/Users/Administrator/.gemini/antigravity/brain/e9d5a6ea-f19d-40be-a044-027843771c08/.user_uploaded/media_1798102769269_05ddd315.jpg"
)


def main() -> None:
    db.init_db(seed_baseline=True)
    snap_before = db.get_ledger_snapshot()
    print(f"[1] Baseline items before test: {snap_before['summary']['item_count']} items, total={snap_before['summary']['grand_total']}")

    # Skip re-inserting if JY202612221680 already recorded in live DB
    existing = db.find_duplicate_order("JY202612221680", [])
    if existing:
        print(f"[!] Order JY202612221680 already exists in ledger (batch #{existing['id']}), regenerating Excel & verifying...")
    else:
        assert SAMPLE_ORDER_IMG.exists(), f"Missing {SAMPLE_ORDER_IMG}"
        assert SAMPLE_TRANSFER_IMG.exists(), f"Missing {SAMPLE_TRANSFER_IMG}"
        images = [
            (SAMPLE_ORDER_IMG.read_bytes(), SAMPLE_ORDER_IMG.name, "image/png"),
            (SAMPLE_TRANSFER_IMG.read_bytes(), SAMPLE_TRANSFER_IMG.name, "image/jpeg"),
        ]
        res = server._process_images_sync(images, source="pwa", sync_wps=False)
        print("[2] AI Vision extraction JSON:")
        print(json.dumps(res["extracted"], ensure_ascii=False, indent=2))
        print("\n[3] Boss Report:")
        print(res["report_text"])

        ext = res["extracted"]
        assert len(ext["items"]) == 1, f"Expected 1 item, got {len(ext['items'])}"
        it = ext["items"][0]
        assert "芝麻丸" in it["product_name"], f"Unexpected product name: {it['product_name']}"
        assert abs(float(it["unit_price"]) - 6.2) < 0.001, f"Expected price 6.2, got {it['unit_price']}"
        assert abs(float(it["quantity"]) - 5040) < 0.001, f"Expected qty 5040, got {it['quantity']}"
        assert abs(float(it["amount"]) - 31248.0) < 0.01, f"Expected amount 31248, got {it['amount']}"
        assert abs(float(ext["transfer_amount"]) - 31248.0) < 0.01, f"Expected transfer 31248, got {ext['transfer_amount']}"
        assert ext["match_status"] == "matched", f"Expected matched, got {ext['match_status']}"

    snap = db.get_ledger_snapshot()
    xlsx_path = excel_exporter.export_latest_excel(snap)
    assert xlsx_path.exists()

    wb = load_workbook(xlsx_path, data_only=False)
    ws = wb["对账总表"]
    print(f"\n[4] Verified exported Excel: {xlsx_path}")
    for r in range(1, ws.max_row + 1):
        vals = [ws.cell(r, c).value for c in range(1, 5)]
        if any(v is not None for v in vals):
            print(f"    Row {r:02d}: {vals}")
    print(f"    Embedded voucher images in Sheet1: {len(ws._images)}")
    assert ws["A1"].value == "产品名称"
    assert ws["B1"].value == "价格"
    assert ws["C1"].value == "数量"
    assert ws["D1"].value == "总计"
    assert ws["D4"].value == "=B4*C4"
    assert ws["A5"].value == "总计"
    assert ws["D5"].value == "=SUM(D2:D4)"
    assert len(ws._images) >= 2
    assert abs(snap["summary"]["grand_total"] - 110760.0) < 0.01, f"Expected 110760, got {snap['summary']['grand_total']}"
    print("\nALL END-TO-END ASSERTIONS PASSED!")


if __name__ == "__main__":
    main()
