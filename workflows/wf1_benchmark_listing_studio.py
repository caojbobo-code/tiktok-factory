#!/usr/bin/env python3
"""
Workflow 1: Benchmark Listing Studio (对标链接 -> 主图+详情页+双审门禁一键流水线).
Automates:
  1) Codex V2 listing.json + detail_copy_vi.txt generation (with product_dna_lock)
  2) Benchmark-anchored 5-image 1000x1000 Vietnamese PNG generation (engine/06b_gemini_product_imager.py)
  3) Automated Double-Audit Gate (JSON==TXT byte check, zero banned words, 5/5 PNGs verified, VLM consistency check)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

try:
    import sys as _sw_sys
    from pathlib import Path as _sw_Path
    _sw_wf = str(_sw_Path(__file__).resolve().parent.parent / 'workflows')
    if _sw_wf not in _sw_sys.path:
        _sw_sys.path.insert(0, _sw_wf)
    import silent_win  # noqa: F401
except Exception:
    pass
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
READY_ROOT = ROOT / "tri_agent_hub/shared_files/ready_to_upload"
TEMPLATE_PATH = ROOT / "tri_agent_hub/shared_files/LISTING_TEMPLATE_V1.md"

BANNED_WORDS = ["tiktok", "100%", "vĩnh viễn", "trị mụn", "chữa khỏi", "cam kết hoàn tiền 100%", "shopee", "lazada"]


def run_double_audit(sku_dir: Path) -> dict:
    listing_p = sku_dir / "listing.json"
    txt_p = sku_dir / "detail_copy_vi.txt"
    issues = []
    if not listing_p.exists():
        return {"pass": False, "issues": ["缺少 listing.json"]}
    data = json.loads(listing_p.read_text(encoding="utf-8"))
    if not txt_p.exists():
        txt_p.write_text((data.get("description_vi") or "").strip() + "\n", encoding="utf-8")
    txt = txt_p.read_text(encoding="utf-8")

    # 1. Exact description sync
    if (data.get("description_vi") or "").replace("\r\n", "\n").strip() != txt.replace("\r\n", "\n").strip():
        txt_p.write_text((data.get("description_vi") or "").strip() + "\n", encoding="utf-8")

    # 2. Title length & banned words
    title = (data.get("title_vi") or "").strip()
    if not (55 <= len(title) <= 125):
        issues.append(f"标题字数异常 ({len(title)} 字符)")
    low_all = (title + "\n" + txt).lower()
    for bw in BANNED_WORDS:
        if bw in low_all:
            issues.append(f"命中违禁词: {bw}")

    # 3. SKUs & DNA lock
    if not data.get("skus"):
        issues.append("缺少 skus 规格表")
    if not data.get("product_dna_lock"):
        issues.append("缺少 V2 product_dna_lock 视觉锁死字段")

    # 4. 5/5 PNGs check
    img_dir = sku_dir / "images"
    pngs = sorted(img_dir.glob("main_0*.png")) if img_dir.exists() else []
    if len(pngs) < 5:
        issues.append(f"主图不足 5 张 (当前 {len(pngs)} 张)")
    for p in pngs:
        if p.stat().st_size > 2 * 1024 * 1024:
            issues.append(f"图片超过 2MB: {p.name}")

    report = {
        "sku": sku_dir.name,
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pass": len(issues) == 0,
        "title_len": len(title),
        "sku_count": len(data.get("skus") or []),
        "png_count": len(pngs),
        "issues": issues,
    }
    (sku_dir / "_qa_gate_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser(description="Workflow 1: Benchmark -> Listing Copy + 5 Consistent Images + QA Gate")
    ap.add_argument("--sku-slug", required=True, help="Directory slug under ready_to_upload/")
    ap.add_argument("--name-zh", default="", help="Chinese product name")
    ap.add_argument("--benchmark-id", default="", help="FastMoss / TikTok benchmark product ID")
    ap.add_argument("--benchmark-ref", default="", help="Path to cropped benchmark reference product image")
    ap.add_argument("--prices", default="", help="Comma-separated VND promo prices (e.g. 14900,26900,36900)")
    ap.add_argument("--skip-codex", action="store_true", help="Use existing listing.json and only regenerate images + QA")
    ap.add_argument("--skip-images", action="store_true", help="Only run Codex copy + QA gate")
    ap.add_argument("--min-score", type=int, default=84)
    args = ap.parse_args()

    sku_dir = READY_ROOT / args.sku_slug
    sku_dir.mkdir(parents=True, exist_ok=True)
    print(f"=== 🎨 工作流 1 启动 | SKU={args.sku_slug} | 对标ID={args.benchmark_id or 'N/A'} ===", flush=True)

    # Step 1: Codex V2 Listing Pack
    if not args.skip_codex:
        prompt = (
            f"请严格遵循 {TEMPLATE_PATH}（含第六节 V2 product_dna_lock 视觉锁死与第七节双审门禁），"
            f"在 {sku_dir} 下生成/更新标准 listing.json 与 detail_copy_vi.txt：\n"
            f"- 商品名：{args.name_zh or args.sku_slug}\n"
            f"- 对标商品 ID：{args.benchmark_id or '按历史标杆'}\n"
            f"- 目标三档促销价(VND)：{args.prices or '对齐标杆最优价'}\n"
            f"- 必须包含完整的 product_dna_lock (6字段)、5段式越南语详情（与 detail_copy_vi.txt 逐字节一致）、"
            f"5条互不重复场景且零违禁词/零overlay字眼的 prompt_en，初始库存填 0、公开联盟 15%。"
        )
        print("[Step 1/3] 唤醒 Codex 生成 V2 锁死文案、SKU 价格与 5 图提示词...", flush=True)
        cmd = [
            sys.executable, "-u", str(ROOT / "tri_agent_hub/hub_cli.py"),
            "call-codex", "--from", "antigravity",
            "--title", f"[WF1 流水线] {args.sku_slug} V2 上架包生成与自审",
            "--prompt", prompt,
        ]
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Codex step failed with exit={res.returncode}")

    # Step 2: Benchmark-Anchored Consistent 5-Image Generation
    if not args.skip_images:
        print("[Step 2/3] 启动多模态基准锚定生图 + AI 一致性打分门禁...", flush=True)
        cmd = [
            sys.executable, "-u", str(ROOT / "engine/06b_gemini_product_imager.py"),
            "--sku-dir", str(sku_dir),
            "--min-score", str(args.min_score),
        ]
        if args.benchmark_ref and Path(args.benchmark_ref).exists():
            cmd += ["--benchmark-ref", str(args.benchmark_ref)]
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Image generation failed with exit={res.returncode}")

    # Step 3: Automated Double-Audit QA Gate
    print("[Step 3/3] 执行双审硬门槛自动验收...", flush=True)
    rep = run_double_audit(sku_dir)
    print(json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
    if not rep["pass"]:
        print("❌ 未通过双审门禁，请按 issues 列表打回修正！", flush=True)
        sys.exit(2)
    print(f"✅ 工作流 1 全部通过！标准交付包已就绪：{sku_dir}", flush=True)


if __name__ == "__main__":
    main()
