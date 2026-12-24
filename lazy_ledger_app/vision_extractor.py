"""V3 Multimodal Vision + Offline Chinese OCR (RapidOCR) + PDF/Contract extractor."""
from __future__ import annotations

import base64
import io
import json
import os
import re
import statistics
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
VPS_VISION_CFG_PATH = APP_DIR / "data" / "vision_config.json"
AI_VISION_CFG_PATH = ROOT_DIR / "config" / "ai_vision.json"

_RAPID_OCR_ENGINE = None

EXTRACTION_PROMPT = """你是一位极其严谨的中文批发贸易财务会计与法务助理。
用户刚刚上传了 1 个或多个文件（可能包含：图片销售单/送货单/采购单/手写单据、微信/支付宝/银行转账截图、电子发票 PDF、或购销/采购合同 PDF）。
请仔细阅读**所有文件和每一页**的每一个字、小数点和数字，提取结构化账目与合同信息，并严格返回**纯 JSON**（不要 Markdown 代码块、不要多余解释）。

必须返回如下 JSON 结构：
{
  "image_types": ["sales_order" 或 "transfer" 或 "contract" 或 "both" 或 "other"],
  "order_date": "下单/签订日期，格式 YYYY-MM-DD，没有则留空字符串",
  "order_no": "系统订单编号/合同编号/单号，没有则留空字符串",
  "customer_name": "单据上的客户/甲方/供应商名称，没有则留空字符串",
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
  "contract_info": {
    "is_contract": false,
    "contract_title": "合同标题（非合同留空）",
    "contract_no": "合同编号（非合同留空）",
    "party_a": "甲方（非合同留空）",
    "party_b": "乙方（非合同留空）",
    "sign_date": "签订日期（非合同留空）",
    "total_amount": null,
    "payment_terms": "付款方式/定金尾款/账期要点（非合同留空）",
    "delivery_terms": "交货期/交货地点要点（非合同留空）",
    "key_clauses": "质保/开票/违约等关键要点（非合同留空）"
  },
  "notes": "其他值得提醒老板的信息"
}

严格要求：
1. `image_types` 数组长度必须与传入文件数量一致。
2. 数字字段必须是纯数字（无逗号、无¥符号）；如果没有转账记录，`transfer_amount` 返回 null。
3. 如果是 PDF 合同：除了提取 `contract_info`，还必须把合同中的每一个产品明细行全部提取到 `items` 数组中！
4. 务必反复核对小数点与位数（如 6.2 × 5040 = 31248），不要多写或少写 0！
"""


def _is_pdf_bytes(raw: bytes, filename: str = "", mime_type: str = "") -> bool:
    b = bytes(raw)
    if b[:5] == b"%PDF-":
        return True
    if filename.lower().endswith(".pdf"):
        return True
    if "pdf" in (mime_type or "").lower():
        return True
    return False


def _normalize_image_bytes(raw: bytes | bytearray, max_width: int = 1800) -> bytes:
    """Coerce bytearray -> bytes, apply EXIF auto-rotation, convert to crisp RGB JPEG bytes."""
    b = bytes(raw)
    im = Image.open(io.BytesIO(b))
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    if im.mode != "RGB":
        im = im.convert("RGB")
    if im.width > max_width:
        new_h = max(1, int(im.height * (max_width / float(im.width))))
        im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _get_rapid_ocr():
    global _RAPID_OCR_ENGINE
    if _RAPID_OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR_ENGINE = RapidOCR()
    return _RAPID_OCR_ENGINE


