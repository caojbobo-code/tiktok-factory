"""Multimodal Vision + Offline High-Precision Chinese OCR (RapidOCR) extractor for sales orders & transfer screenshots."""
from __future__ import annotations

import base64
import io
import json
import os
import re
import statistics
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
VPS_VISION_CFG_PATH = APP_DIR / "data" / "vision_config.json"
AI_VISION_CFG_PATH = ROOT_DIR / "config" / "ai_vision.json"

_RAPID_OCR_ENGINE = None

EXTRACTION_PROMPT = """你是一位极其严谨的中文批发贸易财务会计助手。
用户刚刚一次性上传了 1 张或多张图片（可能包含：销售单/送货单/采购单/手写单据，以及微信转账/支付宝转账/银行转账截图）。
请仔细阅读**所有图片**中的每一个字、小数点和数字，提取结构化账目信息，并严格返回**纯 JSON**（不要 Markdown 代码块、不要多余解释）。

必须返回如下 JSON 结构：
{
  "image_types": ["sales_order" 或 "transfer" 或 "both" 或 "other"],
  "order_date": "下单日期，格式 YYYY-MM-DD，没有则留空字符串",
  "order_no": "系统订单编号/单号，没有则留空字符串",
  "customer_name": "单据上的客户/供应商/往来方名称，没有则留空字符串",
  "warehouse": "发货仓库或物流备注，没有则留空字符串",
  "items": [
    {
      "product_name": "完整货品名称（如：乐奈爆浆芝麻丸100g白盒）",
      "unit_price": 6.2,
      "quantity": 5040,
      "unit": "盒",
      "amount": 31248.0,
      "box_spec": "箱数与箱规（如：105箱(5040盒) / 1箱=48.00盒），没有则留空",
      "note": "其他备注"
    }
  ],
  "order_total_printed": 31248.0,
  "transfer_amount": 31248.0,
  "transfer_account": "收款方或付款方昵称/姓名（如：宝宝(**庆)），没有则留空",
  "transfer_channel": "微信转账 / 支付宝 / 银行转账 / 空字符串",
  "transfer_time": "转账截图上的时间（如 14:02 或 2026-12-22 14:02），没有则留空",
  "notes": "其他值得提醒老板的信息（例如优惠、抹零、分批付款等）"
}

严格要求：
1. `image_types` 数组长度必须与传入图片数量一致，依次对应每张图的类型。
2. 数字字段（`unit_price`, `quantity`, `amount`, `order_total_printed`, `transfer_amount`）必须是纯数字（无逗号、无¥符号）；如果确实没有转账截图，`transfer_amount` 返回 null。
3. 如果只有转账截图、没有任何货品单据，`items` 可以为空数组 `[]`；如果单据中有多个货品，请逐行全部放入 `items`。
4. 务必反复核对小数点与位数（例如单价 6.2 × 数量 5040 = 31248），不要多写或少写 0！
"""


def _get_rapid_ocr():
    global _RAPID_OCR_ENGINE
    if _RAPID_OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR_ENGINE = RapidOCR()
    return _RAPID_OCR_ENGINE


