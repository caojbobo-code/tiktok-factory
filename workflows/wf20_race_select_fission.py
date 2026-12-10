#!/usr/bin/env python3
"""
WF20: Fixed "赛马 → 留优 → 裂变" (Race -> Select -> Fission) Native-UGC Video Pipeline.

Replaces blind 500-video bulk flooding (`WF4`, permanently paused unless opt-in flag exists)
with a disciplined, ROI-calibrated 3-stage industrial loop:
  Stage 1 (`--mode race`):
      Generate 4-6 orthogonal Native-UGC V2.2 S-grade (>=90pt) mother videos via WF17
      (expressive Gemini 3.8 VN Voice Bank + physical ASMR + native TikTok outlined captions),
      reserve 1-to-1 unique 30-day bilingual captions, enqueue for WF5 `--public-profile`,
      and emit an exact 4 x 50,000 VND = 200,000 VND/day Creative Boost plan.
  Stage 2 (`--mode evaluate`):
      Pull live Creative Boost & GMV Max telemetry via WF19 + Phase-3 Calibrator (`07c`),
      classify every racing mother into SCALE (Winner), HOLD/WARMING, or KILL (Stop-Loss),
      and surface ready-to-fission winners + stop-loss actions.
  Stage 3 (`--mode fission`):
      Given a SCALE winner slot/video, lock its proven middle/close beat clips (`beats 2..5`)
      while surgically generating 5-10 unique micro-variants rotating:
        - Distinct VN UGC voice personas (6-voice bank: Saigon/Hanoi/Female/Male)
        - Unique high-motion 0-2s opening hook clips (dHash < 0.78 anti-dup)
        - Subtle framing/zoom/color seeds & hook sticker styling
        - Unique 30-day deduped bilingual captions
      Every child MUST pass full V2 Director Audit (>=90pt Grade=S) before queuing to WF5!
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
WF_DIR = ROOT / "workflows"
STATE_PATH = ROOT / "config" / "wf20_pipeline_state.json"
BOOST_FEEDBACK_PATH = ROOT / "config" / "dishcloth_v2_boost_feedback_latest.json"
WF4_FLAG_PATH = ROOT / "config" / "wf4_enable_bulk_loop.flag"
REPORT_MD_PATH = ROOT / "tri_agent_hub" / "shared_files" / "WF20_赛马留优裂变状态板.md"

sys.path.insert(0, str(ENGINE_DIR))
sys.path.insert(0, str(WF_DIR))


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _load_state() -> dict:
    st = _load_json(STATE_PATH, {})
    if not isinstance(st, dict):
        st = {}
    st.setdefault("schema_version", "2.2")
    st.setdefault("wf4_bulk_disabled", not WF4_FLAG_PATH.exists())
    st.setdefault("skus", {})
    st.setdefault("fission_history", [])
    return st


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _classify_video(v: dict) -> tuple[str, str]:
    """Apply Boss's strict Race -> Select -> Fission decision rules."""
    spend = float(v.get("spend_vnd") or v.get("cost_vnd") or 0)
    impr = int(v.get("impressions") or 0)
    orders = int(v.get("orders") or 0)
    roi = float(v.get("roi") or 0.0)
    p2s = float(v.get("play_2s_pct") or v.get("play_2s_rate") or 0.0)
    ctr = float(v.get("ctr_pct") or 0.0)

    cvr = float(v.get("cvr_pct") or 0.0)

    if (orders >= 2 and roi >= 2.2) or (orders >= 3 and roi >= 1.65) or (impr >= 1000 and p2s >= 60.0 and ctr >= 2.8):
        return "SCALE", f"🔥 跑出爆款信号(单={orders}, ROI={roi:.2f}, 2s={p2s:.1f}%, CTR={ctr:.2f}%) -> 立即解锁 1:5 裂变！"
    if spend >= 40000 and spend < 58000 and orders == 0 and cvr >= 5.0:
        return "HOLD", f"🟡 已有站内转化(CVR={cvr:.1f}%, 2s={p2s:.1f}%)但ROI2归因延迟 -> 暂不误杀，待落账复判"
    if (spend >= 40000 and orders == 0) or (spend >= 50000 and orders == 1 and roi < 0.6) or (impr >= 800 and p2s < 30.0):
        return "KILL", f"❌ 触发止损红线(耗={spend:,.0f}₫, 单={orders}, ROI={roi:.2f}, 2s={p2s:.1f}%) -> 关停加热+自动沉淀避坑规则"
    if spend > 0 or impr > 0:
        return "HOLD", f"🟡 正常冷启爬坡中(耗={spend:,.0f}₫, 曝光={impr}, 2s={p2s:.1f}%) -> 继续观察至满40K₫"
    return "WARMING", "⏳ 创意加热待起量中（尚未消耗）"