def _load_vision_chain() -> list[dict[str, Any]]:
    # Priority 1: Explicit user-configured VLM / Gemini Relay in DB settings
    try:
        import db

        s = db.get_settings()
        if s.get("vlm_api_key") and s.get("vlm_base_url"):
            prov = str(s.get("vlm_provider") or "").strip().lower()
            base_url = str(s["vlm_base_url"]).strip()
            model = str(s.get("vlm_model") or "gemini-3.5-flash-lite").strip()
            if not prov:
                prov = "gemini" if ("generativelanguage" in base_url or "v1beta" in base_url or "gemini" in model.lower()) else "openai"
            return [
                {
                    "provider": prov,
                    "model": model,
                    "base_url": base_url,
                    "api_key": str(s["vlm_api_key"]).strip(),
                }
            ]
    except Exception:
        pass

    # If server runs in mainland China offline-first mode and user hasn't set a relay/domestic VLM yet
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
    if os.environ.get("VLM_API_KEY") and os.environ.get("VLM_BASE_URL"):
        chain.append(
            {
                "provider": os.environ.get("VLM_PROVIDER", "openai").strip(),
                "model": os.environ.get("VLM_MODEL", "qwen-vl-max").strip(),
                "base_url": os.environ["VLM_BASE_URL"].strip(),
                "api_key": os.environ["VLM_API_KEY"].strip(),
            }
        )

    api_key = str(os.environ.get("GEMINI_API_KEY") or cfg.get("api_key") or "").strip()
    if api_key:
        provider = str(cfg.get("provider") or "gemini").strip()
        model = str(os.environ.get("GEMINI_MODEL") or cfg.get("model") or "gemini-3.5-flash-lite").strip()
        base_url = str(os.environ.get("GEMINI_BASE_URL") or cfg.get("base_url") or "https://generativelanguage.googleapis.com/v1beta").strip()
        if provider == "gemini" and model in ("", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.5-flash"):
            model = "gemini-3.5-flash-lite"
        chain.append({"provider": provider, "model": model, "base_url": base_url, "api_key": api_key})

    return chain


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


def _render_pdf_pages_for_vlm(pdf_bytes: bytes, max_pages: int = 8) -> tuple[str, list[bytes]]:
    """Extract embedded text + render pages to JPEG bytes via PyMuPDF."""
    import fitz

    doc = fitz.open(stream=bytes(pdf_bytes), filetype="pdf")
    texts: list[str] = []
    page_imgs: list[bytes] = []
    try:
        n_pages = min(len(doc), max_pages)
        for i in range(n_pages):
            page = doc[i]
            t = page.get_text("text").strip()
            if t:
                texts.append(f"--- PDF 第 {i+1} 页文本 ---\n{t}")
            pix = page.get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False)
            page_imgs.append(pix.tobytes("jpeg"))
    finally:
        doc.close()
    return "\n\n".join(texts), page_imgs


def _call_single_provider(
    files: list[tuple[bytes, str, str]],
    cfg: dict[str, Any],
    timeout: int = 35,
) -> dict[str, Any]:
    provider = str(cfg.get("provider") or "gemini").lower()
    model = str(cfg.get("model") or "gemini-3.5-flash-lite").strip()
    base_url = str(cfg.get("base_url") or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    api_key = str(cfg.get("api_key") or "").strip()

    is_gemini = (
        provider == "gemini"
        or ("generativelanguage.googleapis.com" in base_url and "/openai" not in base_url)
        or (base_url.endswith("/v1beta") and "/chat/completions" not in base_url)
    )

    if is_gemini:
        root = base_url if base_url.endswith("/v1beta") else f"{base_url}/v1beta"
        url = f"{root}/models/{model}:generateContent?key={api_key}"
        parts: list[dict[str, Any]] = [{"text": EXTRACTION_PROMPT}]
        for idx, (raw, fname, mime) in enumerate(files, 1):
            b = bytes(raw)
            if _is_pdf_bytes(b, fname, mime):
                # Gemini natively reads full PDF documents (text + scanned pages + tables + stamps)!
                parts.append({"text": f"[文件 {idx} (PDF): {fname}]"})
                parts.append({"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(b).decode("ascii")}})
            else:
                jpg = _normalize_image_bytes(b, max_width=1600)
                parts.append({"text": f"[文件 {idx} (图片): {fname}]"})
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpg).decode("ascii")}})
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

    # OpenAI-compatible VLM (DashScope / Volcengine Ark / SiliconFlow / OneAPI / OpenRouter)
    chat_url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    content: list[dict[str, Any]] = [{"type": "text", "text": EXTRACTION_PROMPT}]
    for idx, (raw, fname, mime) in enumerate(files, 1):
        b = bytes(raw)
        if _is_pdf_bytes(b, fname, mime):
            pdf_text, page_jpgs = _render_pdf_pages_for_vlm(b, max_pages=6)
            content.append({"type": "text", "text": f"[文件 {idx} (PDF): {fname}]\n{pdf_text[:8000]}"})
            for pi, pjpg in enumerate(page_jpgs, 1):
                content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(pjpg).decode('ascii')}"}})
        else:
            jpg = _normalize_image_bytes(b, max_width=1600)
            content.append({"type": "text", "text": f"[文件 {idx} (图片): {fname}]"})
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(jpg).decode('ascii')}"}})

    payload = {
        "model": model,
        "temperature": 0.05,
        "messages": [{"role": "user", "content": content}],
    }
    req = urllib.request.Request(
        chat_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="ignore"))
    msg = body["choices"][0]["message"]["content"]
    return _extract_json_object(msg)