def _load_vision_chain() -> list[dict[str, Any]]:
    # Always allow explicit user-configured domestic VLM in DB settings (e.g. DashScope / Volcengine Ark / SiliconFlow)
    try:
        import db

        s = db.get_settings()
        if s.get("vlm_api_key") and s.get("vlm_base_url") and s.get("vlm_model"):
            return [
                {
                    "provider": "custom_vlm",
                    "model": str(s["vlm_model"]).strip(),
                    "base_url": str(s["vlm_base_url"]).strip(),
                    "api_key": str(s["vlm_api_key"]).strip(),
                }
            ]
    except Exception:
        pass

    # If server explicitly prefers offline RapidOCR first (e.g. mainland China server without domestic VLM key)
    if os.environ.get("LAZY_LEDGER_OCR_ONLY", "").strip().lower() in ("1", "true", "yes"):
        return []

    cfg: dict[str, Any] = {}
    for p in (VPS_VISION_CFG_PATH, AI_VISION_CFG_PATH):
        if p.exists():
            try:
                cfg = json.loads(p.read_text(encoding="utf-8"))
                if cfg.get("api_key"):
                    break
            except Exception:
                continue

    chain: list[dict[str, Any]] = []
    # Explicit domestic VLM via env
    if os.environ.get("VLM_API_KEY") and os.environ.get("VLM_BASE_URL") and os.environ.get("VLM_MODEL"):
        chain.append(
            {
                "provider": "env_vlm",
                "model": os.environ["VLM_MODEL"].strip(),
                "base_url": os.environ["VLM_BASE_URL"].strip(),
                "api_key": os.environ["VLM_API_KEY"].strip(),
            }
        )

    api_key = str(os.environ.get("GEMINI_API_KEY") or cfg.get("api_key") or "").strip()
    if api_key:
        provider = str(cfg.get("provider") or "gemini").strip()
        model = str(os.environ.get("GEMINI_MODEL") or cfg.get("model") or "gemini-3.5-flash-lite").strip()
        base_url = str(cfg.get("base_url") or "https://generativelanguage.googleapis.com/v1beta").strip()
        if provider == "gemini" and model in ("", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.5-flash"):
            model = "gemini-3.5-flash-lite"
        chain.append({"provider": provider, "model": model, "base_url": base_url, "api_key": api_key})

    return chain


def _encode_image_for_vlm(img_bytes: bytes, max_width: int = 1600) -> str:
    im = Image.open(io.BytesIO(img_bytes))
    if im.mode != "RGB":
        im = im.convert("RGB")
    if im.width > max_width:
        new_h = max(1, int(im.height * (max_width / float(im.width))))
        im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\s*```$", "", txt)
    try:
        return json.loads(txt)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", txt)
        if m:
            return json.loads(m.group(0))
        raise ValueError(f"无法解析模型返回的 JSON：{txt[:300]}")


def _call_single_provider(images_b64: list[str], cfg: dict[str, Any], timeout: int = 15) -> dict[str, Any]:
    provider = cfg["provider"]
    model = cfg["model"]
    base_url = cfg["base_url"].rstrip("/")
    api_key = cfg["api_key"]
    is_gemini = provider == "gemini" or ("generativelanguage.googleapis.com" in base_url and "/openai" not in base_url)

    if is_gemini:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        parts: list[dict[str, Any]] = [{"text": EXTRACTION_PROMPT}]
        for idx, b64 in enumerate(images_b64, 1):
            parts.append({"text": f"[图片 {idx}]"})
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0.05, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="ignore"))
        cands = body.get("candidates") or []
        if not cands:
            raise RuntimeError(f"Gemini 空响应: {str(body)[:300]}")
        text_parts = [p.get("text", "") for p in cands[0].get("content", {}).get("parts", []) if "text" in p]
        return _extract_json_object("\n".join(text_parts))

    content: list[dict[str, Any]] = [{"type": "text", "text": EXTRACTION_PROMPT}]
    for idx, b64 in enumerate(images_b64, 1):
        content.append({"type": "text", "text": f"[图片 {idx}]"})
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    payload = {
        "model": model,
        "temperature": 0.05,
        "messages": [{"role": "user", "content": content}],
    }
    req = urllib.request.Request(
        base_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="ignore"))
    msg = body["choices"][0]["message"]["content"]
    return _extract_json_object(msg)


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = re.sub(r"[,¥￥元\s]", "", str(val))
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except Exception:
        return None


# ==============================================================================
# Built-in Offline RapidOCR High-Precision Chinese Table & Transfer Parser
# (Zero API cost, 100% mainland China native, ~1.5s on CPU)
# ==============================================================================

def _ocr_boxes(img_bytes: bytes) -> list[dict[str, Any]]:
    ocr = _get_rapid_ocr()
    res, _ = ocr(img_bytes)
    boxes: list[dict[str, Any]] = []
    for box, text, score in (res or []):
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        boxes.append(
            {
                "x1": min(xs),
                "x2": max(xs),
                "xc": (min(xs) + max(xs)) / 2.0,
                "y1": min(ys),
                "y2": max(ys),
                "yc": (min(ys) + max(ys)) / 2.0,
                "h": max(1.0, max(ys) - min(ys)),
                "text": str(text).strip(),
                "score": float(score),
            }
        )
    boxes.sort(key=lambda b: (b["yc"], b["x1"]))
    return boxes


def _group_rows(boxes: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    if not boxes:
        return []
    med_h = statistics.median([b["h"] for b in boxes]) if boxes else 20.0
    tol = max(10.0, med_h * 0.65)
    rows: list[list[dict[str, Any]]] = []
    for b in boxes:
        placed = False
        for row in rows:
            row_y = statistics.mean([x["yc"] for x in row])
            if abs(b["yc"] - row_y) <= tol:
                row.append(b)
                placed = True
                break
        if not placed:
            rows.append([b])
    for row in rows:
        row.sort(key=lambda x: x["x1"])
    rows.sort(key=lambda r: statistics.mean([x["yc"] for x in r]))
    return rows


def _classify_header_cell(text: str) -> str | None:
    t = re.sub(r"\s+", "", text)
    if any(k in t for k in ("货品名称", "产品名称", "商品名称", "品名", "货品", "品项")):
        return "name"
    if t in ("序号", "编号", "项次"):
        return "seq"
    if any(k in t for k in ("单价", "价格", "报价")):
        return "price"
    if any(k in t for k in ("数量", "件数", "订购数")):
        return "qty"
    if t in ("单位", "计量单位"):
        return "unit"
    if any(k in t for k in ("金额", "总计", "小计", "总价")):
        return "amount"
    if "箱数" in t:
        return "boxes"
    if any(k in t for k in ("箱规", "规格")):
        return "spec"
    return None


def _parse_sales_order_boxes(boxes: list[dict[str, Any]]) -> dict[str, Any]:
    rows = _group_rows(boxes)
    full_text = "\n".join(" ".join(c["text"] for c in r) for r in rows)

    # Extract order metadata
    order_no = ""
    m_no = re.search(r"(?:系统订单编号|订单编号|订单号|单据编号|单号)\s*[:：]\s*([A-Za-z0-9\-_]+)", full_text)
    if m_no:
        order_no = m_no.group(1).strip()

    order_date = ""
    m_dt = re.search(r"(?:下单时间|日期|制单日期|开单日期)\s*[:：]\s*(\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2})", full_text)
    if not m_dt:
        m_dt = re.search(r"(20\d{2}[-/]\d{1,2}[-/]\d{1,2})", full_text)
    if m_dt:
        order_date = re.sub(r"[年/.]", "-", m_dt.group(1)).rstrip("日")

    customer_name = ""
    m_cu = re.search(r"(?:客户|购货单位|收货单位)\s*[:：]\s*([^\s销售渠道系统订单联]+)", full_text)
    if m_cu:
        customer_name = m_cu.group(1).strip()

    warehouse = ""
    m_wh = re.search(r"(?:发货仓库|仓库)\s*[:：]\s*([^\s物流]+)", full_text)
    if m_wh:
        warehouse = m_wh.group(1).strip()

    # Locate table header row
    header_idx = -1
    col_map: dict[str, float] = {}
    for r_idx, r in enumerate(rows):
        found: dict[str, float] = {}
        for cell in r:
            role = _classify_header_cell(cell["text"])
            if role and role not in found:
                found[role] = cell["xc"]
        if len(found) >= 3 and ("name" in found or "price" in found or "qty" in found):
            header_idx = r_idx
            col_map = found
            break

    items: list[dict[str, Any]] = []
    order_total_printed: float | None = None

    if header_idx >= 0:
        ordered_cols = sorted(col_map.items(), key=lambda kv: kv[1])
        stop_words = ("合计", "总计", "客户备注", "备注", "发货仓库", "收款账号", "户名", "物流公司", "制单人")

        for r in rows[header_idx + 1 :]:
            row_joined = "".join(c["text"] for c in r)
            if any(row_joined.startswith(sw) or (sw in ("合计", "总计") and any(c["text"].strip() in ("合计", "总计") for c in r)) for sw in stop_words):
                # Capture printed total on 合计/总计 row
                if "合计" in row_joined or "总计" in row_joined:
                    nums = [_to_float(c["text"]) for c in r if _to_float(c["text"]) is not None]
                    if nums:
                        order_total_printed = max(nums)
                break

            row_fields: dict[str, list[str]] = {}
            for cell in r:
                # Assign to nearest column center
                nearest_role = min(ordered_cols, key=lambda kv: abs(cell["xc"] - kv[1]))[0]
                row_fields.setdefault(nearest_role, []).append(cell["text"])

            name = " ".join(row_fields.get("name", [])).strip()
            price = _to_float(" ".join(row_fields.get("price", [])))
            qty = _to_float(" ".join(row_fields.get("qty", [])))
            amt = _to_float(" ".join(row_fields.get("amount", [])))
            unit = " ".join(row_fields.get("unit", [])).strip()
            box_parts = [x for x in [" ".join(row_fields.get("boxes", [])).strip(), " ".join(row_fields.get("spec", [])).strip()] if x]
            box_spec = " / ".join(box_parts)

            if name or (price is not None and qty is not None) or amt is not None:
                items.append(
                    {
                        "product_name": name or "未命名货品",
                        "unit_price": price,
                        "quantity": qty,
                        "unit": unit,
                        "amount": amt,
                        "box_spec": box_spec,
                        "note": "",
                    }
                )
    else:
        # Fallback for simple unheaded tables: detect rows containing [Chinese name] + numbers where a*b ≈ c
        for r in rows:
            texts = [c["text"] for c in r]
            joined = " ".join(texts)
            if any(k in joined for k in ("总计", "合计", "收款账号", "户名", "开户行")):
                continue
            nums = [n for n in (_to_float(t) for t in texts) if n is not None and n > 0]
            name_parts = [t for t in texts if re.search(r"[\u4e00-\u9fff]", t) and not re.fullmatch(r"[盒件箱个瓶袋包支套斤kg]+", t)]
            if name_parts and len(nums) >= 2:
                # Try to find a * b ≈ c among nums
                price, qty, amt = nums[0], nums[1], (nums[2] if len(nums) >= 3 else round(nums[0] * nums[1], 2))
                if len(nums) >= 3 and abs(nums[0] * nums[1] - nums[2]) <= max(1.0, nums[2] * 0.02):
                    price, qty, amt = nums[0], nums[1], nums[2]
                items.append(
                    {
                        "product_name": " ".join(name_parts).strip(),
                        "unit_price": price,
                        "quantity": qty,
                        "unit": "",
                        "amount": amt,
                        "box_spec": "",
                        "note": "",
                    }
                )

    return {
        "order_date": order_date,
        "order_no": order_no,
        "customer_name": customer_name,
        "warehouse": warehouse,
        "items": items,
        "order_total_printed": order_total_printed,
    }


def _parse_transfer_boxes(boxes: list[dict[str, Any]]) -> dict[str, Any]:
    rows = _group_rows(boxes)
    full_text = "\n".join(" ".join(c["text"] for c in r) for r in rows)

    transfer_amount: float | None = None
    amt_y: float | None = None
    for b in boxes:
        m = re.search(r"[¥￥]\s*([\d,]+(?:\.\d{1,2})?)", b["text"])
        if m:
            val = _to_float(m.group(1))
            if val is not None and (transfer_amount is None or val > transfer_amount):
                transfer_amount = val
                amt_y = b["yc"]
    if transfer_amount is None:
        # Try standalone decimal like 31248.00
        for b in boxes:
            if re.fullmatch(r"[\d,]+\.\d{2}", b["text"].replace(" ", "")):
                val = _to_float(b["text"])
                if val is not None and (transfer_amount is None or val > transfer_amount):
                    transfer_amount = val
                    amt_y = b["yc"]

    transfer_time = ""
    m_t = re.search(r"(20\d{2}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?)", full_text)
    if not m_t:
        m_t = re.search(r"\b([012]?\d:\d{2})\b", full_text)
    if m_t:
        transfer_time = m_t.group(1)

    channel = "微信转账"
    if "支付宝" in full_text:
        channel = "支付宝"
    elif any(k in full_text for k in ("银行", "支行", "网银", "回单", "汇款")):
        channel = "银行转账"

    # Counterparty account: line immediately above amount, or containing (**...)
    account = ""
    for b in boxes:
        if "(*" in b["text"] or "（*" in b["text"]:
            account = b["text"].strip()
            break
    if not account and amt_y is not None:
        above = [
            b
            for b in boxes
            if b["yc"] < amt_y - 10
            and amt_y - b["yc"] < 260
            and not re.search(r"^(?:\d{1,2}:\d{2}|你收到了|完成|转账|5G|4G|!!)", b["text"])
        ]
        if above:
            account = above[-1]["text"].strip()

    return {
        "transfer_amount": transfer_amount,
        "transfer_account": account,
        "transfer_channel": channel,
        "transfer_time": transfer_time,
    }


def _extract_with_rapidocr(image_bytes_list: list[bytes]) -> dict[str, Any]:
    merged: dict[str, Any] = {
        "image_types": [],
        "order_date": "",
        "order_no": "",
        "customer_name": "",
        "warehouse": "",
        "items": [],
        "order_total_printed": None,
        "transfer_amount": None,
        "transfer_account": "",
        "transfer_channel": "",
        "transfer_time": "",
        "notes": "",
    }

    for img_bytes in image_bytes_list:
        boxes = _ocr_boxes(img_bytes)
        joined = " ".join(b["text"] for b in boxes)
        is_order = (
            sum(1 for kw in ("销售单", "送货单", "采购单", "货品名称", "产品名称", "商品名称", "单价", "数量", "金额", "箱规") if kw in joined)
            >= 3
        )
        is_transfer = bool(re.search(r"[¥￥]\s*\d", joined)) or any(
            kw in joined for kw in ("转账", "完成", "已收款", "已存入", "交易成功", "付款成功", "向你转账", "（*", "(*")
        )

        if is_order and not is_transfer:
            doc_type = "sales_order"
        elif is_transfer and not is_order:
            doc_type = "transfer"
        elif is_order and is_transfer:
            doc_type = "both"
        else:
            # Try order parse; if items found treat as order
            doc_type = "sales_order"

        merged["image_types"].append(doc_type)

        if doc_type in ("sales_order", "both"):
            od = _parse_sales_order_boxes(boxes)
            if od["order_date"] and not merged["order_date"]:
                merged["order_date"] = od["order_date"]
            if od["order_no"] and not merged["order_no"]:
                merged["order_no"] = od["order_no"]
            if od["customer_name"] and not merged["customer_name"]:
                merged["customer_name"] = od["customer_name"]
            if od["warehouse"] and not merged["warehouse"]:
                merged["warehouse"] = od["warehouse"]
            if od["order_total_printed"] is not None:
                merged["order_total_printed"] = od["order_total_printed"]
            merged["items"].extend(od["items"])

        if doc_type in ("transfer", "both"):
            tr = _parse_transfer_boxes(boxes)
            if tr["transfer_amount"] is not None:
                merged["transfer_amount"] = (merged["transfer_amount"] or 0.0) + tr["transfer_amount"]
            if tr["transfer_account"] and not merged["transfer_account"]:
                merged["transfer_account"] = tr["transfer_account"]
            if tr["transfer_channel"] and not merged["transfer_channel"]:
                merged["transfer_channel"] = tr["transfer_channel"]
            if tr["transfer_time"] and not merged["transfer_time"]:
                merged["transfer_time"] = tr["transfer_time"]

    return merged


def _normalize_and_verify(raw: dict[str, Any], image_count: int, provider_used: str) -> dict[str, Any]:
    raw_items = raw.get("items") or []
    cleaned_items: list[dict[str, Any]] = []
    math_notes: list[str] = []

    for it in raw_items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("product_name") or "").strip()
        price = _to_float(it.get("unit_price"))
        qty = _to_float(it.get("quantity"))
        amt = _to_float(it.get("amount"))

        if not name and price is None and qty is None and amt is None:
            continue

        if price is None and qty and qty > 0 and amt is not None:
            price = round(amt / qty, 4)
        if qty is None and price and price > 0 and amt is not None:
            qty = round(amt / price, 4)
        price = float(price or 0.0)
        qty = float(qty or 0.0)
        computed = round(price * qty, 2)

        if amt is not None and computed > 0 and abs(computed - amt) > 0.05:
            math_notes.append(f"「{name}」单价×数量={computed:,.2f}，单据打印金额={amt:,.2f}，已按公式计算")

        final_amount = computed if computed > 0 else round(float(amt or 0.0), 2)
        cleaned_items.append(
            {
                "product_name": name or "未命名货品",
                "unit_price": round(price, 4),
                "quantity": int(qty) if float(qty).is_integer() else round(qty, 4),
                "unit": str(it.get("unit") or "").strip(),
                "amount": final_amount,
                "box_spec": str(it.get("box_spec") or "").strip(),
                "note": str(it.get("note") or "").strip(),
            }
        )

    transfer_amount = _to_float(raw.get("transfer_amount"))
    transfer_account = str(raw.get("transfer_account") or "").strip()
    transfer_channel = str(raw.get("transfer_channel") or "").strip()
    transfer_time = str(raw.get("transfer_time") or "").strip()
    order_date = str(raw.get("order_date") or "").strip()
    order_no = str(raw.get("order_no") or "").strip()
    customer_name = str(raw.get("customer_name") or "").strip()
    warehouse = str(raw.get("warehouse") or "").strip()

    if not cleaned_items and transfer_amount is not None and transfer_amount > 0:
        label = f"转账待补品名（{transfer_account or transfer_channel or '转账'}）"
        cleaned_items.append(
            {
                "product_name": label,
                "unit_price": round(transfer_amount, 2),
                "quantity": 1,
                "unit": "笔",
                "amount": round(transfer_amount, 2),
                "box_spec": "",
                "note": "仅收到转账截图，请在表格中补充品名/单价/数量",
            }
        )
        match_status = "transfer_only"
        match_note = f"仅识别到转账 ¥{transfer_amount:,.2f}（待补充销售单明细）"
        order_total = round(transfer_amount, 2)
    else:
        order_total = round(sum(float(x["amount"] or 0) for x in cleaned_items), 2)
        if transfer_amount is not None:
            diff = round(transfer_amount - order_total, 2)
            if abs(diff) <= 0.05:
                match_status = "matched"
                match_note = f"金额完全一致（单据 ¥{order_total:,.2f} = 转账 ¥{transfer_amount:,.2f}）"
            else:
                sign = "+" if diff > 0 else ""
                match_status = "mismatch"
                match_note = f"金额有差异：单据 ¥{order_total:,.2f} vs 转账 ¥{transfer_amount:,.2f}（差额 {sign}¥{diff:,.2f}）"
        else:
            match_status = "order_only"
            match_note = "已录单据（未附转账截图）"

    if math_notes:
        match_note = f"{match_note}；{'；'.join(math_notes)}"

    img_types = raw.get("image_types")
    if not isinstance(img_types, list) or len(img_types) != image_count:
        img_types = ["sales_order" if i == 0 else "transfer" for i in range(image_count)]

    return {
        "provider_used": provider_used,
        "image_types": [str(t or "other") for t in img_types],
        "order_date": order_date,
        "order_no": order_no,
        "customer_name": customer_name,
        "warehouse": warehouse,
        "items": cleaned_items,
        "order_total": order_total,
        "order_total_printed": _to_float(raw.get("order_total_printed")),
        "transfer_amount": round(transfer_amount, 2) if transfer_amount is not None else None,
        "transfer_account": transfer_account,
        "transfer_channel": transfer_channel,
        "transfer_time": transfer_time,
        "match_status": match_status,
        "match_note": match_note,
        "notes": str(raw.get("notes") or "").strip(),
    }


def extract_from_images(image_bytes_list: list[bytes]) -> dict[str, Any]:
    if not image_bytes_list:
        raise ValueError("请至少上传一张销售单或转账截图")

    errors: list[str] = []
    # Tier 1: Cloud VLM (if configured & reachable, e.g. DashScope / Ark / Gemini)
    chain = _load_vision_chain()
    if chain:
        b64_list = [_encode_image_for_vlm(b) for b in image_bytes_list]
        for cfg in chain:
            try:
                raw = _call_single_provider(b64_list, cfg, timeout=18)
                return _normalize_and_verify(raw, len(image_bytes_list), f"{cfg['provider']}/{cfg['model']}")
            except Exception as exc:
                errors.append(f"{cfg['provider']}/{cfg['model']}: {exc}")

    # Tier 2: Built-in Offline RapidOCR High-Precision Chinese Engine ($0, 100% mainland China native!)
    try:
        raw_ocr = _extract_with_rapidocr(image_bytes_list)
        return _normalize_and_verify(raw_ocr, len(image_bytes_list), "rapidocr/local-cn-ppocrv4")
    except Exception as exc:
        errors.append(f"rapidocr: {exc}")

    raise RuntimeError("所有识图通道均调用失败：" + " | ".join(errors))


def format_boss_report(
    *,
    customer_tag: str,
    extracted: dict[str, Any],
    customer_total: float,
    customer_item_count: int,
    all_grand_total: float,
    all_item_count: int,
    wps_msg: str = "",
    duplicate_warn: dict[str, Any] | None = None,
) -> str:
    lines: list[str] = [f"✅ 已记入【{customer_tag}】对账表！"]
    if duplicate_warn:
        lines.append(
            f"⚠️ 提醒：检测到疑似重复单（原归属「{duplicate_warn.get('customer_tag', '')}」{duplicate_warn.get('created_at', '')}），本次仍已入账，如重复可一键删除。"
        )

    lines.append("━━━━━━━━━━━━━━")
    lines.append(f"👤 归属客户：{customer_tag}")
    for idx, it in enumerate(extracted.get("items") or [], 1):
        prefix = f"{idx}. " if len(extracted.get("items") or []) > 1 else ""
        unit = it.get("unit") or ""
        qty_str = f"{int(it['quantity'])}" if float(it["quantity"]).is_integer() else f"{it['quantity']}"
        price_str = f"{it['unit_price']:g}"
        lines.append(f"📦 {prefix}品名：{it['product_name']}")
        lines.append(f"💰 单价：¥{price_str} × 数量：{qty_str}{unit} = ¥{it['amount']:,.2f}")
        if it.get("box_spec"):
            lines.append(f"📐 箱规：{it['box_spec']}")

    if extracted.get("order_no") or extracted.get("order_date"):
        meta = " ｜ ".join(
            x for x in [extracted.get("order_date"), f"单号 {extracted['order_no']}" if extracted.get("order_no") else ""] if x
        )
        lines.append(f"📋 单据：{meta}")
    if extracted.get("customer_name"):
        lines.append(f"🏢 发货/单据抬头：{extracted['customer_name']}")

    status_icon = {
        "matched": "✅",
        "mismatch": "⚠️",
        "order_only": "📄",
        "transfer_only": "💳",
    }.get(extracted.get("match_status", ""), "ℹ️")
    t_acct = f"（{extracted['transfer_account']}）" if extracted.get("transfer_account") else ""
    lines.append(f"💳 核对：{status_icon} {extracted.get('match_note', '')}{t_acct}")
    lines.append("━━━━━━━━━━━━━━")
    lines.append(f"📊 【{customer_tag}】累计 {customer_item_count} 条，小计：¥{customer_total:,.2f}")
    lines.append(f"🏦 全部客户共 {all_item_count} 条，全盘总计：¥{all_grand_total:,.2f}")
    if wps_msg:
        lines.append(f"☁️ 金山文档：{wps_msg}")
    return "\n".join(lines)