def _write_status_markdown(st: dict) -> None:
    lines = [
        "# WF20 赛马 → 留优 → 裂变 工业流水线状态板",
        f"- 更新时间: `{st.get('updated_at', time.strftime('%Y-%m-%d %H:%M:%S'))}`",
        f"- WF4 盲产 500 条池状态: `{'已锁定停用 (100%走精兵赛马)' if not WF4_FLAG_PATH.exists() else '⚠️ 手动开启'}`",
        f"- 语音引擎: `V2.2 Native-UGC (Gemini 3.8 Expressive VN 6人声库 + 物理ASMR + TikTok原生无框字幕)`",
        "",
        "## 各 SKU 赛马与留优判定",
        "| SKU | 波次 | 赛马母片/槽位 | Item ID | 消耗(VND) | 曝光 | 2s播放 | CTR | CVR | 订单 | GMV(VND) | ROI | 判定 | 建议动作 |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for sku, sdata in (st.get("skus") or {}).items():
        vids = sdata.get("live_evaluations") or []
        if not vids:
            lines.append(f"| `{sku}` | - | 母片数={len(sdata.get('race_mothers') or [])} | - | 0 | 0 | - | - | - | 0 | 0 | 0.00 | `{sdata.get('stage','IDLE')}` | 待上传或待加热 |")
            continue
        for v in vids:
            lines.append(
                f"| `{sku}` | `{v.get('wave','Wave1')}` | `{v.get('slot_id','')}` | `{v.get('item_id','')}` | "
                f"{float(v.get('spend_vnd') or 0):,.0f} | {int(v.get('impressions') or 0)} | "
                f"{float(v.get('play_2s_pct') or 0):.1f}% | {float(v.get('ctr_pct') or 0):.2f}% | "
                f"{float(v.get('cvr_pct') or 0):.1f}% | {int(v.get('orders') or 0)} | "
                f"{float(v.get('gmv_vnd') or 0):,.0f} | {float(v.get('roi') or 0):.2f} | "
                f"**{v.get('verdict','WARMING')}** | {v.get('action_zh','')} |"
            )

    fh = st.get("fission_history") or []
    if fh:
        lines += [
            "",
            "## 1:5 爆款母片裂变记录",
            "| 时间 | SKU | 胜出母片槽位 | 裂变子片(S级通过) | 覆盖越语人声数 |",
            "|---|---|---|---:|---:|",
        ]
        for rec in fh[-10:]:
            lines.append(
                f"| `{rec.get('ts','')}` | `{rec.get('sku','')}` | `{rec.get('mother_slot','')}` | "
                f"{rec.get('approved_count',0)}/{rec.get('requested_variants',0)} | {len(rec.get('personas_used') or [])} |"
            )
    REPORT_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Stage 1: RACE (Produce 4-6 orthogonal Native-UGC V2.2 S-grade mothers)
# ---------------------------------------------------------------------------
def run_race(sku: str, count: int = 4, only_slots: str = "", target_account: str = "", auto_upload: bool = False) -> dict:
    count = max(1, min(6, int(count)))  # Hard cap <= 6 per race batch (NEVER flood 500!)
    sku_dir = ROOT / "products" / sku
    if not sku_dir.exists():
        raise FileNotFoundError(f"SKU directory not found: {sku_dir}")

    print(f"=== [WF20 STAGE 1: 赛马母片精产] SKU={sku} | 目标={count}条 V2.2 Native-UGC S级母片 ===", flush=True)
    if not WF4_FLAG_PATH.exists():
        print("  [GUARD ✅] WF4 盲产500条大池已永久锁定停用，仅产正交精品母片。", flush=True)

    cmd = [
        sys.executable, "-u", str(WF_DIR / "wf17_hook_elite_studio.py"),
        "--sku-dir", str(sku_dir),
        "--count", str(count),
        "--max-rounds", "3",
        "--enqueue-sku", sku,
        "--voice-engine", "ugc",
    ]
    if only_slots.strip():
        cmd += ["--only-slots", only_slots.strip()]
    if target_account.strip():
        cmd += ["--target-account", target_account.strip()]

    rc = subprocess.run(cmd)
    if rc.returncode != 0:
        raise RuntimeError(f"WF17 race render exited with code {rc.returncode}")

    out_dir = sku_dir / ("elite_race2" if sku == "dishcloth_zero_vn" else "elite_v2")
    manifest = _load_json(out_dir / "elite_manifest.json", {})
    approved = manifest.get("approved") or []

    st = _load_state()
    sdata = st["skus"].setdefault(sku, {})
    sdata["stage"] = "RACE_READY_TO_BOOST" if approved else "RACE_FAILED"
    sdata["last_race_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    sdata["race_mothers"] = [
        {
            "slot_id": r.get("id"),
            "archetype": r.get("archetype"),
            "file": r.get("file"),
            "path": r.get("path"),
            "score": r.get("total_score"),
            "voice_persona": (r.get("voice_meta") or {}).get("persona_id", ""),
            "clips": r.get("clips") or [],
            "caption_vi": r.get("caption_vi", ""),
            "caption_zh": r.get("caption_zh", ""),
            "boost_budget_plan_vnd": 50000,
        }
        for r in approved
    ]
    sdata["recommended_daily_boost_vnd"] = len(approved) * 50000
    st["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save_json(STATE_PATH, st)
    _write_status_markdown(st)

    if auto_upload and approved:
        print(f"  [WF20 -> WF5] 自动公开主页同步上传 {len(approved)} 条 S级母片...", flush=True)
        u_cmd = [
            sys.executable, "-u", str(WF_DIR / "wf5_auto_creative_uploader.py"),
            "--skus", sku, "--max-per-sku", str(len(approved)), "--public-profile",
        ]
        if target_account.strip():
            u_cmd += ["--account", target_account.strip()]
        subprocess.run(u_cmd, check=False)

    print(
        f"[WF20 RACE DONE] SKU={sku} | S级母片={len(approved)}/{count} | "
        f"建议创意作品加热预算={len(approved) * 50000:,} VND/天 ({len(approved)} × 50,000₫)",
        flush=True,
    )
    return {"ok": True, "sku": sku, "approved": len(approved), "budget_vnd": len(approved) * 50000}


# ---------------------------------------------------------------------------
# Stage 2: EVALUATE (Select winners SCALE vs losers KILL via WF19 + 07c)
# ---------------------------------------------------------------------------
def run_evaluate(sku: str = "dishcloth_zero_vn", skip_fetch: bool = False) -> dict:
    print(f"=== [WF20 STAGE 2: 留优判定与校准] SKU={sku} | skip_fetch={skip_fetch} ===", flush=True)
    is_race2 = "race2" in sku.lower()
    if is_race2:
        wave_specs = [
            ("Race2_V2.2", ROOT / "config" / "dishcloth_race2_v22_boost_test.json", ROOT / "config" / "dishcloth_race2_v22_boost_feedback_latest.json"),
        ]
    else:
        wave_specs = [
            ("Wave1_V2.0", ROOT / "config" / "dishcloth_v2_boost_test.json", ROOT / "config" / "dishcloth_v2_boost_feedback_latest.json"),
            ("Wave2_V2.3", ROOT / "config" / "dishcloth_link1_v23_boost_test.json", ROOT / "config" / "dishcloth_link1_v23_boost_feedback_latest.json"),
            ("Wave3_V2.4", ROOT / "config" / "dishcloth_link1_v24_boost_test.json", ROOT / "config" / "dishcloth_link1_v24_boost_feedback_latest.json"),
            ("Wave4_V2.5", ROOT / "config" / "dishcloth_link1_v25_boost_test.json", ROOT / "config" / "dishcloth_link1_v25_boost_feedback_latest.json"),
        ]

    if not skip_fetch and (WF_DIR / "wf19_v2_boost_feedback.py").exists():
        for _wlabel, test_cfg, _fb_p in wave_specs:
            if test_cfg.exists():
                subprocess.run([sys.executable, "-u", str(WF_DIR / "wf19_v2_boost_feedback.py"), "--test-cfg", str(test_cfg)], check=False)

    # Also refresh Phase-3 Auditor Calibrator
    if (ENGINE_DIR / "07c_auditor_calibrator.py").exists():
        subprocess.run([sys.executable, "-u", str(ENGINE_DIR / "07c_auditor_calibrator.py"), "--no-vlm"], check=False)

    evals: list[dict] = []
    winners: list[dict] = []
    losers: list[dict] = []
    seen_ids: set[str] = set()
    for wlabel, _test_cfg, fb_path in wave_specs:
        fb = _load_json(fb_path, {})
        rows = fb.get("videos") or fb.get("rows") or []
        for r in rows:
            iid = str(r.get("item_id") or "")
            if iid and iid in seen_ids:
                continue
            if iid:
                seen_ids.add(iid)
            verdict, action_zh = _classify_video(r)
            item = {
                "wave": wlabel,
                "slot_id": r.get("slot_id") or r.get("archetype") or "",
                "archetype": r.get("archetype") or "",
                "file": r.get("file") or "",
                "item_id": iid,
                "spend_vnd": float(r.get("cost_vnd") or r.get("spend_vnd") or 0),
                "impressions": int(r.get("impressions") or 0),
                "play_2s_pct": float(r.get("play_2s_pct") or 0),
                "play_6s_pct": float(r.get("play_6s_pct") or 0),
                "ctr_pct": float(r.get("ctr_pct") or 0),
                "cvr_pct": float(r.get("cvr_pct") or 0),
                "orders": int(r.get("orders") or 0),
                "gmv_vnd": float(r.get("gmv_vnd") or 0),
                "roi": float(r.get("roi") or 0),
                "verdict": verdict,
                "action_zh": action_zh,
            }
            evals.append(item)
            if verdict == "SCALE":
                winners.append(item)
            elif verdict == "KILL":
                losers.append(item)
            print(
                f"  [{wlabel:10s}][{verdict:7s}] {item['slot_id']:24s} | spend={item['spend_vnd']:7,.0f}₫ | "
                f"impr={item['impressions']:5d} | 2s={item['play_2s_pct']:5.1f}% | ord={item['orders']:2d} | ROI={item['roi']:.2f}",
                flush=True,
            )

    st = _load_state()
    sdata = st["skus"].setdefault(sku, {})
    sdata["live_evaluations"] = evals
    sdata["last_evaluated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    sdata["stage"] = "READY_FOR_FISSION" if winners else ("NEEDS_ITERATION" if losers and not winners else "RACE_WARMING")
    sdata["winners_ready_for_fission"] = [w["slot_id"] for w in winners]
    sdata["losers_to_pause"] = [l["slot_id"] for l in losers]
    st["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save_json(STATE_PATH, st)
    _write_status_markdown(st)
    return {"ok": True, "sku": sku, "winners": winners, "losers": losers, "total_tracked": len(evals)}


# ---------------------------------------------------------------------------
# Stage 3: FISSION (1:5 to 1:10 surgical micro-variants of a winning mother!)
# ---------------------------------------------------------------------------
def run_fission(
    sku: str,
    mother_slot: str,
    variants: int = 5,
    target_account: str = "",
    auto_upload: bool = False,
    dry_run: bool = False,
) -> dict:
    variants = max(1, min(10, int(variants)))  # Hard cap <= 10 per fission wave
    sku_dir = ROOT / "products" / sku
    if not sku_dir.exists():
        raise FileNotFoundError(f"SKU directory not found: {sku_dir}")

    wf17 = _load_module("wf17_fission", WF_DIR / "wf17_hook_elite_studio.py")
    sku_packs = _load_module("wf17_packs_fission", WF_DIR / "wf17_sku_packs.py")
    vvb = _load_module("vvb_fission", ENGINE_DIR / "vn_voice_bank.py")
    cdl = _load_module("cdl_fission", ENGINE_DIR / "caption_dedup_ledger.py")
    aud = _load_module("aud_fission", ENGINE_DIR / "07b_funnel_director_auditor.py")

    canon_sku, extra_hooks, promo_spec = sku_packs.resolve_sku_pack(sku_dir.name)
    active_hooks = extra_hooks if extra_hooks else wf17.HOOK_ARCHETYPES
    spec = next((s for s in active_hooks if s["id"] == mother_slot or s["archetype"] == mother_slot), None)
    if not spec:
        raise ValueError(f"Mother slot '{mother_slot}' not found in SKU={canon_sku} hooks ({[s['id'] for s in active_hooks]})")

    personas = (vvb.load_voice_bank().get("personas") or [])
    if not personas:
        raise RuntimeError("No personas in config/vn_voice_bank.json")

    print(
        f"=== [WF20 STAGE 3: 爆款母片 1:{variants} 手术级裂变] SKU={canon_sku} | 母片={spec['id']} ({spec['archetype']}) | dry_run={dry_run} ===",
        flush=True,
    )

    if dry_run:
        plan = []
        for vi in range(variants):
            p = personas[vi % len(personas)]
            plan.append({
                "variant_idx": vi + 1,
                "persona_id": p["id"],
                "persona_name_zh": p["name_zh"],
                "region": p["region"],
                "y_hook_top": 94 + (vi % 3) * 10,
                "slim_hook": (vi % 2 == 1),
                "zoom_strength": round(1.07 + (vi % 4) * 0.02, 2),
            })
            print(f"  [DRY-RUN 裂变方案 #{vi+1}] 音色={p['id']} ({p['name_zh']}) | zoom={plan[-1]['zoom_strength']} | slim={plan[-1]['slim_hook']}", flush=True)
        return {"ok": True, "dry_run": True, "sku": canon_sku, "mother_slot": spec["id"], "plan": plan}

    shot_bank = sku_dir / "shot_bank"
    identity_png = sku_dir / "product_identity.png"
    out_dir = sku_dir / ("elite_race2" if canon_sku == "dishcloth_zero_vn" else "elite_v2")
    sb_dir = out_dir / "storyboards"
    out_dir.mkdir(parents=True, exist_ok=True)
    sb_dir.mkdir(parents=True, exist_ok=True)

    bank = wf17.scan_clean_shot_bank(shot_bank)
    # Try locking proven mother body clips (beats 2..5) from latest manifest
    manifest = _load_json(out_dir / "elite_manifest.json", {})
    mother_rec = next((r for r in (manifest.get("approved") or []) if r.get("id") == spec["id"]), None)
    all_clips_by_name = {c["name"]: c for cl in bank.values() for c in cl}
    locked_body: list[dict] | None = None
    if mother_rec and len(mother_rec.get("clips") or []) >= 5:
        body_c = [all_clips_by_name.get(nm) for nm in mother_rec["clips"][1:5]]
        if all(body_c):
            locked_body = body_c  # type: ignore[assignment]
            print(f"  [LOCKED BODY] 已锁定爆款母片中后段 4 镜头，专攻前 0-2s 钩子 + 6越语人声 + 差异化构图裂变！", flush=True)

    approved_children: list[dict] = []
    approved_dhashes: list[int] = []
    used_personas: list[str] = []
    global_blacklist: set[str] = set()

    for vi in range(variants):
        p = personas[vi % len(personas)]
        child_spec = dict(spec)
        child_spec["id"] = f"{spec['id']}_F{vi+1:02d}"
        child_spec["persona_id"] = p["id"]
        rng = random.Random(int(time.time()) + vi * 7919)
        y_top = 92 + (vi % 3) * 10
        slim = (vi % 2 == 1)
        zoom = round(1.07 + (vi % 4) * 0.02, 2)
        slot_bl: set[str] = set()
        print(f"\n--- [FISSION {vi+1}/{variants}] {child_spec['id']} | 音色={p['id']} ({p['name_zh']}) ---", flush=True)

        for r_idx in range(1, 3):
            ts_tag = time.strftime("%Y%m%d_%H%M%S")
            out_mp4 = out_dir / f"fission_{child_spec['id'].lower()}_r{r_idx}_{ts_tag}.mp4"
            sb_jpg = sb_dir / f"sb_fission_{child_spec['id'].lower()}_r{r_idx}.jpg"
            clips = wf17.select_clips_for_variant(
                child_spec, bank, global_blacklist | slot_bl, approved_dhashes, round_idx=r_idx, rng=rng,
                locked_body_clips=locked_body if r_idx == 1 else None,
            )
            meta = wf17.render_elite_video(
                child_spec, clips, identity_png, out_mp4,
                round_idx=r_idx, y_hook_top=y_top, slim_hook=slim, zoom_strength=zoom,
                seed=900 + vi * 53 + r_idx * 11, promo_spec=promo_spec, bank=bank,
                ugc_native=True, voice_engine="ugc", persona_id=p["id"], sku_name=canon_sku,
            )
            cap_obj = cdl.generate_unique_bilingual_caption(canon_sku, spec["archetype"], out_mp4.name, seed=500 + vi * 37 + r_idx, reserve=False)
            beats_bi = [
                {"beat": bi + 1, "vi": txt_vi, "zh": (spec.get("beats_zh") or [""] * 5)[bi]}
                for bi, (_sl, txt_vi) in enumerate(spec["beats"])
            ]
            v2_meta = {
                "archetype": spec["archetype"],
                "psychology_engine": spec.get("psychology_engine", ""),
                "hook_vi": f"{spec['hook_line1']} | {spec['hook_line2']}",
                "hook_zh": spec.get("hook_zh", ""),
                "caption_vi": cap_obj["caption_vi"],
                "caption_zh": cap_obj["caption_zh"],
                "script_vi": " ".join(x["vi"] for x in beats_bi),
                "beats_bilingual": beats_bi,
                "clips": meta["clips"],
                "rounds_used": r_idx,
            }
            v2_res = aud.audit_video_v2(
                out_mp4, sku=canon_sku, identity_png=identity_png, storyboard_jpg=sb_jpg,
                meta=v2_meta, approved_dhashes=approved_dhashes, check_caption_dedup=True, save_to_lab=False,
            )
            print(f"  [F{vi+1} R{r_idx}] Grade={v2_res['grade']} ({v2_res['total_score']}分) | {v2_res['summary_zh']}", flush=True)
            if v2_res["s_pass"]:
                cdl.reserve_caption(canon_sku, out_mp4.name, cap_obj["caption_vi"], cap_obj["caption_zh"], archetype=spec["archetype"])
                aud.upsert_lab_record(v2_res)
                rec = {
                    "id": child_spec["id"],
                    "mother_slot": spec["id"],
                    "archetype": spec["archetype"],
                    "psychology_engine": spec.get("psychology_engine", ""),
                    "caption_vi": cap_obj["caption_vi"],
                    "caption_zh": cap_obj["caption_zh"],
                    "file": out_mp4.name,
                    "path": str(out_mp4),
                    "storyboard": str(sb_jpg),
                    "duration": meta["total_dur"],
                    "clips": meta["clips"],
                    "voice_meta": meta.get("voice_meta") or {},
                    "render_mode": "ugc_native_v2_2_fission",
                    "target_account": target_account,
                    "rounds_used": r_idx,
                    "grade": v2_res["grade"],
                    "total_score": v2_res["total_score"],
                }
                approved_children.append(rec)
                used_personas.append(p["id"])
                dh = (v2_res.get("l1_objective") or {}).get("dhash")
                if dh is not None:
                    approved_dhashes.append(dh)
                break
            out_mp4.unlink(missing_ok=True)
            slot_bl.add(clips[0]["name"])
            zoom = min(1.13, zoom + 0.02)

    if approved_children:
        n_enq = wf17.enqueue_approved_videos(approved_children, canon_sku)
        print(f"[WF20 FISSION ENQUEUED] 新增 {n_enq} 条爆款 S级裂变片入队 ({canon_sku})！", flush=True)

    st = _load_state()
    st["fission_history"].append({
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sku": canon_sku,
        "mother_slot": spec["id"],
        "requested_variants": variants,
        "approved_count": len(approved_children),
        "personas_used": sorted(set(used_personas)),
        "files": [c["file"] for c in approved_children],
    })
    st["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save_json(STATE_PATH, st)
    _write_status_markdown(st)

    if auto_upload and approved_children:
        u_cmd = [
            sys.executable, "-u", str(WF_DIR / "wf5_auto_creative_uploader.py"),
            "--skus", canon_sku, "--max-per-sku", str(len(approved_children)), "--public-profile",
        ]
        if target_account.strip():
            u_cmd += ["--account", target_account.strip()]
        subprocess.run(u_cmd, check=False)

    return {"ok": True, "sku": canon_sku, "mother_slot": spec["id"], "approved": len(approved_children)}


def print_status() -> None:
    st = _load_state()
    _write_status_markdown(st)
    print(f"=== WF20 赛马→留优→裂变 状态总览 (WF4盲产池={'已停用✅' if not WF4_FLAG_PATH.exists() else '开启⚠️'}) ===", flush=True)
    for sku, sdata in (st.get("skus") or {}).items():
        print(f"  SKU={sku:24s} | stage={sdata.get('stage','IDLE'):18s} | mothers={len(sdata.get('race_mothers') or [])} | winners={sdata.get('winners_ready_for_fission') or []} | losers={sdata.get('losers_to_pause') or []}", flush=True)
    print(f"  历史裂变波次: {len(st.get('fission_history') or [])} | 状态板: {REPORT_MD_PATH}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="WF20: Fixed Race -> Select -> Fission Native-UGC Video Pipeline")
    ap.add_argument("--mode", choices=["race", "evaluate", "fission", "status"], default="status")
    ap.add_argument("--sku", default="dishcloth_zero_vn", help="Target SKU folder name")
    ap.add_argument("--count", type=int, default=4, help="Race mother videos count (1-6, default 4)")
    ap.add_argument("--slots", default="", help="Optional comma-separated slot IDs for --mode race")
    ap.add_argument("--mother-slot", default="", help="Winning mother slot ID for --mode fission (e.g. H03_NONSTICK_TEST_A)")
    ap.add_argument("--variants", type=int, default=5, help="Fission variant count (1-10, default 5)")
    ap.add_argument("--account", default="", help="Target TikTok channel account alias (from config/channel_accounts.json)")
    ap.add_argument("--upload", action="store_true", help="Auto-run WF5 --public-profile after producing videos")
    ap.add_argument("--skip-fetch", action="store_true", help="In evaluate mode, use latest cached WF19 feedback JSON without launching browser")
    ap.add_argument("--dry-run", action="store_true", help="Preview fission plan without rendering")
    args = ap.parse_args()

    if args.mode == "race":
        run_race(args.sku, count=args.count, only_slots=args.slots, target_account=args.account, auto_upload=args.upload)
    elif args.mode == "evaluate":
        run_evaluate(args.sku, skip_fetch=args.skip_fetch)
    elif args.mode == "fission":
        if not args.mother_slot:
            ap.error("--mother-slot is required for --mode fission")
        run_fission(args.sku, args.mother_slot, variants=args.variants, target_account=args.account, auto_upload=args.upload, dry_run=args.dry_run)
    else:
        print_status()


if __name__ == "__main__":
    main()
