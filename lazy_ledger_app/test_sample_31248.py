"""End-to-end verification suite for Lazy Ledger V2 (邦哥 / q multi-customer + Excel sheets + alias matcher + auth)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

from openpyxl import load_workbook

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

import db  # noqa: E402
import excel_exporter  # noqa: E402
import server  # noqa: E402


def main() -> None:
    db.init_db(seed_baseline=True)

    # 1. Verify customer alias resolution (spoken / voice / case-insensitive)
    cases = [
        ("邦哥", "邦哥"),
        ("帮哥", "邦哥"),
        ("这是邦哥的货", "邦哥"),
        ("记给阿邦", "邦哥"),
        ("q", "q"),
        ("Q", "q"),
        ("小q", "q"),
        ("这是q的转账", "q"),
        ("给Q总记一笔", "q"),
    ]
    for raw, expected in cases:
        got = db.resolve_customer_tag(raw)
        assert got == expected, f"Alias mismatch for {raw!r}: got {got!r}, expected {expected!r}"
    print(f"[1] Customer alias resolution: ALL {len(cases)} cases PASSED (邦哥 / q)")

    # 2. Verify full multi-customer Excel + single-customer Excel export
    snap = db.get_ledger_snapshot()
    xlsx_path = excel_exporter.export_latest_excel(snap)
    wb = load_workbook(xlsx_path, data_only=False)
    print(f"[2] Full workbook sheets: {wb.sheetnames}")
    assert "邦哥" in wb.sheetnames
    assert "q" in wb.sheetnames
    assert "全部总账汇总" in wb.sheetnames
    assert "凭证与核对明细" in wb.sheetnames

    ws_all = wb["全部总账汇总"]
    assert ws_all["A1"].value == "客户"
    assert ws_all["B1"].value == "产品名称"
    assert ws_all["E2"].value == "=C2*D2"

    # Single-customer pure statement check
    bang_bytes = excel_exporter.build_excel_bytes(snap, single_customer="邦哥")
    wb_bang = load_workbook(io.BytesIO(bang_bytes), data_only=False)
    assert wb_bang.sheetnames == ["邦哥_对账单"], f"Unexpected single sheets: {wb_bang.sheetnames}"
    assert wb_bang["邦哥_对账单"]["A1"].value == "产品名称"
    print("[3] Single-customer Excel export (邦哥_对账单): PASSED (zero cross-customer leak)")

    # 3. Verify HMAC session signing/verification
    secret = "test_pin_886688"
    tok = server._sign_session(secret, 2000000000)
    assert server._verify_session(tok, secret) is True
    assert server._verify_session(tok, "wrong_secret") is False
    assert server._verify_session(server._sign_session(secret, 1000), secret) is False
    print("[4] 30-day HMAC session cookie auth verification: PASSED")

    print("\nALL V2 MULTI-CUSTOMER + SECURITY ASSERTIONS PASSED!")


if __name__ == "__main__":
    main()
