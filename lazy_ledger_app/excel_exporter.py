"""Multi-customer exact-format Excel (.xlsx) generator (邦哥 / q separate sheets + master summary + audit log)."""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image as PILImage

from db import EXPORTS_DIR, VOUCHERS_DIR

LATEST_XLSX_PATH = EXPORTS_DIR / "懒人采购对账总表_latest.xlsx"


def _safe_sheet_title(name: str) -> str:
    clean = re.sub(r"[\[\]:*?/\\]", "_", (name or "Sheet").strip())
    return (clean or "Sheet")[:31]


def _make_openpyxl_image(img_path: Path, max_w: int = 270, max_h: int = 300) -> tuple[XLImage, int, int] | None:
    if not img_path.exists():
        return None
    try:
        with PILImage.open(img_path) as im:
            im = im.convert("RGB")
            w, h = im.size
            scale = min(max_w / max(w, 1), max_h / max(h, 1), 1.0)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            resized = im.resize((nw, nh), PILImage.Resampling.LANCZOS)
            buf = io.BytesIO()
            resized.save(buf, format="PNG")
            buf.seek(0)
            xl_img = XLImage(buf)
            xl_img.width = nw
            xl_img.height = nh
            return xl_img, nw, nh
    except Exception:
        return None


def _write_customer_template_sheet(
    ws,
    *,
    items: list[dict[str, Any]],
    batches: list[dict[str, Any]],
    settings: dict[str, Any],
) -> None:
    """Populate a sheet strictly matching the boss's 4-column template + formulas + bank footer + voucher screenshots."""
    ws.views.sheetView[0].showGridLines = True

    thin_side = Side(style="thin", color="CBD5E1")
    med_bottom = Side(style="double", color="1E293B")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_border = Border(left=thin_side, right=thin_side, top=Side(style="thin", color="334155"), bottom=med_bottom)

    header_fill = PatternFill("solid", fgColor="1E293B")
    header_font = Font(name="微软雅黑", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="微软雅黑", size=11, color="0F172A")
    total_fill = PatternFill("solid", fgColor="FEF3C7")
    total_font = Font(name="微软雅黑", size=12, bold=True, color="92400E")
    bank_font = Font(name="微软雅黑", size=11, bold=True, color="1E293B")
    caption_fill = PatternFill("solid", fgColor="F1F5F9")
    caption_font = Font(name="微软雅黑", size=10, bold=True, color="334155")

    headers = ["产品名称", "价格", "数量", "总计"]
    ws.row_dimensions[1].height = 28
    for col_idx, text in enumerate(headers, 1):
        c = ws.cell(row=1, column=col_idx, value=text)
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = cell_border

    for col_idx, w in {1: 32, 2: 14, 3: 14, 4: 18}.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = w

    start_row = 2
    for offset, it in enumerate(items):
        r = start_row + offset
        ws.row_dimensions[r].height = 24
        c_name = ws.cell(row=r, column=1, value=it["product_name"])
        c_price = ws.cell(row=r, column=2, value=float(it["unit_price"]))
        qty_val = int(it["quantity"]) if float(it["quantity"]).is_integer() else float(it["quantity"])
        c_qty = ws.cell(row=r, column=3, value=qty_val)
        c_tot = ws.cell(row=r, column=4, value=f"=B{r}*C{r}")

        c_name.font = body_font
        c_name.alignment = Alignment(horizontal="left", vertical="center")
        c_price.font = body_font
        c_price.alignment = Alignment(horizontal="right", vertical="center")
        c_price.number_format = "#,##0.##"
        c_qty.font = body_font
        c_qty.alignment = Alignment(horizontal="right", vertical="center")
        c_qty.number_format = "#,##0.##"
        c_tot.font = Font(name="微软雅黑", size=11, bold=True, color="0F172A")
        c_tot.alignment = Alignment(horizontal="right", vertical="center")
        c_tot.number_format = "#,##0.##"

        for c in (c_name, c_price, c_qty, c_tot):
            c.border = cell_border

    last_item_row = start_row + len(items) - 1
    total_row = max(start_row, last_item_row + 1)
    ws.row_dimensions[total_row].height = 28
    ws.cell(row=total_row, column=1, value="总计")
    ws.cell(row=total_row, column=2, value="")
    ws.cell(row=total_row, column=3, value="")
    ws.cell(row=total_row, column=4, value=f"=SUM(D2:D{last_item_row})" if items else 0)

    for col_idx in range(1, 5):
        c = ws.cell(row=total_row, column=col_idx)
        c.font = total_font
        c.fill = total_fill
        c.border = total_border
        c.alignment = Alignment(horizontal="left" if col_idx == 1 else "right", vertical="center")
    ws.cell(row=total_row, column=4).number_format = "#,##0.##"

    bank_row_1 = total_row + 2
    bank_row_2 = total_row + 3
    ws.row_dimensions[bank_row_1].height = 22
    ws.row_dimensions[bank_row_2].height = 22
    ws.merge_cells(start_row=bank_row_1, start_column=1, end_row=bank_row_1, end_column=4)
    ws.merge_cells(start_row=bank_row_2, start_column=1, end_row=bank_row_2, end_column=4)
    c_b1 = ws.cell(row=bank_row_1, column=1, value=settings.get("bank_account_line", "收款账号： 6210286016894667"))
    c_b2 = ws.cell(row=bank_row_2, column=1, value=settings.get("bank_holder_line", "户名:曹剑波 开户行:浙江稠州商业银行永康支行"))
    c_b1.font = bank_font
    c_b2.font = bank_font
    c_b1.alignment = Alignment(horizontal="left", vertical="center")
    c_b2.alignment = Alignment(horizontal="left", vertical="center")

    cursor_row = bank_row_2 + 2
    for b in reversed(batches):
        vouchers = b.get("vouchers") or []
        if not vouchers:
            continue
        status_label = {
            "matched": "✅ 核对一致",
            "mismatch": "⚠️ 金额有差异",
            "order_only": "📄 单据凭证",
            "transfer_only": "💳 转账凭证",
        }.get(b.get("match_status", ""), "📎 凭证")
        cap = f"📎 凭证批次 #{b['id']} ｜ {b.get('order_date') or b.get('created_at', '')[:10]}"
        if b.get("order_no"):
            cap += f" ｜ 单号 {b['order_no']}"
        if b.get("transfer_amount") is not None:
            cap += f" ｜ 转账 ¥{float(b['transfer_amount']):,.2f}"
        cap += f" ｜ {status_label}"

        ws.merge_cells(start_row=cursor_row, start_column=1, end_row=cursor_row, end_column=4)
        ws.row_dimensions[cursor_row].height = 22
        cc = ws.cell(row=cursor_row, column=1, value=cap)
        cc.font = caption_font
        cc.fill = caption_fill
        cc.alignment = Alignment(horizontal="left", vertical="center")
        cursor_row += 1

        row_max_h = 0
        col_positions = ["A", "C"]
        img_vouchers = [vf for vf in vouchers if not str(vf.get("filename", "")).lower().endswith(".pdf")]
        pdf_vouchers = [vf for vf in vouchers if str(vf.get("filename", "")).lower().endswith(".pdf")]
        for pv in pdf_vouchers:
            ws.merge_cells(start_row=cursor_row, start_column=1, end_row=cursor_row, end_column=4)
            ws.row_dimensions[cursor_row].height = 20
            pc = ws.cell(row=cursor_row, column=1, value=f"📄 附 PDF 原件：{pv.get('original_name') or pv.get('filename')}")
            pc.font = Font(name="微软雅黑", size=10, color="1D4ED8")
            cursor_row += 1
        for v_idx, vf in enumerate(img_vouchers):
            if v_idx > 0 and v_idx % 2 == 0:
                cursor_row += max(6, int(row_max_h / 20) + 2)
                row_max_h = 0
            anchor_col = col_positions[v_idx % 2]
            res = _make_openpyxl_image(VOUCHERS_DIR / vf["filename"], max_w=270, max_h=300)
            if res:
                xl_img, _, nh = res
                ws.add_image(xl_img, f"{anchor_col}{cursor_row}")
                row_max_h = max(row_max_h, nh)
        if img_vouchers:
            cursor_row += max(6, int(row_max_h / 20) + 2)
        else:
            cursor_row += 1


