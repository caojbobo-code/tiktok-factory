"""Multimodal AI Vision extractor for Chinese sales orders & WeChat/Alipay/Bank transfer screenshots."""
from __future__ import annotations

import base64
import io
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
VPS_VISION_CFG_PATH = APP_DIR / "data" / "vision_config.json"
AI_VISION_CFG_PATH = ROOT_DIR / "config" / "ai_vision.json"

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


def _load_vision_chain() -> list[dict[str, Any]]:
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
    api_key = str(os.environ.get("GEMINI_API_KEY") or cfg.get("api_key") or "").strip()
    if api_key:
        provider = str(cfg.get("provider") or "gemini").strip()
        model = str(os.environ.get("GEMINI_MODEL") or cfg.get("model") or "gemini-3.5-flash-lite").strip()
        base_url = str(cfg.get("base_url") or "https://generativelanguage.googleapis.com/v1beta").strip()
        if provider == "gemini" and model in ("", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.5-flash"):
            model = "gemini-3.5-flash-lite"
        chain.append({"provider": provider, "model": model, "base_url": base_url, "api_key": api_key})
        if provider == "gemini" and model != "gemini-flash-latest":
            chain.append({"provider": "gemini", "model": "gemini-flash-latest", "base_url": base_url, "api_key": api_key})

    # Optional local fallbacks (ignored automatically on VPS if not listening)
    chain.append(
        {
            "provider": "local_vlm_4080",
            "model": "qwen2.5-vl-7b-4080",
            "base_url": "http://127.0.0.1:11435/v1/chat/completions",
            "api_key": "local-4080",
            "_local": True,
        }
    )
    chain.append(
        {
            "provider": "ollama",
            "model": "qwen2.5vl:7b",
            "base_url": "http://127.0.0.1:11434/v1/chat/completions",
            "api_key": "ollama",
            "_local": True,
        }
    )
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


def _call_single_provider(images_b64: list[str], cfg: dict[str, Any], timeout: int = 60) -> dict[str, Any]:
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
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if cfg.get("_local") else urllib.request.build_opener()
    with opener.open(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="ignore"))
    msg = body["choices"][0]["message"]["content"]
    return _extract_json_object(msg)


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = re.sub(r"[,¥￥元\s]", "", str(val))
    try:
        return float(s)
    except Exception:
        return None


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
    b64_list = [_encode_image_for_vlm(b) for b in image_bytes_list]
    chain = _load_vision_chain()
    errors: list[str] = []
    for cfg in chain:
        try:
            raw = _call_single_provider(b64_list, cfg)
            return _normalize_and_verify(raw, len(image_bytes_list), f"{cfg['provider']}/{cfg['model']}")
        except Exception as exc:
            errors.append(f"{cfg['provider']}/{cfg['model']}: {exc}")
            continue
    raise RuntimeError("所有 AI 识图通道均调用失败：" + " | ".join(errors))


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