def test_vlm_connection(provider: str, base_url: str, model: str, api_key: str) -> tuple[bool, str]:
    base_url = (base_url or "").strip().rstrip("/")
    api_key = (api_key or "").strip()
    model = (model or "gemini-3.5-flash-lite").strip()
    prov = (provider or "gemini").strip().lower()
    if not base_url or not api_key:
        return False, "请填写 API Base URL 和 API Key"
    is_gemini = prov == "gemini" or ("generativelanguage" in base_url and "/openai" not in base_url) or (base_url.endswith("/v1beta") and "/chat/completions" not in base_url)
    try:
        if is_gemini:
            root = base_url if base_url.endswith("/v1beta") else f"{base_url}/v1beta"
            url = f"{root}/models/{model}:generateContent?key={api_key}"
            payload = {"contents": [{"role": "user", "parts": [{"text": "只回复 OK"}]}]}
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as r:
                body = json.loads(r.read().decode("utf-8", errors="ignore"))
                if body.get("candidates"):
                    return True, f"Gemini 通道连通成功！({model})"
                return False, f"返回异常：{str(body)[:180]}"
        else:
            chat_url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
            payload = {"model": model, "messages": [{"role": "user", "content": "只回复 OK"}], "max_tokens": 10}
            req = urllib.request.Request(chat_url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as r:
                body = json.loads(r.read().decode("utf-8", errors="ignore"))
                if body.get("choices"):
                    return True, f"云端大模型连通成功！({model})"
                return False, f"返回异常：{str(body)[:180]}"
    except urllib.error.HTTPError as e:
        err_txt = ""
        try:
            err_txt = e.read().decode("utf-8", errors="ignore")[:200]
        except Exception:
            pass
        return False, f"HTTP {e.code}: {err_txt or e.reason}"
    except Exception as e:
        return False, f"连接失败：{e}"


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
# Built-in Offline RapidOCR + PyMuPDF High-Precision Chinese Engine ($0 Forever)
# ==============================================================================

def _ocr_boxes(img_bytes: bytes | bytearray) -> list[dict[str, Any]]:
    # ALWAYS convert bytearray/EXIF images to clean RGB JPEG bytes first!
    clean_bytes = _normalize_image_bytes(bytes(img_bytes), max_width=1800)
    ocr = _get_rapid_ocr()
    res, _ = ocr(clean_bytes)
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


def _pdf_page_boxes_and_text(pdf_bytes: bytes, max_pages: int = 10) -> tuple[str, list[list[dict[str, Any]]]]:
    """Use PyMuPDF to extract native PDF text + word boxes (and RapidOCR fallback for scanned PDF pages)."""
    import fitz

    doc = fitz.open(stream=bytes(pdf_bytes), filetype="pdf")
    all_texts: list[str] = []
    pages_boxes: list[list[dict[str, Any]]] = []
    try:
        for i in range(min(len(doc), max_pages)):
            page = doc[i]
            txt = page.get_text("text").strip()
            all_texts.append(txt)
            # Extract line/span bounding boxes directly from digital PDF text (instant & 100% lossless!)
            raw_dict = page.get_text("dict")
            pdf_boxes: list[dict[str, Any]] = []
            for blk in raw_dict.get("blocks", []):
                if blk.get("type") != 0:
                    continue
                for line in blk.get("lines", []):
                    for span in line.get("spans", []):
                        t = str(span.get("text") or "").strip()
                        if not t:
                            continue
                        x1, y1, x2, y2 = span["bbox"]
                        pdf_boxes.append(
                            {
                                "x1": float(x1),
                                "x2": float(x2),
                                "xc": (float(x1) + float(x2)) / 2.0,
                                "y1": float(y1),
                                "y2": float(y2),
                                "yc": (float(y1) + float(y2)) / 2.0,
                                "h": max(1.0, float(y2) - float(y1)),
                                "text": t,
                                "score": 1.0,
                            }
                        )
            # If scanned PDF (very little native text), render page and run RapidOCR!
            if len(re.sub(r"\s+", "", txt)) < 25:
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
                ocr_b = _ocr_boxes(pix.tobytes("jpeg"))
                pages_boxes.append(ocr_b)
                all_texts[-1] = "\n".join(b["text"] for b in ocr_b)
            else:
                pdf_boxes.sort(key=lambda b: (b["yc"], b["x1"]))
                pages_boxes.append(pdf_boxes)
    finally:
        doc.close()
    return "\n\n".join(t for t in all_texts if t), pages_boxes


def _group_rows(boxes: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    if not boxes:
        return []
    med_h = statistics.median([b["h"] for b in boxes]) if boxes else 18.0
    tol = max(7.0, med_h * 0.65)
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
    if any(k in t for k in ("货品名称", "产品名称", "商品名称", "品名", "货物名称", "货品", "品项")):
        return "name"
    if t in ("序号", "编号", "项次"):
        return "seq"
    if any(k in t for k in ("单价", "价格", "含税单价", "报价")):
        return "price"
    if any(k in t for k in ("数量", "件数", "订购数")):
        return "qty"
    if t in ("单位", "计量单位"):
        return "unit"
    if any(k in t for k in ("金额", "总计", "小计", "总价", "价税合计")):
        return "amount"
    if "箱数" in t:
        return "boxes"
    if any(k in t for k in ("箱规", "规格", "型号")):
        return "spec"
    return None


def _parse_contract_terms(full_text: str) -> dict[str, Any]:
    is_contract = sum(1 for kw in ("合同", "协议", "甲方", "乙方", "付款方式", "交货", "违约", "签订") if kw in full_text) >= 2
    if not is_contract:
        return {"is_contract": False}

    def _grab(pattern: str, max_len: int = 120) -> str:
        m = re.search(pattern, full_text)
        return m.group(1).strip()[:max_len] if m else ""

    title = ""
    for line in full_text.splitlines():
        s = line.strip()
        if any(k in s for k in ("合同", "协议")) and 2 <= len(s) <= 30:
            title = s
            break

    contract_no = _grab(r"(?:合同编号|协议编号|编号)\s*[:：]\s*([A-Za-z0-9\-_\/]+)", 60)
    party_a = _grab(r"甲方(?:[（(][^）)]+[）)])?\s*[:：]\s*([^\n\r]+)", 60)
    party_b = _grab(r"乙方(?:[（(][^）)]+[）)])?\s*[:：]\s*([^\n\r]+)", 60)
    sign_date = _grab(r"(?:签订日期|签署日期|日期)\s*[:：]\s*(\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?)", 30)
    if sign_date:
        sign_date = re.sub(r"[年/.]", "-", sign_date).rstrip("日")

    payment_terms = _grab(r"(?:付款方式|结算方式|支付方式|货款支付|付款条款)[^:：\n]*[:：]?\s*([^\n\r。]+(?:。[^\n\r。]+)?)", 140)
    delivery_terms = _grab(r"(?:交货时间|交货日期|交货方式|交货地点|交付条款)[^:：\n]*[:：]?\s*([^\n\r。]+)", 120)
    key_clauses = _grab(r"(?:质保|质量标准|违约责任|开票|发票)[^:：\n]*[:：]?\s*([^\n\r。]+)", 120)
    total_amt = None
    m_tot = re.search(r"(?:合同总金额|合同总额|总金额|合计金额|价税合计)[^\d¥￥]{0,12}[¥￥]?\s*([\d,]+(?:\.\d{1,2})?)", full_text)
    if m_tot:
        total_amt = _to_float(m_tot.group(1))

    return {
        "is_contract": True,
        "contract_title": title or "购销合同",
        "contract_no": contract_no,
        "party_a": party_a,
        "party_b": party_b,
        "sign_date": sign_date,
        "total_amount": total_amt,
        "payment_terms": payment_terms,
        "delivery_terms": delivery_terms,
        "key_clauses": key_clauses,
    }


def _parse_sales_order_boxes(boxes: list[dict[str, Any]], extra_text: str = "") -> dict[str, Any]:
    rows = _group_rows(boxes)
    full_text = extra_text or "\n".join(" ".join(c["text"] for c in r) for r in rows)

    order_no = ""
    m_no = re.search(r"(?:系统订单编号|订单编号|合同编号|订单号|单据编号|单号)\s*[:：]\s*([A-Za-z0-9\-_]+)", full_text)
    if m_no:
        order_no = m_no.group(1).strip()

    order_date = ""
    m_dt = re.search(r"(?:下单时间|签订日期|日期|制单日期|开单日期)\s*[:：]\s*(\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2})", full_text)
    if not m_dt:
        m_dt = re.search(r"(20\d{2}[-/]\d{1,2}[-/]\d{1,2})", full_text)
    if m_dt:
        order_date = re.sub(r"[年/.]", "-", m_dt.group(1)).rstrip("日")

    customer_name = ""
    m_cu = re.search(r"(?:客户|甲方|购货单位|收货单位)\s*(?:[（(][^）)]+[）)])?\s*[:：]\s*([^\n\r销售渠道系统订单联]+)", full_text)
    if m_cu:
        customer_name = m_cu.group(1).strip().split()[0][:50]

    warehouse = ""
    m_wh = re.search(r"(?:发货仓库|仓库)\s*[:：]\s*([^\s物流]+)", full_text)
    if m_wh:
        warehouse = m_wh.group(1).strip()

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
        stop_words = ("合计", "总计", "合同总金额", "客户备注", "备注", "发货仓库", "收款账号", "户名", "物流公司", "制单人", "付款方式", "交货", "一、", "二、", "三、", "第一条", "第二条")

        for r in rows[header_idx + 1 :]:
            row_joined = "".join(c["text"] for c in r)
            if any(row_joined.startswith(sw) or (sw in ("合计", "总计") and any(c["text"].strip() in ("合计", "总计", "总计金额") for c in r)) for sw in stop_words):
                if any(k in row_joined for k in ("合计", "总计")):
                    nums = [_to_float(c["text"]) for c in r if _to_float(c["text"]) is not None]
                    if nums:
                        order_total_printed = max(nums)
                break

            row_fields: dict[str, list[str]] = {}
            for cell in r:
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
        for r in rows:
            texts = [c["text"] for c in r]
            joined = " ".join(texts)
            if any(k in joined for k in ("总计", "合计", "收款账号", "户名", "开户行", "甲方", "乙方", "付款", "违约", "合同编号")):
                continue
            nums = [n for n in (_to_float(t) for t in texts) if n is not None and n > 0]
            name_parts = [t for t in texts if re.search(r"[\u4e00-\u9fff]", t) and not re.fullmatch(r"[盒件箱个瓶袋包支套斤kg]+", t)]
            if name_parts and len(nums) >= 2:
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


def _extract_with_offline_engine(files: list[tuple[bytes, str, str]]) -> dict[str, Any]:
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
        "contract_info": {"is_contract": False},
        "notes": "",
    }

    for raw, fname, mime in files:
        b = bytes(raw)
        if _is_pdf_bytes(b, fname, mime):
            pdf_text, pages_boxes = _pdf_page_boxes_and_text(b)
            contract = _parse_contract_terms(pdf_text)
            all_pdf_items: list[dict[str, Any]] = []
            for p_boxes in pages_boxes:
                od = _parse_sales_order_boxes(p_boxes, extra_text=pdf_text)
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
                all_pdf_items.extend(od["items"])

            if contract.get("is_contract"):
                merged["contract_info"] = contract
                if contract.get("contract_no") and not merged["order_no"]:
                    merged["order_no"] = contract["contract_no"]
                if contract.get("sign_date") and not merged["order_date"]:
                    merged["order_date"] = contract["sign_date"]
                if contract.get("party_a") and not merged["customer_name"]:
                    merged["customer_name"] = contract["party_a"]
                merged["image_types"].append("contract")
            else:
                merged["image_types"].append("sales_order")

            merged["items"].extend(all_pdf_items)
            # If PDF is a bank electronic receipt without items, try transfer parser on page 1
            if not all_pdf_items and pages_boxes and any(k in pdf_text for k in ("回单", "转账", "汇款", "收款人", "付款人")):
                tr = _parse_transfer_boxes(pages_boxes[0])
                if tr["transfer_amount"] is not None:
                    merged["transfer_amount"] = (merged["transfer_amount"] or 0.0) + tr["transfer_amount"]
                    merged["transfer_channel"] = tr["transfer_channel"] or "银行电子回单"
                    merged["image_types"][-1] = "transfer"
            continue

        # Standard Image file
        boxes = _ocr_boxes(b)
        joined = " ".join(x["text"] for x in boxes)
        is_order = (
            sum(1 for kw in ("销售单", "送货单", "采购单", "货品名称", "产品名称", "商品名称", "单价", "数量", "金额", "箱规") if kw in joined)
            >= 3
        )
        is_transfer = bool(re.search(r"[¥￥]\s*\d", joined)) or any(
            kw in joined for kw in ("转账", "完成", "已收款", "已存入", "交易成功", "付款成功", "向你转账", "（*", "(*")
        )
        contract = _parse_contract_terms(joined)

        if contract.get("is_contract"):
            doc_type = "contract"
            merged["contract_info"] = contract
        elif is_order and not is_transfer:
            doc_type = "sales_order"
        elif is_transfer and not is_order:
            doc_type = "transfer"
        elif is_order and is_transfer:
            doc_type = "both"
        else:
            doc_type = "sales_order"

        merged["image_types"].append(doc_type)

        if doc_type in ("sales_order", "both", "contract"):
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


def _normalize_and_verify(raw: dict[str, Any], file_count: int, provider_used: str) -> dict[str, Any]:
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

    contract_info = raw.get("contract_info") if isinstance(raw.get("contract_info"), dict) else {"is_contract": False}
    transfer_amount = _to_float(raw.get("transfer_amount"))
    transfer_account = str(raw.get("transfer_account") or "").strip()
    transfer_channel = str(raw.get("transfer_channel") or "").strip()
    transfer_time = str(raw.get("transfer_time") or "").strip()
    order_date = str(raw.get("order_date") or "").strip()
    order_no = str(raw.get("order_no") or "").strip()
    customer_name = str(raw.get("customer_name") or "").strip()
    warehouse = str(raw.get("warehouse") or "").strip()

    # If a contract had a total amount but no itemized rows, record 1 contract summary row so it isn't lost
    if not cleaned_items and contract_info.get("is_contract") and _to_float(contract_info.get("total_amount")):
        c_amt = float(_to_float(contract_info.get("total_amount")) or 0)
        cleaned_items.append(
            {
                "product_name": f"合同款项：{contract_info.get('contract_title') or '购销合同'}",
                "unit_price": round(c_amt, 2),
                "quantity": 1,
                "unit": "份",
                "amount": round(c_amt, 2),
                "box_spec": "",
                "note": contract_info.get("payment_terms") or "PDF 合同自动提取",
            }
        )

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
            match_note = "已抓取合同与明细" if contract_info.get("is_contract") else "已录单据（未附转账截图）"

    if math_notes:
        match_note = f"{match_note}；{'；'.join(math_notes)}"

    img_types = raw.get("image_types")
    if not isinstance(img_types, list) or len(img_types) != file_count:
        img_types = ["sales_order" if i == 0 else "transfer" for i in range(file_count)]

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
        "contract_info": contract_info,
        "match_status": match_status,
        "match_note": match_note,
        "notes": str(raw.get("notes") or "").strip(),
    }


