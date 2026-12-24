/**
 * 懒人AI记账助手 · WPS / 金山文档 AirScript 自动入账脚本
 *
 * 使用步骤：
 * 1. 打开你的金山文档在线表格（微信/WPS均可直开）
 * 2. 顶部点「效率」->「高级开发」->「AirScript 脚本编辑器」-> 新建脚本
 * 3. 把本文件全部代码粘贴进去并保存
 * 4. 右上角打开「Webhook」开关，复制 Webhook 地址和 AirScript-Token 填回懒人记账助手网页即可！
 *
 * 支持 3 种动作（通过 Context.argv.action 自动分发）：
 * - ping         : 测试连通
 * - append       : 追加新订单行（自动插在「总计」上方，写 =B*C 和 =SUM 公式，不破坏底部收款账号）
 * - full_rebuild : 一键把本地总账全部覆盖同步到金山文档 Sheet1 + Sheet2
 */

function getOrCreateSheet(name, fallbackFirst) {
  try {
    return Application.Sheets.Item(name);
  } catch (e) {
    if (fallbackFirst) {
      return Application.ActiveSheet;
    }
    const ws = Application.Sheets.Add(undefined, Application.Sheets.Item(Application.Sheets.Count));
    ws.Name = name;
    return ws;
  }
}

function findTotalRow(sheet) {
  const maxScan = 500;
  for (let r = 2; r <= maxScan; r++) {
    const v = String(sheet.Range(`A${r}`).Value2 || "").trim();
    if (v === "总计" || v === "合计") {
      return r;
    }
  }
  return -1;
}

function initMainTemplate(sheet, bankLine1, bankLine2) {
  sheet.Range("A1").Value2 = "产品名称";
  sheet.Range("B1").Value2 = "价格";
  sheet.Range("C1").Value2 = "数量";
  sheet.Range("D1").Value2 = "总计";

  sheet.Range("A2").Value2 = "总计";
  sheet.Range("D2").Value2 = 0;

  sheet.Range("A4").Value2 = bankLine1 || "收款账号： 6210286016894667";
  sheet.Range("A5").Value2 = bankLine2 || "户名:曹剑波 开户行:浙江稠州商业银行永康支行";
  return 2;
}

function ensureAuditSheetHeader(ws2) {
  const first = String(ws2.Range("A1").Value2 || "").trim();
  if (first === "入账时间") return;
  const headers = [
    "入账时间", "下单日期", "系统订单号", "往来客户", "产品名称",
    "价格", "数量", "单位", "箱规", "订单金额", "转账金额", "转账对象", "核对状态", "备注"
  ];
  const cols = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N"];
  for (let i = 0; i < headers.length; i++) {
    ws2.Range(`${cols[i]}1`).Value2 = headers[i];
  }
}

function appendAuditRow(ws2, rowValues) {
  ensureAuditSheetHeader(ws2);
  let nextRow = 2;
  for (let r = 2; r <= 2000; r++) {
    const v = String(ws2.Range(`E${r}`).Value2 || "").trim();
    const t = String(ws2.Range(`A${r}`).Value2 || "").trim();
    if (!v && !t) {
      nextRow = r;
      break;
    }
  }
  const cols = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N"];
  for (let i = 0; i < rowValues.length && i < cols.length; i++) {
    ws2.Range(`${cols[i]}${nextRow}`).Value2 = rowValues[i];
  }
}