def build_excel_bytes(snapshot: dict[str, Any], single_customer: str | None = None) -> bytes:
    """
    Build workbook:
    - If single_customer is provided (e.g. '邦哥' or 'q'): generates a pure single-customer statement
      safe to forward directly to that customer on WeChat (no other customer's prices leaked!).
    - Otherwise: generates 1 template sheet per customer ('邦哥', 'q', ...) + '全部总账汇总' + '凭证与核对明细'.
    """
    wb = Workbook()
    items = snapshot.get("items") or []
    batches = snapshot.get("batches") or []
    customers = snapshot.get("customers") or []
    settings = snapshot.get("settings") or {}

    if single_customer and single_customer not in ("全部", "all"):
        ws = wb.active
        ws.title = _safe_sheet_title(f"{single_customer}_对账单")
        c_items = [x for x in items if (x.get("customer_tag") or "待归属") == single_customer]
        c_batches = [b for b in batches if (b.get("customer_tag") or "待归属") == single_customer]
        _write_customer_template_sheet(ws, items=c_items, batches=c_batches, settings=settings)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    # Full multi-customer workbook:
    # Sheet 1: 全部总账 (overall boss master view)
    thin_side = Side(style="thin", color="CBD5E1")
    med_bottom = Side(style="double", color="1E293B")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_border = Border(left=thin_side, right=thin_side, top=Side(style="thin", color="334155"), bottom=med_bottom)
    header_fill = PatternFill("solid", fgColor="1E293B")
    header_font = Font(name="微软雅黑", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="微软雅黑", size=11, color="0F172A")
    total_fill = PatternFill("solid", fgColor="FEF3C7")
    total_font = Font(name="微软雅黑", size=12, bold=True, color="92400E")

    # Determine customer tabs to create (always include 邦哥, q, plus any other active tags)
    sheet_names_ordered: list[str] = [c["name"] for c in customers]
    for it in items:
        t = str(it.get("customer_tag") or "待归属")
        if t not in sheet_names_ordered:
            sheet_names_ordered.append(t)

    # Create individual 1:1 template sheets for each customer first (邦哥, q, ...)
    first_sheet_used = False
    for cname in sheet_names_ordered:
        c_items = [x for x in items if (x.get("customer_tag") or "待归属") == cname]
        c_batches = [b for b in batches if (b.get("customer_tag") or "待归属") == cname]
        if cname == "待归属" and not c_items:
            continue
        ws_c = wb.active if not first_sheet_used else wb.create_sheet()
        first_sheet_used = True
        ws_c.title = _safe_sheet_title(cname)
        _write_customer_template_sheet(ws_c, items=c_items, batches=c_batches, settings=settings)

    # Master Overview Sheet: 全部总账汇总
    ws_all = wb.active if not first_sheet_used else wb.create_sheet(title="全部总账汇总")
    if not first_sheet_used:
        ws_all.title = "全部总账汇总"
    ws_all.freeze_panes = "A2"
    all_headers = ["客户", "产品名称", "价格", "数量", "总计", "下单日期", "系统订单号", "核对状态"]
    ws_all.row_dimensions[1].height = 28
    for ci, h in enumerate(all_headers, 1):
        c = ws_all.cell(row=1, column=ci, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = cell_border
    for ci, w in {1: 12, 2: 30, 3: 12, 4: 12, 5: 16, 6: 13, 7: 20, 8: 18}.items():
        ws_all.column_dimensions[get_column_letter(ci)].width = w

    match_map = {
        "matched": "✅ 金额完全一致",
        "mismatch": "⚠️ 金额有差异",
        "order_only": "📄 已录单待转账",
        "transfer_only": "💳 仅转账待补品名",
    }
    for idx, it in enumerate(items, 2):
        ws_all.row_dimensions[idx].height = 24
        qty_val = int(it["quantity"]) if float(it["quantity"]).is_integer() else float(it["quantity"])
        ms = match_map.get(it.get("match_status") or "", "模板既有" if it.get("is_baseline") else "手动录入")
        vals = [
            it.get("customer_tag") or "待归属",
            it["product_name"],
            float(it["unit_price"]),
            qty_val,
            f"=C{idx}*D{idx}",
            it.get("order_date") or "",
            it.get("order_no") or "",
            ms,
        ]
        for ci, v in enumerate(vals, 1):
            c = ws_all.cell(row=idx, column=ci, value=v)
            c.font = Font(name="微软雅黑", size=11, bold=(ci in (1, 5)), color="0F172A")
            c.border = cell_border
            if ci in (3, 4, 5):
                c.alignment = Alignment(horizontal="right", vertical="center")
                c.number_format = "#,##0.##"
            elif ci in (1, 6):
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.alignment = Alignment(horizontal="left", vertical="center")

    last_all_row = 1 + len(items)
    tot_r = max(2, last_all_row + 1)
    ws_all.row_dimensions[tot_r].height = 28
    ws_all.cell(row=tot_r, column=1, value="全盘总计")
    ws_all.cell(row=tot_r, column=5, value=f"=SUM(E2:E{last_all_row})" if items else 0)
    for ci in range(1, 9):
        c = ws_all.cell(row=tot_r, column=ci)
        c.font = total_font
        c.fill = total_fill
        c.border = total_border
        c.alignment = Alignment(horizontal="right" if ci == 5 else "left", vertical="center")
    ws_all.cell(row=tot_r, column=5).number_format = "#,##0.##"

    # Per-customer SUMIF breakdown right below grand total
    sub_r = tot_r + 2
    ws_all.cell(row=sub_r, column=1, value="按客户汇总").font = Font(name="微软雅黑", size=11, bold=True, color="1E293B")
    ws_all.cell(row=sub_r, column=2, value="自动公式小计").font = Font(name="微软雅黑", size=10, color="64748B")
    for idx_c, cname in enumerate(sheet_names_ordered, 1):
        rr = sub_r + idx_c
        ws_all.cell(row=rr, column=1, value=cname).font = Font(name="微软雅黑", size=11, bold=True)
        c_sum = ws_all.cell(row=rr, column=5, value=f'=SUMIF(A2:A{last_all_row},"{cname}",E2:E{last_all_row})' if items else 0)
        c_sum.font = Font(name="微软雅黑", size=11, bold=True, color="047857")
        c_sum.number_format = "#,##0.##"
        c_sum.alignment = Alignment(horizontal="right", vertical="center")

    # Audit sheet: 凭证与核对明细
    ws2 = wb.create_sheet(title="凭证与核对明细")
    ws2.freeze_panes = "A2"
    audit_headers = [
        "序号",
        "归属客户",
        "入账时间",
        "下单日期",
        "系统订单号",
        "单据抬头",
        "产品名称",
        "价格",
        "数量",
        "单位",
        "箱规",
        "订单金额",
        "转账金额",
        "转账对象",
        "核对状态",
        "金山文档同步",
        "备注",
    ]
    ws2.row_dimensions[1].height = 26
    for ci, h in enumerate(audit_headers, 1):
        c = ws2.cell(row=1, column=ci, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = cell_border

    audit_widths = [7, 11, 19, 13, 20, 22, 28, 11, 11, 8, 22, 14, 14, 20, 22, 16, 24]
    for ci, w in enumerate(audit_widths, 1):
        ws2.column_dimensions[get_column_letter(ci)].width = w

    for idx, it in enumerate(items, 1):
        r = idx + 1
        ws2.row_dimensions[r].height = 22
        qty_val = int(it["quantity"]) if float(it["quantity"]).is_integer() else float(it["quantity"])
        ms = match_map.get(it.get("match_status") or "", "初始记录" if it.get("is_baseline") else "手动录入")
        wps_status = "已同步" if it.get("wps_synced") else ("未同步" if it.get("batch_id") else "模板初始")
        vals = [
            idx,
            it.get("customer_tag") or "待归属",
            it.get("created_at") or "",
            it.get("order_date") or "",
            it.get("order_no") or "",
            it.get("customer_name") or "",
            it.get("product_name") or "",
            float(it.get("unit_price") or 0),
            qty_val,
            it.get("unit") or "",
            it.get("box_spec") or "",
            f"=H{r}*I{r}",
            float(it["transfer_amount"]) if it.get("transfer_amount") is not None else "",
            it.get("transfer_account") or "",
            ms,
            wps_status,
            it.get("note") or it.get("match_note") or "",
        ]
        for ci, val in enumerate(vals, 1):
            c = ws2.cell(row=r, column=ci, value=val)
            c.font = body_font
            c.border = cell_border
            if ci in (8, 9, 12, 13):
                c.alignment = Alignment(horizontal="right", vertical="center")
                c.number_format = "#,##0.##"
            elif ci in (1, 2, 4, 10):
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.alignment = Alignment(horizontal="left", vertical="center")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_latest_excel(snapshot: dict[str, Any]) -> Path:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    data = build_excel_bytes(snapshot)
    LATEST_XLSX_PATH.write_bytes(data)
    return LATEST_XLSX_PATH
