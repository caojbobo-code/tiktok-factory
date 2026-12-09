#!/usr/bin/env python3
"""
Creative Performance Feedback & Evolution Engine (素材框架 + 2s/4s/6s完播/CTR/CVR/GMV Max 自动进化器).

Upgraded Phase 3 Capabilities (100% backward-compatible with legacy `--sku-dir` CLI):
  1. Joins GMV Max / Creative Video performance metrics (`products/<sku>/creative_metrics.json`,
     CSV imports, or optional read-only live CDP 9223 scrape with graceful offline fallback)
     with local `output/_output_meta.json`, `output/_audit_report_latest.json`,
     `config/gmvmax_publish_queue.json`, and `config/creative_feedback_baseline_*.json`.
  2. Canonicalizes combinatorial variant framework IDs (`<fw[:14]>_<5hex>`) back to catalog IDs.
  3. Computes framework sampling weights:
       - Boosts frameworks with orders / high ROI (up to 3.0x)
       - Flags bottom 20% frameworks for pruning (`pruned`, throttled to 0.2x)
       - Computes AI-hook vs Real-hook A/B win rate & next-batch `ab_hook_ratio` (`ai_pct` / `real_pct`)
       - Identifies `top_winners` (highlighting `fission_eligible` videos with `orders >= 3`)
  4. Outputs:
       - Global consolidated `config/framework_weights.json`:
         `{updated_at, skus: {sku: {weights: {fw: float}, pruned: [...], ab_hook_ratio: {ai_pct, real_pct}, top_winners: [...]}}}`
       - Per-SKU `products/<sku>/framework_weights.json` (read by `02_mix_and_render.py`)
       - Per-SKU `products/<sku>/hook_blacklist.json` (0-2s hooks with <35% retention @ >=500 impr)
       - Per-SKU `products/<sku>/creative_evolution_report.md`
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
from pathlib import Path
import re
import time
from typing import Any
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_ROOT = ROOT / "products"
CONFIG_DIR = ROOT / "config"
GLOBAL_FRAMEWORK_WEIGHTS_PATH = CONFIG_DIR / "framework_weights.json"
GMVMAX_QUEUE_PATH = CONFIG_DIR / "gmvmax_publish_queue.json"
FEEDBACK_LAST_RUN_PATH = CONFIG_DIR / "creative_feedback_last_run.json"

ACTIVE_SKUS: list[str] = [
    "dishcloth_zero_vn",
    "oval_face_sponge_vn",
    "laptop_stand_mini_vn",
    "eyebrow_razor_fulltest",
]

_VARIANT_SUFFIX_RE = re.compile(r"^(.{10,16})_([0-9a-f]{5})$")


def _pct(val: Any) -> float:
    if val is None or val == "":
        return 0.0
    s = str(val).strip().replace("%", "")
    try:
        x = float(s)
        return x / 100.0 if x > 1.0 else max(0.0, x)
    except Exception:
        return 0.0


def _num(val: Any) -> float:
    if val is None or val == "":
        return 0.0
    s = str(val).strip().replace(",", "").replace("₫", "").replace("VND", "").replace("đ", "")
    try:
        return float(s)
    except Exception:
        return 0.0


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_metrics(sku_dir: Path) -> dict[str, dict]:
    p = Path(sku_dir) / "creative_metrics.json"
    data = _load_json(p, {})
    return data if isinstance(data, dict) else {}


def save_metrics(sku_dir: Path, data: dict[str, dict]) -> None:
    _save_json(Path(sku_dir) / "creative_metrics.json", data)


def import_csv_metrics(sku_dir: Path, csv_path: Path) -> int:
    metrics = load_metrics(sku_dir)
    added = 0
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            vname = (row.get("video_name") or row.get("Video") or row.get("视频名称") or "").strip()
            if not vname:
                continue
            spend = _num(row.get("spend_vnd") or row.get("Spend") or row.get("消耗"))
            gmv = _num(row.get("gmv_vnd") or row.get("GMV") or row.get("总收入"))
            roas = _num(row.get("roas") or row.get("ROI") or row.get("ROAS")) or (
                round(gmv / spend, 2) if spend > 0 else 0.0
            )
            metrics[vname] = {
                "impressions": int(_num(row.get("impressions") or row.get("Impressions") or row.get("曝光量"))),
                "hook_2s_rate": _pct(row.get("hook_2s_rate") or row.get("2s_rate") or row.get("2秒播放率")),
                "hold_4s_rate": _pct(row.get("hold_4s_rate") or row.get("4s_rate") or row.get("4秒播放率")),
                "hold_6s_rate": _pct(row.get("hold_6s_rate") or row.get("6s_rate") or row.get("6秒播放率")),
                "full_watch_rate": _pct(row.get("full_watch_rate") or row.get("完播率")),
                "ctr": _pct(row.get("ctr") or row.get("CTR") or row.get("点击率")),
                "cvr": _pct(row.get("cvr") or row.get("CVR") or row.get("转化率")),
                "spend_vnd": spend,
                "gmv_vnd": gmv,
                "orders": int(_num(row.get("orders") or row.get("Orders") or row.get("订单数"))),
                "roas": roas,
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            added += 1
    save_metrics(sku_dir, metrics)
    return added


def load_latest_baseline(config_dir: Path = CONFIG_DIR) -> tuple[str | None, dict[str, Any]]:
    candidates = sorted(config_dir.glob("creative_feedback_baseline_*.json"), reverse=True)
    for p in candidates:
        data = _load_json(p, None)
        if isinstance(data, dict):
            return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p), data
    return None, {}


def load_publish_queue_index(queue_path: Path = GMVMAX_QUEUE_PATH) -> dict[str, dict[str, dict[str, Any]]]:
    """Return `{sku: {filename: item}}` from `config/gmvmax_publish_queue.json`."""
    data = _load_json(queue_path, {})
    items = data.get("items") if isinstance(data, dict) else []
    by_sku: dict[str, dict[str, dict[str, Any]]] = {}
    if not isinstance(items, list):
        return by_sku
    for it in items:
        if not isinstance(it, dict):
            continue
        sku = str(it.get("sku") or "").strip()
        fname = str(it.get("file") or "").strip()
        if sku and fname:
            by_sku.setdefault(sku, {})[fname] = it
    return by_sku


def _load_canonical_framework_map(sku_dir: Path) -> tuple[set[str], dict[str, str]]:
    """Load canonical framework IDs for a SKU so `<fw[:14]>_<5hex>` variants map back cleanly."""
    canonical: set[str] = set()
    profile = _load_json(sku_dir / "product_profile.json", {})
    if isinstance(profile, dict):
        for tpl in profile.get("shot_templates") or []:
            if isinstance(tpl, dict) and tpl.get("id"):
                canonical.add(str(tpl["id"]))

        fw_lib_path = Path(__file__).resolve().parent / "frameworks_library.py"
        if fw_lib_path.exists():
            try:
                spec = importlib.util.spec_from_file_location("fw_lib_opt", str(fw_lib_path))
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    for fw in mod.load_framework_catalog(sku_dir, profile, shot_bank=None):
                        if fw.get("id"):
                            canonical.add(str(fw["id"]))
            except Exception:
                pass

    vf = _load_json(sku_dir / "viral_frameworks.json", [])
    if isinstance(vf, list):
        for fw in vf:
            if isinstance(fw, dict) and fw.get("id"):
                canonical.add(str(fw["id"]))

    prefix_map: dict[str, str] = {}
    for cid in sorted(canonical):
        pref = cid[:14]
        prefix_map.setdefault(pref, cid)
    return canonical, prefix_map


def normalize_framework_id(fw_id: str, canonical_ids: set[str], prefix_map: dict[str, str]) -> str:
    raw = str(fw_id or "").strip()
    if not raw:
        return "unknown"
    if raw in canonical_ids:
        return raw
    m = _VARIANT_SUFFIX_RE.match(raw)
    if m:
        pref = m.group(1)
        if pref in prefix_map:
            return prefix_map[pref]
        for cid in sorted(canonical_ids):
            if cid.startswith(pref):
                return cid
    return raw


def _normalize_opener_type(raw_opener: str | None, hook_clip: str | None) -> str:
    s = str(raw_opener or "").strip().lower()
    if s in ("ai_hook", "ai"):
        return "ai_hook"
    if s in ("real_hook", "real_ugc", "real", "ugc"):
        return "real_hook"
    if Path(str(hook_clip or "")).name.lower().startswith("ai_hook"):
        return "ai_hook"
    return "real_hook"


def fetch_live_cdp_creative_metrics(
    cdp_port: int = 9223,
    timeout_s: float = 2.5,
) -> dict[str, Any]:
    """
    Strictly READ-ONLY attempt to read creative metrics from an already-open TikTok Seller Center
    GMV Max video reporting tab on Chrome CDP `cdp_port` (default 9223).
    Never launches Chrome, never navigates away from active tabs, never clicks edit/pause buttons.
    Falls back cleanly if CDP is unreachable or no video reporting table is open.
    """
    probe_url = f"http://127.0.0.1:{int(cdp_port)}/json/version"
    try:
        with urllib.request.urlopen(probe_url, timeout=timeout_s) as resp:
            if resp.status != 200:
                return {"ok": False, "status": f"cdp_{cdp_port}_http_{resp.status}_fallback_offline", "rows": []}
    except Exception:
        return {"ok": False, "status": f"cdp_{cdp_port}_unreachable_fallback_offline", "rows": []}

    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return {"ok": False, "status": "playwright_unavailable_fallback_offline", "rows": []}

    extracted_rows: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{int(cdp_port)}", timeout=4000)
            target_page = None
            for ctx in browser.contexts:
                for page in ctx.pages:
                    url = (page.url or "").lower()
                    if "seller-vn.tiktok.com" in url and (
                        "reporting_type=video" in url or "ads-creation" in url or "gmv" in url
                    ):
                        target_page = page
                        break
                if target_page:
                    break

            if target_page is None:
                return {"ok": False, "status": f"cdp_{cdp_port}_no_video_report_tab_fallback_offline", "rows": []}

            table_payload = target_page.evaluate(
                """() => {
                    const headers = Array.from(document.querySelectorAll('table thead th, [role="columnheader"]'))
                        .map(h => (h.innerText || '').trim().toLowerCase());
                    const rows = [];
                    const trs = Array.from(document.querySelectorAll('table tbody tr, [role="row"]'));
                    for (const tr of trs.slice(0, 200)) {
                        const txt = (tr.innerText || '').trim();
                        if (!txt || txt.length < 6) continue;
                        const cells = Array.from(tr.querySelectorAll('td, [role="cell"]')).map(c => (c.innerText || '').trim());
                        if (cells.length >= 4) rows.push({text: txt, cells});
                    }
                    return {headers, rows};
                }"""
            )
            headers = table_payload.get("headers") or []
            for row in table_payload.get("rows") or []:
                cells = row.get("cells") or []
                if not cells:
                    continue
                first = str(cells[0])
                m_mp4 = re.search(r"([A-Za-z0-9_\-]+\.mp4)", first)
                if not m_mp4:
                    continue
                parsed: dict[str, Any] = {"video_name": m_mp4.group(1)}
                for idx, val in enumerate(cells):
                    hdr = headers[idx] if idx < len(headers) else ""
                    if any(k in hdr for k in ("roi", "roas")):
                        parsed["roas"] = _num(val)
                    elif any(k in hdr for k in ("order", "đơn", "订单")):
                        parsed["orders"] = int(_num(val))
                    elif any(k in hdr for k in ("gmv", "revenue", "doanh thu", "总收入")):
                        parsed["gmv_vnd"] = _num(val)
                    elif any(k in hdr for k in ("cost", "spend", "chi phí", "消耗")):
                        parsed["spend_vnd"] = _num(val)
                    elif any(k in hdr for k in ("impr", "hiển thị", "曝光")):
                        parsed["impressions"] = int(_num(val))
                    elif "ctr" in hdr or "click-through" in hdr or "点击率" in hdr:
                        parsed["ctr"] = _pct(val)
                    elif "cvr" in hdr or "conversion" in hdr or "转化率" in hdr:
                        parsed["cvr"] = _pct(val)
                    elif "2s" in hdr or "2-second" in hdr or "2秒" in hdr:
                        parsed["hook_2s_rate"] = _pct(val)
                    elif "6s" in hdr or "6-second" in hdr or "6秒" in hdr:
                        parsed["hold_6s_rate"] = _pct(val)
                extracted_rows.append(parsed)
    except Exception as exc:
        return {
            "ok": False,
            "status": f"cdp_{cdp_port}_read_error_fallback_offline",
            "error": str(exc)[:160],
            "rows": [],
            "metrics_by_video": {},
        }

    if not extracted_rows:
        return {"ok": False, "status": f"cdp_{cdp_port}_zero_rows_fallback_offline", "rows": [], "metrics_by_video": {}}
    metrics_by_video = {r["video_name"]: r for r in extracted_rows if r.get("video_name")}
    return {
        "ok": True,
        "status": f"cdp_{cdp_port}_live_readonly",
        "rows": extracted_rows,
        "metrics_by_video": metrics_by_video,
    }


def compute_framework_weights(
    records: list[dict[str, Any]],
    min_impr: int = 500,
    prune_pct: float = 0.20,
) -> dict[str, Any]:
    """
    Core framework-weight + bottom-20% pruning + AI/Real hook A/B win-rate computation.
    Works cleanly with either live GMV Max creative metrics OR offline audit/upload ledgers.
    """
    has_perf_data = any(
        int(r.get("impressions") or 0) >= min_impr
        or int(r.get("orders") or 0) > 0
        or float(r.get("roas") or 0.0) > 0.0
        or float(r.get("gmv_vnd") or 0.0) > 0.0
        or float(r.get("spend_vnd") or 0.0) > 0.0
        for r in records
    )

    fw_buckets: dict[str, list[dict[str, Any]]] = {}
    hook_retentions: dict[str, list[float]] = {}
    opener_buckets: dict[str, list[dict[str, Any]]] = {"ai_hook": [], "real_hook": []}
    diagnostics: list[dict[str, Any]] = []

    for r in records:
        vname = str(r.get("video") or "")
        fw_id = str(r.get("framework_id") or "unknown")
        hook_clip = str(r.get("hook_clip") or "")
        opener_type = _normalize_opener_type(r.get("opener_type"), hook_clip)

        impr = int(r.get("impressions") or 0)
        h2 = float(r.get("hook_2s_rate") or 0.0)
        h4 = float(r.get("hold_4s_rate") or 0.0)
        h6 = float(r.get("hold_6s_rate") or 0.0)
        fw_rate = float(r.get("full_watch_rate") or 0.0)
        ctr = float(r.get("ctr") or 0.0)
        cvr = float(r.get("cvr") or 0.0)
        orders = int(r.get("orders") or 0)
        roas = float(r.get("roas") or 0.0)
        spend_vnd = float(r.get("spend_vnd") or 0.0)
        gmv_vnd = float(r.get("gmv_vnd") or 0.0)
        audit_score = r.get("audit_score")
        audit_verdict = str(r.get("audit_verdict") or "")
        uploaded = bool(r.get("uploaded", False))
        skipped_dup = bool(r.get("skipped_dup", False))

        issues: list[str] = []
        if has_perf_data:
            qualifies = impr >= min_impr or orders > 0 or roas > 0.0 or spend_vnd > 0.0 or gmv_vnd > 0.0
            if impr >= min_impr:
                if 0 < h2 < 0.35:
                    issues.append("前2秒钩子弱(<35%)→拉黑首帧镜头换强痛点开场")
                if h2 >= 0.38 and 0 < h4 < 0.20:
                    issues.append("2秒留住但4秒掉线→中段切片压至1.2-1.6秒快切")
                if h4 >= 0.22 and 0 < h6 < 0.12:
                    issues.append("4-6秒衰减→提前结果证明画面至第3秒")
                if ctr >= 0.02 and 0 < cvr < 0.015:
                    issues.append("高点击低转化→强化尾帧对标价格锚点与组合CTA")
            if orders >= 3 or roas >= 2.5:
                issues.append("爆款赢家(订单>=3或ROI>=2.5)→复制该框架10变体裂变扩产")

            score = (
                min(roas / 3.5, 1.3) * 35.0
                + min(orders / 5.0, 1.3) * 15.0
                + min(cvr / 0.04, 1.2) * 20.0
                + min(ctr / 0.035, 1.2) * 15.0
                + min(h2 / 0.50, 1.2) * 9.0
                + min((h6 or h4 or fw_rate) / 0.25, 1.2) * 6.0
            )
            if audit_score is not None and float(audit_score) >= 85.0:
                score += 2.0
            won = (orders > 0) or (roas >= 2.0) or (h2 >= 0.35 and ctr >= 0.025)
            diag_text = " | ".join(issues) or ("数据积累中(<500曝光)" if not qualifies else "表现平稳")
        else:
            qualifies = True
            base_audit = (
                float(audit_score)
                if audit_score is not None
                else (88.0 if audit_verdict == "APPROVE" else (48.0 if audit_verdict == "REJECT_REEDIT" else 72.0))
            )
            approve_adj = 10.0 if audit_verdict == "APPROVE" else (-18.0 if audit_verdict == "REJECT_REEDIT" else 0.0)
            upload_adj = 8.0 if uploaded else (-10.0 if skipped_dup else 0.0)
            score = max(0.0, min(100.0, base_audit * 0.80 + approve_adj + upload_adj))
            won = (audit_verdict == "APPROVE" and base_audit >= 85.0 and uploaded)
            if audit_verdict == "REJECT_REEDIT":
                issues.append("AI审计打回→降低框架权重并隔离坏切片")
            elif uploaded and base_audit >= 90:
                issues.append("高分过审已入GMV Max池→离线优先权重")
            diag_text = " | ".join(issues) or "离线台账基线评估"

        rec_out = {
            "video": vname,
            "framework_id": fw_id,
            "hook_clip": hook_clip,
            "opener_type": opener_type,
            "impressions": impr,
            "orders": orders,
            "gmv_vnd": round(gmv_vnd, 2),
            "spend_vnd": round(spend_vnd, 2),
            "hook_2s": round(h2 * 100, 1),
            "hold_4s": round(h4 * 100, 1),
            "hold_6s": round(h6 * 100, 1),
            "ctr": round(ctr * 100, 2),
            "cvr": round(cvr * 100, 2),
            "roas": round(roas, 2),
            "audit_score": float(audit_score) if audit_score is not None else None,
            "audit_verdict": audit_verdict,
            "uploaded": uploaded,
            "won": won,
            "score": round(score, 2),
            "diagnosis": diag_text,
        }
        diagnostics.append(rec_out)

        if qualifies:
            fw_buckets.setdefault(fw_id, []).append(rec_out)
            opener_buckets.setdefault(opener_type, []).append(rec_out)
            if impr >= min_impr and hook_clip and h2 > 0:
                hook_retentions.setdefault(hook_clip, []).append(h2)

    # Rank frameworks
    ranked_fws: list[dict[str, Any]] = []
    for fw_id, items in fw_buckets.items():
        cnt = len(items)
        raw_avg_score = sum(x["score"] for x in items) / cnt
        # Light Bayesian shrinkage in offline mode prevents 1-sample variance from dominating
        adj_score = raw_avg_score if has_perf_data else ((sum(x["score"] for x in items) + 2.0 * 74.0) / (cnt + 2.0))
        total_orders = sum(x["orders"] for x in items)
        avg_roas = sum(x["roas"] for x in items) / cnt
        avg_h2 = sum(x["hook_2s"] for x in items) / cnt
        approved_cnt = sum(1 for x in items if x["audit_verdict"] == "APPROVE")
        audited_cnt = sum(1 for x in items if x["audit_verdict"] in ("APPROVE", "REJECT_REEDIT"))
        approve_rate = (approved_cnt / audited_cnt) if audited_cnt else 0.0
        uploaded_cnt = sum(1 for x in items if x["uploaded"])
        ranked_fws.append(
            {
                "framework_id": fw_id,
                "samples": cnt,
                "orders": total_orders,
                "avg_score": round(adj_score, 2),
                "raw_avg_score": round(raw_avg_score, 2),
                "avg_roas": round(avg_roas, 2),
                "avg_hook_2s": round(avg_h2, 1),
                "approve_rate": round(approve_rate, 3),
                "uploaded_count": uploaded_cnt,
            }
        )

    ranked_fws.sort(
        key=lambda x: (x["avg_score"], x["orders"], x["avg_roas"], x["samples"]),
        reverse=True,
    )

    n = len(ranked_fws)
    bottom_k = max(1, round(n * float(prune_pct))) if n >= 3 else 0
    top_k = max(1, round(n * 0.25)) if n >= 3 else (1 if n > 0 else 0)

    weights: dict[str, float] = {}
    pruned: list[str] = []

    for idx, fw in enumerate(ranked_fws):
        fid = fw["framework_id"]
        is_bottom_20 = bottom_k > 0 and idx >= (n - bottom_k)
        is_proven_winner = has_perf_data and (fw["orders"] >= 3 or fw["avg_roas"] >= 2.5)
        is_hard_loser = has_perf_data and (fw["orders"] == 0 and 0 < fw["avg_roas"] < 1.0)

        if (is_bottom_20 and not is_proven_winner) or is_hard_loser:
            w = 0.2
            pruned.append(fid)
        elif has_perf_data:
            if fw["orders"] >= 5 or fw["avg_roas"] >= 3.5:
                w = 3.0
            elif is_proven_winner:
                w = 2.5
            elif idx < top_k or fw["orders"] >= 1:
                w = 2.0
            else:
                w = 1.0
        else:
            if idx < top_k and fw["avg_score"] >= 78.0:
                w = 2.0 if (fw["approve_rate"] >= 0.85 and fw["samples"] >= 5) else 1.6
            elif fw["approve_rate"] >= 0.80 and fw["avg_score"] >= 76.0:
                w = 1.2
            else:
                w = 1.0

        weights[fid] = round(w, 2)
        fw["weight"] = round(w, 2)
        fw["pruned"] = fid in pruned

    # Blacklist weak 0-2s hook clips (<35% avg 2s retention with >=min_impr)
    blacklist = sorted(
        clip for clip, vals in hook_retentions.items() if vals and (sum(vals) / len(vals)) < 0.35
    )

    # AI-hook vs Real-hook A/B win rate & allocation ratio
    ai_items = opener_buckets.get("ai_hook") or []
    real_items = opener_buckets.get("real_hook") or []

    def _summarize_bucket(items: list[dict[str, Any]]) -> dict[str, Any]:
        if not items:
            return {
                "samples": 0,
                "wins": 0,
                "win_rate": 0.0,
                "avg_hook_2s": 0.0,
                "avg_ctr": 0.0,
                "avg_roas": 0.0,
                "avg_score": 0.0,
            }
        wins = sum(1 for x in items if x["won"])
        cnt = len(items)
        return {
            "samples": cnt,
            "wins": wins,
            "win_rate": round(wins / cnt, 4),
            "avg_hook_2s": round(sum(x["hook_2s"] for x in items) / cnt, 1),
            "avg_ctr": round(sum(x["ctr"] for x in items) / cnt, 2),
            "avg_roas": round(sum(x["roas"] for x in items) / cnt, 2),
            "avg_score": round(sum(x["score"] for x in items) / cnt, 1),
        }

    ai_stat = _summarize_bucket(ai_items)
    real_stat = _summarize_bucket(real_items)

    if ai_stat["samples"] >= 3 and real_stat["samples"] >= 3:
        win_delta = ai_stat["win_rate"] - real_stat["win_rate"]
        score_delta = (ai_stat["avg_score"] - real_stat["avg_score"]) / 100.0
        shift = (win_delta * 25.0) + (score_delta * 15.0)
        ai_pct = round(max(30.0, min(70.0, 50.0 + shift)), 1)
        real_pct = round(100.0 - ai_pct, 1)
        ab_winner = "ai_hook" if ai_pct > 52.0 else ("real_hook" if real_pct > 52.0 else "tie")
    else:
        ai_pct = 50.0
        real_pct = 50.0
        ab_winner = "insufficient_data"

    ab_hook_ratio = {
        "ai_pct": ai_pct,
        "real_pct": real_pct,
        "ai_win_rate": ai_stat["win_rate"],
        "real_win_rate": real_stat["win_rate"],
        "ai_samples": ai_stat["samples"],
        "real_samples": real_stat["samples"],
        "ai_avg_score": ai_stat["avg_score"],
        "real_avg_score": real_stat["avg_score"],
        "ai_avg_roas": ai_stat["avg_roas"],
        "real_avg_roas": real_stat["avg_roas"],
        "winner": ab_winner,
    }

    # Backward-compatible opener_ab map
    opener_ab: dict[str, dict[str, Any]] = {}
    if ai_stat["samples"] > 0:
        opener_ab["ai_hook"] = ai_stat
    if real_stat["samples"] > 0:
        opener_ab["real_ugc"] = real_stat

    # Top winners list
    if has_perf_data:
        winner_cands = [x for x in diagnostics if x["orders"] > 0 or x["roas"] >= 2.0]
        winner_cands.sort(key=lambda x: (x["orders"], x["roas"], x["score"]), reverse=True)
    else:
        winner_cands = [x for x in diagnostics if x["audit_verdict"] == "APPROVE" and x["uploaded"]]
        winner_cands.sort(key=lambda x: (x["audit_score"] or 0.0, x["score"]), reverse=True)

    top_winners = [
        {
            "video": w["video"],
            "framework_id": w["framework_id"],
            "opener_type": w["opener_type"],
            "orders": w["orders"],
            "roas": w["roas"],
            "gmv_vnd": w["gmv_vnd"],
            "audit_score": w["audit_score"],
            "uploaded": w["uploaded"],
            "score": w["score"],
            "fission_eligible": w["orders"] >= 3,
        }
        for w in winner_cands[:10]
    ]

    return {
        "metrics_source": "gmvmax_creative_metrics" if has_perf_data else "offline_ledger_and_audit",
        "weights": weights,
        "pruned": pruned,
        "ranked_frameworks": ranked_fws,
        "ab_hook_ratio": ab_hook_ratio,
        "opener_ab": opener_ab,
        "top_winners": top_winners,
        "blacklisted_hooks": blacklist,
        "diagnostics": diagnostics,
    }


def _collect_sku_records(
    sku_dir: Path,
    queue_by_file: dict[str, dict[str, Any]],
    live_metrics_by_video: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    canonical_ids, prefix_map = _load_canonical_framework_map(sku_dir)
    ometa = _load_json(sku_dir / "output" / "_output_meta.json", {})
    if not isinstance(ometa, dict):
        ometa = {}
    audit_latest = _load_json(sku_dir / "output" / "_audit_report_latest.json", {})
    audit_scores_latest: dict[str, float] = {}
    if isinstance(audit_latest, dict):
        for entry in (audit_latest.get("approved") or []) + (audit_latest.get("rejected") or []):
            if isinstance(entry, dict) and entry.get("name") and entry.get("score") is not None:
                audit_scores_latest[str(entry["name"])] = float(entry["score"])

    metrics = load_metrics(sku_dir)
    if live_metrics_by_video:
        short_to_full = {
            str(q.get("short")): fname
            for fname, q in queue_by_file.items()
            if isinstance(q, dict) and q.get("short")
        }
        known_files = set(ometa.keys()) | set(queue_by_file.keys()) | set(metrics.keys())
        for vkey, live_row in live_metrics_by_video.items():
            full_name = short_to_full.get(vkey, vkey)
            if full_name in known_files or full_name.startswith(sku_dir.name):
                merged = dict(metrics.get(full_name) or {})
                merged.update({k: v for k, v in live_row.items() if k != "video_name"})
                metrics[full_name] = merged
    all_video_names: list[str] = []
    seen: set[str] = set()
    for src in (metrics.keys(), ometa.keys(), queue_by_file.keys()):
        for vname in src:
            if vname and vname not in seen:
                seen.add(vname)
                all_video_names.append(vname)

    records: list[dict[str, Any]] = []
    for vname in all_video_names:
        m = metrics.get(vname) if isinstance(metrics.get(vname), dict) else {}
        info = ometa.get(vname) if isinstance(ometa.get(vname), dict) else {}
        q_item = queue_by_file.get(vname) if isinstance(queue_by_file.get(vname), dict) else {}

        raw_fw = info.get("framework_id") or m.get("framework_id") or ""
        if not raw_fw:
            # Infer framework from filename `<sku>_v0001_<fw_id>.mp4` if metadata absent
            m_fn = re.search(r"_v\d+_(.+?)\.mp4$", vname)
            raw_fw = m_fn.group(1) if m_fn else "unknown"
        fw_id = normalize_framework_id(raw_fw, canonical_ids, prefix_map)

        clips = info.get("clips") or []
        hook_clip = info.get("hook_clip") or (clips[0] if clips else "")
        opener_type = _normalize_opener_type(info.get("opener_type") or m.get("opener_type"), hook_clip)

        q_status = str(q_item.get("status") or "")
        uploaded = bool(info.get("archived_uploaded")) or q_status == "uploaded"
        skipped_dup = q_status == "skipped_dup_opener"

        audit_score = info.get("audit_score")
        if audit_score is None and vname in audit_scores_latest:
            audit_score = audit_scores_latest[vname]

        records.append(
            {
                "video": vname,
                "framework_id": fw_id,
                "hook_clip": hook_clip,
                "opener_type": opener_type,
                "impressions": int(m.get("impressions") or 0),
                "hook_2s_rate": float(m.get("hook_2s_rate") or 0.0),
                "hold_4s_rate": float(m.get("hold_4s_rate") or 0.0),
                "hold_6s_rate": float(m.get("hold_6s_rate") or 0.0),
                "full_watch_rate": float(m.get("full_watch_rate") or 0.0),
                "ctr": float(m.get("ctr") or 0.0),
                "cvr": float(m.get("cvr") or 0.0),
                "spend_vnd": float(m.get("spend_vnd") or 0.0),
                "gmv_vnd": float(m.get("gmv_vnd") or 0.0),
                "orders": int(m.get("orders") or 0),
                "roas": float(m.get("roas") or 0.0),
                "audit_score": audit_score,
                "audit_verdict": info.get("audit_verdict") or "",
                "uploaded": uploaded,
                "skipped_dup": skipped_dup,
            }
        )
    return records


def analyze_and_evolve(
    sku_dir: Path,
    min_impr: int = 500,
    prune_pct: float = 0.20,
    queue_by_file: dict[str, dict[str, Any]] | None = None,
    live_metrics_by_video: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    sdir = Path(sku_dir)
    if queue_by_file is None:
        q_idx = load_publish_queue_index()
        queue_by_file = q_idx.get(sdir.name, {})

    records = _collect_sku_records(
        sdir,
        queue_by_file=queue_by_file,
        live_metrics_by_video=live_metrics_by_video,
    )
    res = compute_framework_weights(records, min_impr=min_impr, prune_pct=prune_pct)

    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    fw_out = {
        "updated_at": now_str,
        "sku": sdir.name,
        "metrics_source": res["metrics_source"],
        "weights": res["weights"],
        "pruned": res["pruned"],
        "ab_hook_ratio": res["ab_hook_ratio"],
        "top_winners": res["top_winners"],
        "ranked_frameworks": res["ranked_frameworks"],
        "opener_ab": res["opener_ab"],
        "total_videos_analyzed": len(records),
        "uploaded_count": sum(1 for r in records if r["uploaded"]),
    }

    _save_json(sdir / "framework_weights.json", fw_out)
    _save_json(
        sdir / "hook_blacklist.json",
        {"updated_at": now_str, "blacklisted_hooks": res["blacklisted_hooks"]},
    )

    # Markdown report
    ab = res["ab_hook_ratio"]
    lines = [
        f"# 素材数据进化报告 ({sdir.name})",
        (
            f"- 更新时间：`{now_str}` | 数据源：`{res['metrics_source']}` | "
            f"已分析视频数：`{len(records)}` | 框架数：`{len(res['ranked_frameworks'])}` | "
            f"淘汰后20%框架：`{len(res['pruned'])}` | 自动拉黑弱开场镜头：`{len(res['blacklisted_hooks'])}`"
        ),
        "",
        "## 框架权重进化表（`02_mix_and_render.py` 下一批混剪自动读取）",
        "| 框架 ID | 样本数 | 订单 | 均分 | 均 ROI | 过审率 | 状态 | 下轮采样权重 |",
        "|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for fw in res["ranked_frameworks"]:
        status_lbl = "PRUNED(后20%)" if fw["pruned"] else ("BOOST" if fw["weight"] >= 1.6 else "ACTIVE")
        lines.append(
            f"| `{fw['framework_id']}` | {fw['samples']} | {fw['orders']} | {fw['avg_score']} | "
            f"{fw['avg_roas']} | {round(fw['approve_rate']*100,1)}% | {status_lbl} | **{fw['weight']}x** |"
        )
    lines += [
        "",
        "## AI 原创首镜 vs 实拍 UGC 首镜 A/B 对比",
        f"- 推荐下轮配比：**AI Hook {ab['ai_pct']}%** / **Real Hook {ab['real_pct']}%** (胜出方：`{ab['winner']}`)",
        "| 首镜来源 | 样本数 | 胜率 | 均 ROI | 综合分 |",
        "|---|---:|---:|---:|---:|",
        f"| AI 原创首镜 (WF7 4080) | {ab['ai_samples']} | {round(ab['ai_win_rate']*100,1)}% | {ab['ai_avg_roas']} | {ab['ai_avg_score']} |",
        f"| 实拍/混剪 UGC 首镜 | {ab['real_samples']} | {round(ab['real_win_rate']*100,1)}% | {ab['real_avg_roas']} | {ab['real_avg_score']} |",
    ]
    if res["blacklisted_hooks"]:
        lines += ["", "## 已自动拉黑的低 2s 留存首帧镜头（<35%）", *[f"- `{c}`" for c in res["blacklisted_hooks"]]]
    (sdir / "creative_evolution_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        f"=== 素材进化完成 ({sdir.name}) | 来源={res['metrics_source']} | 框架={len(res['weights'])} "
        f"| 淘汰={len(res['pruned'])} | AI/Real={ab['ai_pct']}/{ab['real_pct']}% ===",
        flush=True,
    )
    return fw_out


def run_global_optimization(
    skus: list[str] | None = None,
    products_root: Path = PRODUCTS_ROOT,
    output_path: Path = GLOBAL_FRAMEWORK_WEIGHTS_PATH,
    queue_path: Path = GMVMAX_QUEUE_PATH,
    min_impr: int = 500,
    prune_pct: float = 0.20,
    offline: bool = False,
    cdp_port: int = 9223,
) -> dict[str, Any]:
    target_skus = list(skus) if skus is not None else list(ACTIVE_SKUS)
    baseline_src, baseline_data = load_latest_baseline(CONFIG_DIR)
    queue_idx = load_publish_queue_index(queue_path)

    if offline:
        cdp_res = {"ok": False, "status": "skipped_offline", "rows": []}
    else:
        cdp_res = fetch_live_cdp_creative_metrics(cdp_port=cdp_port)

    skus_payload: dict[str, dict[str, Any]] = {}
    for sku in target_skus:
        sdir = products_root / sku
        if not sdir.exists():
            continue
        fw_out = analyze_and_evolve(
            sdir,
            min_impr=min_impr,
            prune_pct=prune_pct,
            queue_by_file=queue_idx.get(sku, {}),
            live_metrics_by_video=cdp_res.get("metrics_by_video") or None,
        )
        skus_payload[sku] = {
            "weights": fw_out["weights"],
            "pruned": fw_out["pruned"],
            "ab_hook_ratio": fw_out["ab_hook_ratio"],
            "top_winners": fw_out["top_winners"],
            "metrics_source": fw_out["metrics_source"],
            "total_videos_analyzed": fw_out["total_videos_analyzed"],
            "uploaded_count": fw_out["uploaded_count"],
        }

    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    global_doc: dict[str, Any] = {
        "updated_at": now_str,
        "mode": "offline" if (offline or not cdp_res.get("ok")) else "live_cdp_readonly",
        "cdp_status": cdp_res.get("status"),
        "baseline_source": baseline_src,
        "shop_baseline_totals": baseline_data.get("shop_totals") if isinstance(baseline_data, dict) else None,
        "skus": skus_payload,
    }
    _save_json(output_path, global_doc)
    if output_path.resolve() == GLOBAL_FRAMEWORK_WEIGHTS_PATH.resolve():
        _save_json(FEEDBACK_LAST_RUN_PATH, {"last_run_ts": int(time.time()), "last_run_at": now_str})
    return global_doc


def _update_single_sku_in_global(
    sku_name: str,
    fw_out: dict[str, Any],
    output_path: Path = GLOBAL_FRAMEWORK_WEIGHTS_PATH,
    mode: str = "single_sku",
) -> None:
    existing = _load_json(output_path, {})
    if not isinstance(existing, dict):
        existing = {}
    skus_map = existing.get("skus") if isinstance(existing.get("skus"), dict) else {}
    skus_map[sku_name] = {
        "weights": fw_out["weights"],
        "pruned": fw_out["pruned"],
        "ab_hook_ratio": fw_out["ab_hook_ratio"],
        "top_winners": fw_out["top_winners"],
        "metrics_source": fw_out["metrics_source"],
        "total_videos_analyzed": fw_out["total_videos_analyzed"],
        "uploaded_count": fw_out["uploaded_count"],
    }
    existing["updated_at"] = fw_out["updated_at"]
    existing.setdefault("mode", mode)
    existing["skus"] = skus_map
    _save_json(output_path, existing)


def main() -> None:
    ap = argparse.ArgumentParser(description="Creative 2s/4s/6s Retention & GMV Max Feedback Optimizer")
    ap.add_argument("--sku-dir", default="", help="Single SKU directory (legacy mode; omit for all active SKUs)")
    ap.add_argument("--import-csv", default="", help="Optional TikTok Creative Performance CSV export (with --sku-dir)")
    ap.add_argument("--min-impr", type=int, default=500, help="Min impressions threshold for live creative metrics")
    ap.add_argument("--prune-pct", type=float, default=0.20, help="Bottom fraction of frameworks to prune (default 0.20)")
    ap.add_argument("--offline", action="store_true", help="Offline mode using local ledgers, audit scores & baseline (no CDP)")
    ap.add_argument("--cdp-port", type=int, default=9223, help="Read-only Chrome CDP port for live mode (default 9223)")
    ap.add_argument("--output", default=str(GLOBAL_FRAMEWORK_WEIGHTS_PATH), help="Global framework_weights.json output path")
    args = ap.parse_args()

    if args.sku_dir:
        sku_dir = Path(args.sku_dir)
        if args.import_csv:
            cnt = import_csv_metrics(sku_dir, Path(args.import_csv))
            print(f"Imported {cnt} video metric rows from {args.import_csv}", flush=True)
        fw_out = analyze_and_evolve(sku_dir, min_impr=args.min_impr, prune_pct=args.prune_pct)
        _update_single_sku_in_global(
            sku_dir.name,
            fw_out,
            output_path=Path(args.output),
            mode="offline" if args.offline else "single_sku",
        )
        return

    res = run_global_optimization(
        output_path=Path(args.output),
        min_impr=args.min_impr,
        prune_pct=args.prune_pct,
        offline=args.offline,
        cdp_port=args.cdp_port,
    )
    print(
        f"=== 全局框架权重已写入 {args.output} | mode={res['mode']} | SKUs={len(res['skus'])} ===",
        flush=True,
    )
    # Phase 3: Automatically trigger GMV Max 24h AI Auditor Calibration Loop!
    try:
        spec_cal = importlib.util.spec_from_file_location("aud_cal", Path(__file__).resolve().parent / "07c_auditor_calibrator.py")
        cal_mod = importlib.util.module_from_spec(spec_cal)
        spec_cal.loader.exec_module(cal_mod)
        cal_mod.run_calibration(extract_vlm_rules=not args.offline)
    except Exception as _ce:
        print(f"[WARN] Phase 3 auditor calibrator skipped: {_ce}", flush=True)


if __name__ == "__main__":
    main()