function main() {
  const argv = (typeof Context !== "undefined" && Context.argv) ? Context.argv : {};
  const action = argv.action || "ping";

  if (action === "ping") {
    return {
      ok: true,
      message: "金山文档 AirScript Webhook 连通成功！",
      sheetName: Application.ActiveSheet.Name
    };
  }

  const sheet1 = Application.Sheets.Item(1);
  const sheet2 = getOrCreateSheet("凭证核对明细", false);

  if (action === "append") {
    const items = argv.items || [];
    const batch = argv.batch || {};
    if (!items.length) {
      return { ok: false, message: "没有需要写入的货品明细" };
    }

    let totalRow = findTotalRow(sheet1);
    if (totalRow < 2) {
      totalRow = initMainTemplate(sheet1, argv.bank_account_line, argv.bank_holder_line);
    }

    let added = 0;
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      // 在「总计」行上方插入 1 行，底部「总计」和收款账号自动顺延下移
      sheet1.Rows(`${totalRow}:${totalRow}`).Insert();
      sheet1.Range(`A${totalRow}`).Value2 = it.product_name || "";
      sheet1.Range(`B${totalRow}`).Value2 = Number(it.unit_price || 0);
      sheet1.Range(`C${totalRow}`).Value2 = Number(it.quantity || 0);
      sheet1.Range(`D${totalRow}`).Formula = `=B${totalRow}*C${totalRow}`;

      appendAuditRow(sheet2, [
        batch.created_at || "",
        batch.order_date || "",
        batch.order_no || "",
        batch.customer_name || "",
        it.product_name || "",
        Number(it.unit_price || 0),
        Number(it.quantity || 0),
        it.unit || "",
        it.box_spec || "",
        Number(it.line_total || 0),
        batch.transfer_amount !== null && batch.transfer_amount !== undefined ? Number(batch.transfer_amount) : "",
        batch.transfer_account || "",
        batch.match_note || batch.match_status || "",
        it.note || ""
      ]);

      totalRow += 1;
      added += 1;
    }

    // 重算「总计」行公式
    const lastItemRow = totalRow - 1;
    sheet1.Range(`A${totalRow}`).Value2 = "总计";
    sheet1.Range(`D${totalRow}`).Formula = lastItemRow >= 2 ? `=SUM(D2:D${lastItemRow})` : "=0";

    return {
      ok: true,
      added: added,
      totalRow: totalRow,
      message: `已向金山文档写入 ${added} 条明细，总计公式已自动更新`
    };
  }

  if (action === "full_rebuild") {
    const items = argv.items || [];
    sheet1.UsedRange.ClearContents();
    sheet1.Range("A1").Value2 = "产品名称";
    sheet1.Range("B1").Value2 = "价格";
    sheet1.Range("C1").Value2 = "数量";
    sheet1.Range("D1").Value2 = "总计";

    let r = 2;
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      sheet1.Range(`A${r}`).Value2 = it.product_name || "";
      sheet1.Range(`B${r}`).Value2 = Number(it.unit_price || 0);
      sheet1.Range(`C${r}`).Value2 = Number(it.quantity || 0);
      sheet1.Range(`D${r}`).Formula = `=B${r}*C${r}`;
      r += 1;
    }

    const totalRow = r;
    sheet1.Range(`A${totalRow}`).Value2 = "总计";
    sheet1.Range(`D${totalRow}`).Formula = totalRow > 2 ? `=SUM(D2:D${totalRow - 1})` : "=0";
    sheet1.Range(`A${totalRow + 2}`).Value2 = argv.bank_account_line || "收款账号： 6210286016894667";
    sheet1.Range(`A${totalRow + 3}`).Value2 = argv.bank_holder_line || "户名:曹剑波 开户行:浙江稠州商业银行永康支行";

    // 同步重建 Sheet2 凭证核对明细
    sheet2.UsedRange.ClearContents();
    ensureAuditSheetHeader(sheet2);
    const cols = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N"];
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      const rowNum = i + 2;
      const vals = [
        it.created_at || "",
        it.order_date || "",
        it.order_no || "",
        it.customer_name || "",
        it.product_name || "",
        Number(it.unit_price || 0),
        Number(it.quantity || 0),
        it.unit || "",
        it.box_spec || "",
        Number(it.line_total || 0),
        it.transfer_amount !== null && it.transfer_amount !== undefined ? Number(it.transfer_amount) : "",
        it.transfer_account || "",
        it.match_status || "",
        it.note || ""
      ];
      for (let c = 0; c < vals.length; c++) {
        sheet2.Range(`${cols[c]}${rowNum}`).Value2 = vals[c];
      }
    }

    return {
      ok: true,
      count: items.length,
      message: `已全量同步 ${items.length} 条记录到金山文档在线表格！`
    };
  }

  return { ok: false, message: `未知 action: ${action}` };
}

main();
