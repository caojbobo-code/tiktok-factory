"""WPS / 金山文档 AirScript Webhook sync client (multi-customer sheets: 邦哥 / q / 全部总账汇总)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
AIRSCRIPT_PATH = APP_DIR / "wps_airscript" / "金山文档_AirScript_自动入账脚本.js"


def get_airscript_source() -> str:
    if AIRSCRIPT_PATH.exists():
        return AIRSCRIPT_PATH.read_text(encoding="utf-8")
    return ""


def _post_airscript(webhook_url: str, token: str, argv: dict[str, Any], timeout: int = 25) -> tuple[bool, str, dict[str, Any]]:
    url = (webhook_url or "").strip()
    tok = (token or "").strip()
    if not url or not tok:
        return False, "未配置金山文档 Webhook 地址或 AirScript-Token", {}

    payload = {"Context": {"argv": argv}}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "AirScript-Token": tok,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = {"raw": raw}
            if isinstance(parsed, dict) and parsed.get("error"):
                return False, f"金山文档返回错误：{parsed.get('error')}", parsed
            res_obj = parsed.get("data", {}).get("result") if isinstance(parsed, dict) else None
            if isinstance(res_obj, dict) and res_obj.get("ok") is False:
                return False, str(res_obj.get("message") or "脚本执行失败"), parsed
            msg = (
                (res_obj.get("message") if isinstance(res_obj, dict) else None)
                or "已同步写入金山文档在线表格"
            )
            return True, str(msg), parsed
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:240]
        except Exception:
            pass
        return False, f"HTTP {e.code}：{err_body or e.reason}", {}
    except Exception as e:
        return False, f"请求异常：{e}", {}


def test_wps_connection(webhook_url: str, token: str) -> tuple[bool, str, dict[str, Any]]:
    return _post_airscript(webhook_url, token, {"action": "ping"})


def sync_batch_to_wps(batch: dict[str, Any], settings: dict[str, Any]) -> tuple[bool, str]:
    url = str(settings.get("wps_webhook_url") or "").strip()
    tok = str(settings.get("wps_airscript_token") or "").strip()
    if not url or not tok:
        return False, "待绑定金山文档 Webhook（本地在线表与 Excel 已实时更新）"

    customer_tag = str(batch.get("customer_tag") or "待归属")
    argv = {
        "action": "append",
        "customer_tag": customer_tag,
        "bank_account_line": settings.get("bank_account_line", ""),
        "bank_holder_line": settings.get("bank_holder_line", ""),
        "batch": {
            "id": batch.get("id"),
            "customer_tag": customer_tag,
            "created_at": batch.get("created_at", ""),
            "order_date": batch.get("order_date", ""),
            "order_no": batch.get("order_no", ""),
            "customer_name": batch.get("customer_name", ""),
            "order_total": batch.get("order_total", 0),
            "transfer_amount": batch.get("transfer_amount"),
            "transfer_account": batch.get("transfer_account", ""),
            "match_status": batch.get("match_status", ""),
            "match_note": batch.get("match_note", ""),
        },
        "items": [
            {
                "customer_tag": customer_tag,
                "product_name": it["product_name"],
                "unit_price": float(it["unit_price"]),
                "quantity": float(it["quantity"]),
                "unit": it.get("unit", ""),
                "box_spec": it.get("box_spec", ""),
                "line_total": float(it["line_total"]),
                "note": it.get("note", ""),
            }
            for it in (batch.get("items") or [])
        ],
    }
    ok, msg, _ = _post_airscript(url, tok, argv)
    return ok, msg


def sync_full_ledger_to_wps(snapshot: dict[str, Any]) -> tuple[bool, str]:
    settings = snapshot.get("settings") or {}
    url = str(settings.get("wps_webhook_url") or "").strip()
    tok = str(settings.get("wps_airscript_token") or "").strip()
    if not url or not tok:
        return False, "请先在「金山文档配置」中填入 Webhook 地址与 AirScript-Token"

    customers = [c["name"] for c in (snapshot.get("customers") or [])]
    argv = {
        "action": "full_rebuild",
        "customers": customers,
        "bank_account_line": settings.get("bank_account_line", ""),
        "bank_holder_line": settings.get("bank_holder_line", ""),
        "items": [
            {
                "customer_tag": it.get("customer_tag") or "待归属",
                "created_at": it.get("created_at", ""),
                "order_date": it.get("order_date", ""),
                "order_no": it.get("order_no", ""),
                "customer_name": it.get("customer_name", ""),
                "product_name": it["product_name"],
                "unit_price": float(it["unit_price"]),
                "quantity": float(it["quantity"]),
                "unit": it.get("unit", ""),
                "box_spec": it.get("box_spec", ""),
                "line_total": float(it["line_total"]),
                "transfer_amount": it.get("transfer_amount"),
                "transfer_account": it.get("transfer_account", ""),
                "match_status": it.get("match_status") or ("初始模板" if it.get("is_baseline") else "手动录入"),
                "note": it.get("note") or it.get("match_note") or "",
            }
            for it in (snapshot.get("items") or [])
        ],
    }
    ok, msg, _ = _post_airscript(url, tok, argv, timeout=40)
    return ok, msg
