#!/usr/bin/env python3
"""
Video Factory V2 — Nightly 20:30 UTC+7 4-Line Harvest & Shot-Gap Reporter (`ORD_20261226_008` ④).

Outputs EXACTLY 1 concise data line per SKU in `source_phase.sku_order` (`#01B -> #06 -> #N8 -> #04`):
  看封面数 | 下载成功数 | 可用数(及可用率) | 镜头缺口(含总缺口与分角色)
Also checks SOP Section 12 stop-blind-download threshold (`after_downloads >= 150` and `usable_ratio < 0.05`).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from auto_shot_scheduler_v2 import SKU_SHORT_CODE, compute_sku_gap, load_shot_library
from config import DIR_INBOX, DIR_SHOTS, DIR_VERIFIED, load_pipeline_rules, load_truth
from shot_usage_ledger_v2 import ShotUsageLedgerV2, now_utc7


def build_daily_4line_report(
    date_prefix: str | None = None,
    shop: str = "B_shop",
) -> tuple[dict[str, Any], str]:
    rules = load_pipeline_rules()
    hcfg = rules.get("harvest") or {}
    stop_cfg = hcfg.get("stop_blind_download") or {"after_downloads": 150, "usable_ratio_below": 0.05}
    sku_order = list((rules.get("source_phase") or {}).get("sku_order") or [
        "bathroom_magic_eraser_vn",
        "volume_magic_comb_vn",
        "nano_hair_remover_vn",
        "pu_lotion_applicator_vn",
    ])
    today_str = date_prefix or now_utc7().strftime("%Y-%m-%d")

    rows: list[dict[str, Any]] = []
    lines: list[str] = []

    for sku in sku_order:
        truth = load_truth(sku)
        code = truth.get("batch_code", SKU_SHORT_CODE.get(sku, sku))
        inbox_dir = DIR_INBOX / sku
        led_p = inbox_dir / "wf24b_harvest_ledger.json"
        covers_seen = 0
        dl_ok = 0
        dl_total_cum = 0
        # Count real cover pre-screen artifacts in _covers/
        covers_dir = inbox_dir / "_covers"
        if covers_dir.exists():
            for cf in covers_dir.glob("*.jpg"):
                if date_prefix:
                    mtime_d = now_utc7().fromtimestamp(cf.stat().st_mtime, tz=now_utc7().tzinfo).strftime("%Y-%m-%d")
                    if mtime_d != today_str:
                        continue
                covers_seen += 1
        # Count real downloaded provenance JSONs in 01_raw_inbox/{sku}/
        if inbox_dir.exists():
            for pf in inbox_dir.glob("*.provenance.json"):
                dl_total_cum += 1
                try:
                    pdoc = json.loads(pf.read_text(encoding="utf-8-sig"))
                    dt_s = str(pdoc.get("downloaded_at") or "")
                except Exception:
                    dt_s = ""
                if not date_prefix or dt_s.startswith(today_str):
                    dl_ok += 1
        if led_p.exists():
            try:
                hl = json.loads(led_p.read_text(encoding="utf-8-sig"))
                for run in hl.get("runs") or []:
                    ts = str(run.get("ts") or "")
                    if not date_prefix or ts.startswith(today_str):
                        covers_seen = max(covers_seen, int(run.get("covers_checked") or 0))
                if dl_total_cum == 0:
                    dl_total_cum = len(hl.get("harvested_ids") or [])
            except Exception:
                pass

        ver_p = DIR_VERIFIED / sku / "verified_manifest.json"
        usable_raw = 0
        if ver_p.exists():
            try:
                vm = json.loads(ver_p.read_text(encoding="utf-8-sig"))
                usable_raw = len(vm.get("passed") or [])
            except Exception:
                pass

        lib_p = DIR_SHOTS / sku / "shot_library_v2.json"
        if lib_p.exists():
            lib = load_shot_library(sku, library_path=lib_p)
            sul = ShotUsageLedgerV2(sku, rules=rules)
            gap = compute_sku_gap(sku, list(lib.get("shots") or []), sul, rules=rules, shop=shop)
            role_gaps = " ".join(f"{k}-{v}" for k, v in gap["gap_by_role"].items() if v > 0) or "全角色达标"
            gap_desc = f"可用{gap['eligible_shots']}/60(来源{gap['eligible_distinct_sources']}/12) 缺:{role_gaps}"
        else:
            gap_desc = "未建库(缺60镜/12源)"

        denom = max(dl_total_cum, dl_ok)
        usable_ratio = round(usable_raw / denom, 4) if denom > 0 else 0.0
        stop_blind_triggered = (
            denom >= int(stop_cfg.get("after_downloads", 150))
            and usable_ratio < float(stop_cfg.get("usable_ratio_below", 0.05))
        )
        warn_tag = " [触发停盲下<5%]" if stop_blind_triggered else ""
        line = f"{code} | 看封面:{covers_seen} | 下载成功:{dl_ok} | 可用原片:{usable_raw} | 镜头缺口:{gap_desc}{warn_tag}"
        lines.append(line)
        rows.append({
            "sku": sku,
            "batch_code": code,
            "covers_seen": covers_seen,
            "downloads_ok": dl_ok,
            "downloads_cumulative": denom,
            "usable_raw_count": usable_raw,
            "usable_ratio": usable_ratio,
            "stop_blind_download_triggered": stop_blind_triggered,
            "gap_desc": gap_desc,
        })

    return {"date": today_str, "rows": rows}, "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Nightly 20:30 4-line harvest & shot-gap report")
    ap.add_argument("--date", default="", help="Optional YYYY-MM-DD filter (blank = all recorded runs)")
    args = ap.parse_args()
    _, text = build_daily_4line_report(date_prefix=args.date or None)
    print(text)


if __name__ == "__main__":
    main()