def extract_from_files(files: list[tuple[bytes, str, str]]) -> dict[str, Any]:
    """Primary entry point supporting mixed Images (PNG/JPG/WebP) + PDF files (sales orders / contracts / receipts)."""
    if not files:
        raise ValueError("请至少上传一个图片或 PDF 文件")

    clean_files = [(bytes(b), str(fn or "upload.jpg"), str(mt or "application/octet-stream")) for b, fn, mt in files]
    errors: list[str] = []

    # Tier 1: Cloud Multimodal VLM (Paid Gemini via Direct/Relay, or Domestic DashScope/Ark)
    chain = _load_vision_chain()
    for cfg in chain:
        try:
            raw = _call_single_provider(clean_files, cfg, timeout=40)
            return _normalize_and_verify(raw, len(clean_files), f"{cfg['provider']}/{cfg['model']}")
        except Exception as exc:
            errors.append(f"{cfg['provider']}/{cfg['model']}: {exc}")

    # Tier 2: Built-in Offline Chinese Engine (PyMuPDF + RapidOCR PP-OCRv4, $0 forever)
    try:
        raw_ocr = _extract_with_offline_engine(clean_files)
        return _normalize_and_verify(raw_ocr, len(clean_files), "offline/pymupdf+rapidocr")
    except Exception as exc:
        errors.append(f"offline_ocr: {exc}")

    raise RuntimeError("所有识图通道均调用失败：" + " | ".join(errors))


