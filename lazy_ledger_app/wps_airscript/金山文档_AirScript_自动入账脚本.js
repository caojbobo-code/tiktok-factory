/**
 * 懒人AI记账助手 · WPS / 金山文档 AirScript 分客自动入账脚本（支持 邦哥 / q 独立分表 + 总账汇总）
 *
 * 使用步骤：
 * 1. 打开你的金山文档在线表格（微信/WPS均可直开）
 * 2. 顶部点「效率」->「高级开发」->「AirScript 脚本编辑器」-> 新建脚本
 * 3. 把本文件全部代码粘贴进去并保存
 * 4. 右上角打开「Webhook」开关，复制 Webhook 地址和 AirScript-Token 填回懒人记账助手网页即可！
 *
 * 自动分表逻辑：
 * - 发给「邦哥」的单据自动写入【邦哥】工作表（独立总计公式 + 收款账号）
 * - 发给「q」的单据自动写入【q】工作表（独立总计公式 + 收款账号）
 * - 同时把全量流水写入【凭证核对明细】工作表，随时查账！
 */

function getOrCreateSheet(name) {
  try {
    return Application.Sheets.Item(name);
  } catch (e) {
    const ws = Application.Sheets.Add(undefined, Application.Sheets.Item(Application.Sheets.Count));
    ws.Name = name;
    return ws;
  }
}

function findTotalRow(sheet) {
  for (let r = 2; r <= 600; r++) {
    const v = String(sheet.Range(`A${r}`).Value2 || "").trim();
    if (v === "总计" || v === "合计") {
      return r;
    }
  }
  return -1;
}

function initCustomerTemplate(sheet, bankLine1, bankLine2) {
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
  if (first === "归属客户") return;
  const headers = [
    "归属客户", "入账时间", "下单日期", "系统订单号", "单据抬头", "产品名称",
    "价格", "数量", "单位", "箱规", "订单金额", "转账金额", "转账对象", "核对状态", "备注"
  ];
  const cols = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O"];
  for (let i = 0; i < headers.length; i++) {
    ws2.Range(`${cols[i]}1`).Value2 = headers[i];
  }
}

function appendAuditRow(ws2, rowValues) {
  ensureAuditSheetHeader(ws2);
  let nextRow = 2;
  for (let r = 2; r <= 3000; r++) {
    const v = String(ws2.Range(`F${r}`).Value2 || "").trim();
    const t = String(ws2.Range(`A${r}`).Value2 || "").trim();
    if (!v && !t) {
      nextRow = r;
      break;
    }
  }
  const cols = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O"];
  for (let i = 0; i < rowValues.length && i < cols.length; i++) {
    ws2.Range(`${cols[i]}${nextRow}`).Value2 = rowValues[i];
  }
}

function writeFullCustomerSheet(sheet, items, bankLine1, bankLine2) {
  sheet.UsedRange.ClearContents();
  sheet.Range("A1").Value2 = "产品名称";
  sheet.Range("B1").Value2 = "价格";
  sheet.Range("C1").Value2 = "数量";
  sheet.Range("D1").Value2 = "总计";

  let r = 2;
  for (let i = 0; i < items.length; i++) {
    const it = items[i];
    sheet.Range(`A${r}`).Value2 = it.product_name || "";
    sheet.Range(`B${r}`).Value2 = Number(it.unit_price || 0);
    sheet.Range(`C${r}`).Value2 = Number(it.quantity || 0);
    sheet.Range(`D${r}`).Formula = `=B${r}*C${r}`;
    r += 1;
  }

  const totalRow = r;
  sheet.Range(`A${totalRow}`).Value2 = "总计";
  sheet.Range(`D${totalRow}`).Formula = totalRow > 2 ? `=SUM(D2:D${totalRow - 1})` : "=0";
  sheet.Range(`A${totalRow + 2}`).Value2 = bankLine1 || "收款账号： 6210286016894667";
  sheet.Range(`A${totalRow + 3}`).Value2 = bankLine2 || "户名:曹剑波 开户行:浙江稠州商业银行永康支行";
}

function main() {
  const argv = (typeof Context !== "undefined" && Context.argv) ? Context.argv : {};
  const action = argv.action || "ping";

  if (action === "ping") {
    return {
      ok: true,
      message: "金山文档分客自动入账 Webhook 连通成功！",
      sheetName: Application.ActiveSheet.Name
    };
  }

  const auditSheet = getOrCreateSheet("凭证核对明细");

  if (action === "append") {
    const items = argv.items || [];
    const batch = argv.batch || {};
    const customerTag = String(argv.customer_tag || batch.customer_tag || "待归属").trim() || "待归属";
    if (!items.length) {
      return { ok: false, message: "没有需要写入的货品明细" };
    }

    const custSheet = getOrCreateSheet(customerTag);
    let totalRow = findTotalRow(custSheet);
    if (totalRow < 2) {
      totalRow = initCustomerTemplate(custSheet, argv.bank_account_line, argv.bank_holder_line);
    }

    let added = 0;
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      custSheet.Rows(`${totalRow}:${totalRow}`).Insert();
      custSheet.Range(`A${totalRow}`).Value2 = it.product_name || "";
      custSheet.Range(`B${totalRow}`).Value2 = Number(it.unit_price || 0);
      custSheet.Range(`C${totalRow}`).Value2 = Number(it.quantity || 0);
      custSheet.Range(`D${totalRow}`).Formula = `=B${totalRow}*C${totalRow}`;

      appendAuditRow(auditSheet, [
        customerTag,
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

    const lastItemRow = totalRow - 1;
    custSheet.Range(`A${totalRow}`).Value2 = "总计";
    custSheet.Range(`D${totalRow}`).Formula = lastItemRow >= 2 ? `=SUM(D2:D${lastItemRow})` : "=0";

    return {
      ok: true,
      customer: customerTag,
      added: added,
      message: `已写入金山文档【${customerTag}】分表（新增 ${added} 条）`
    };
  }

  if (action === "full_rebuild") {
    const items = argv.items || [];
    const baseCustomers = argv.customers || ["邦哥", "q"];
    const byCustomer = {};
    for (let i = 0; i < baseCustomers.length; i++) {
      byCustomer[baseCustomers[i]] = [];
    }
    for (let i = 0; i < items.length; i++) {
      const tag = String(items[i].customer_tag || "待归属").trim() || "待归属";
      if (!byCustomer[tag]) byCustomer[tag] = [];
      byCustomer[tag].push(items[i]);
    }

    const names = Object.keys(byCustomer);
    for (let i = 0; i < names.length; i++) {
      const cname = names[i];
      if (cname === "待归属" && byCustomer[cname].length === 0) continue;
      const ws = getOrCreateSheet(cname);
      writeFullCustomerSheet(ws, byCustomer[cname], argv.bank_account_line, argv.bank_holder_line);
    }

    // 重建凭证核对明细
    auditSheet.UsedRange.ClearContents();
    ensureAuditSheetHeader(auditSheet);
    const cols = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O"];
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      const r = i + 2;
      const vals = [
        it.customer_tag || "待归属",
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
        auditSheet.Range(`${cols[c]}${r}`).Value2 = vals[c];
      }
    }

    return {
      ok: true,
      count: items.length,
      sheets: names,
      message: `已按客户全量同步 ${items.length} 条记录到金山文档（分表：${names.join(" / ")}）`
    };
  }

  return { ok: false, message: `未知 action: ${action}` };
}

main();