def extract_from_images(image_bytes_list: list[bytes]) -> dict[str, Any]:
    """Backward-compatible wrapper."""
    return extract_from_files([(bytes(b), f"img_{i}.jpg", "image/jpeg") for i, b in enumerate(image_bytes_list, 1)])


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
        lines.append(f"🏢 单据抬头：{extracted['customer_name']}")

    cinfo = extracted.get("contract_info") or {}
    if cinfo.get("is_contract"):
        lines.append("── 📑 合同关键条款抓取 ──")
        if cinfo.get("contract_title"):
            lines.append(f"📄 标题：{cinfo['contract_title']}")
        if cinfo.get("party_a") or cinfo.get("party_b"):
            lines.append(f"🤝 甲方：{cinfo.get('party_a', '')} ｜ 乙方：{cinfo.get('party_b', '')}")
        if cinfo.get("payment_terms"):
            lines.append(f"💳 付款条款：{cinfo['payment_terms']}")
        if cinfo.get("delivery_terms"):
            lines.append(f"🚚 交货条款：{cinfo['delivery_terms']}")
        if cinfo.get("key_clauses"):
            lines.append(f"📌 其他要点：{cinfo['key_clauses']}")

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
    lines.append(f"⚙️ 识图引擎：{extracted.get('provider_used', '')}")
    if wps_msg:
        lines.append(f"☁️ 金山文档：{wps_msg}")
    return "\n".join(lines)
