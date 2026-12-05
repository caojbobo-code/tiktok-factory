#!/usr/bin/env python3
"""TikTok Factory Web UI Server (zero external web-framework dependencies).

Features:
- Multi-SKU switcher & new-SKU creator (with white-bg product_identity.png upload)
- Paste cross-platform URLs & run 00_fetch_sources.py / 01_ingest_and_cut.py / 01b_filter_and_tag.py
- Live shot-bank slot counters + 1-click batch render (02_mix_and_render.py --count N)
- Live streaming log viewer, in-browser MP4 player, QC grid viewer, and ZIP download of all outputs
- Binds 0.0.0.0:8788 so another PC on the same LAN/Tailscale can open it directly
"""
from __future__ import annotations

import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import mimetypes
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, urlparse
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
ENGINE_DIR = ROOT / "engine"
WEB_DIR = ROOT / "web"

TASK_LOCK = threading.Lock()
TASK_STATE = {
    "running": False,
    "label": "",
    "logs": [],
    "exit_code": None,
    "started_at": None,
}


def run_background_cmd(label: str, cmd: list[str]):
    with TASK_LOCK:
        if TASK_STATE["running"]:
            return False, "已有任务正在运行，请稍候完成。"
        TASK_STATE["running"] = True
        TASK_STATE["label"] = label
        TASK_STATE["logs"] = [f"[{time.strftime('%H:%M:%S')}] 启动任务: {label}", f"$ {' '.join(cmd)}"]
        TASK_STATE["exit_code"] = None
        TASK_STATE["started_at"] = time.time()

    def worker():
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                with TASK_LOCK:
                    TASK_STATE["logs"].append(line.rstrip("\r\n"))
                    if len(TASK_STATE["logs"]) > 400:
                        TASK_STATE["logs"] = TASK_STATE["logs"][-400:]
            rc = proc.wait()
            with TASK_LOCK:
                TASK_STATE["exit_code"] = rc
                TASK_STATE["logs"].append(f"[{time.strftime('%H:%M:%S')}] 任务结束 (exit={rc})")
                TASK_STATE["running"] = False
        except Exception as exc:
            with TASK_LOCK:
                TASK_STATE["exit_code"] = -1
                TASK_STATE["logs"].append(f"[ERROR] {exc}")
                TASK_STATE["running"] = False

    threading.Thread(target=worker, daemon=True).start()
    return True, "started"


def list_skus() -> list[dict]:
    out = []
    if not PRODUCTS_DIR.exists():
        return out
    for p in sorted(PRODUCTS_DIR.iterdir()):
        prof_path = p / "product_profile.json"
        if p.is_dir() and prof_path.exists():
            try:
                prof = json.loads(prof_path.read_text(encoding="utf-8"))
            except Exception:
                prof = {"sku_id": p.name}
            out.append({
                "sku_id": p.name,
                "name_zh": prof.get("product_name_zh", p.name),
                "name_vi": prof.get("product_name_vi", ""),
                "prices_vnd": prof.get("prices_vnd", {}),
                "target_color_hex": prof.get("target_color_hex", "#A993E6"),
            })
    return out


def get_sku_status(sku_id: str) -> dict:
    sku_dir = PRODUCTS_DIR / sku_id
    if not sku_dir.exists():
        raise FileNotFoundError(sku_id)
    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    sb = sku_dir / "shot_bank"
    slots = {}
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot", "untagged", "_rejected"):
        sd = sb / s
        slots[s] = len(list(sd.glob("*.mp4"))) if sd.exists() else 0

    out_dir = sku_dir / "output"
    outputs = []
    if out_dir.exists():
        for mp4 in sorted(out_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
            # Match qc_ file if present
            stem_parts = mp4.stem.split("_vn_")
            qc_name = None
            for cand in out_dir.glob("qc_*.jpg"):
                if mp4.stem.startswith(cand.stem.replace("qc_", "")):
                    qc_name = cand.name
                    break
            outputs.append({
                "name": mp4.name,
                "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
                "qc": qc_name,
            })

    urls_file = sku_dir / "raw_videos/urls.txt"
    urls_text = urls_file.read_text(encoding="utf-8") if urls_file.exists() else ""
    raw_count = len(list((sku_dir / "raw_videos").glob("*.mp4"))) if (sku_dir / "raw_videos").exists() else 0

    anti_dup = {}
    fw_info = {"total": 0, "cloned": 0, "names": []}
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("mix_diag", str(ENGINE_DIR / "02_mix_and_render.py"))
        mix_mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mix_mod)
        ledger = mix_mod.load_ledger(sb)
        anti_dup = mix_mod.compute_capacity_diagnostic(sb, ledger)

        fspec = importlib.util.spec_from_file_location("fw_l", str(ENGINE_DIR / "frameworks_library.py"))
        fw_l = importlib.util.module_from_spec(fspec)
        assert fspec and fspec.loader
        fspec.loader.exec_module(fw_l)
        all_fws = fw_l.load_all_frameworks(sku_dir, prof)
        cloned_cnt = sum(1 for x in all_fws if str(x.get("id", "")).startswith("ai_cloned_"))
        fw_info = {
            "total": len(all_fws),
            "cloned": cloned_cnt,
            "names": [x.get("archetype", x.get("id")) for x in all_fws],
        }
    except Exception as exc:
        anti_dup = {"status": "UNKNOWN", "advice": str(exc)}

    return {
        "sku_id": sku_id,
        "profile": prof,
        "slots": slots,
        "raw_count": raw_count,
        "outputs": outputs,
        "urls_text": urls_text,
        "has_identity": (sku_dir / "product_identity.png").exists(),
        "anti_dup": anti_dup,
        "frameworks": fw_info,
    }


class FactoryHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # Keep console clean

    def _send_json(self, obj, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _serve_file(self, fpath: Path, download: bool = False):
        if not fpath.exists() or not fpath.is_file():
            self.send_error(404, "File not found")
            return
        mime, _ = mimetypes.guess_type(str(fpath))
        data = fpath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{fpath.name}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._serve_file(WEB_DIR / "index.html")
            return
        if path == "/api/skus":
            self._send_json({"skus": list_skus()})
            return
        if path == "/api/vision_config":
            import importlib.util
            spec = importlib.util.spec_from_file_location("ai_s", str(ENGINE_DIR / "01d_ai_smart_slicer.py"))
            ai_s = importlib.util.module_from_spec(spec)
            assert spec and spec.loader
            spec.loader.exec_module(ai_s)
            cfg = ai_s.load_vision_config()
            key = cfg.get("api_key", "")
            masked = (key[:6] + "..." + key[-4:]) if len(key) > 12 else ("已配置" if key else "")
            self._send_json({"config": {**cfg, "api_key": "", "has_key": bool(key), "masked_key": masked}, "presets": ai_s.PROVIDER_PRESETS})
            return
        if path == "/api/sku":
            sku_id = (qs.get("id") or [""])[0]
            try:
                self._send_json(get_sku_status(sku_id))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 404)
            return
        if path == "/api/task":
            with TASK_LOCK:
                self._send_json(dict(TASK_STATE))
            return
        if path == "/api/media":
            sku_id = (qs.get("sku") or [""])[0]
            kind = (qs.get("kind") or ["output"])[0]
            name = unquote((qs.get("name") or [""])[0])
            dl = (qs.get("dl") or ["0"])[0] == "1"
            base = PRODUCTS_DIR / sku_id
            if kind == "identity":
                target = base / "product_identity.png"
            elif kind == "output":
                target = base / "output" / Path(name).name
            else:
                self.send_error(400, "Bad kind")
                return
            self._serve_file(target, download=dl)
            return
        if path == "/api/download_zip":
            sku_id = (qs.get("sku") or [""])[0]
            out_dir = PRODUCTS_DIR / sku_id / "output"
            if not out_dir.exists():
                self.send_error(404, "No outputs")
                return
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for mp4 in sorted(out_dir.glob("*.mp4")):
                    zf.write(mp4, mp4.name)
            data = buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{sku_id}_outputs.zip"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        if path == "/api/sku/create":
            sku_id = "".join(c for c in body.get("sku_id", "").strip() if c.isalnum() or c in ("_", "-"))
            if not sku_id:
                self._send_json({"error": "SKU ID 只能包含字母、数字、下划线"}, 400)
                return
            dst = PRODUCTS_DIR / sku_id
            if dst.exists():
                self._send_json({"error": f"SKU {sku_id} 已存在"}, 400)
                return
            # Clone template profile from eyebrow_razor_vn if present
            tpl_prof = PRODUCTS_DIR / "eyebrow_razor_vn/product_profile.json"
            prof = json.loads(tpl_prof.read_text(encoding="utf-8")) if tpl_prof.exists() else {}
            prof["sku_id"] = sku_id
            prof["product_name_zh"] = body.get("name_zh", sku_id)
            prof["product_name_vi"] = body.get("name_vi", sku_id)
            prof["target_color_hex"] = body.get("target_color_hex", "#A993E6")
            p1 = body.get("price_1", "17.000₫")
            p2 = body.get("price_2", "32.000₫")
            prof["prices_vnd"] = {"1": p1, "2": p2}
            prof["packshot_headline"] = body.get("packshot_headline", prof["product_name_vi"].upper()[:28])
            prof["packshot_price_badge"] = f"1 CÂY {p1}  •  COMBO 2 CÂY {p2}"

            for sub in ("raw_videos", "shot_bank/01_hook_pain", "shot_bank/02_action_demo", "shot_bank/03_proof_result", "shot_bank/04_product_closeup", "shot_bank/05_ending_packshot", "output"):
                (dst / sub).mkdir(parents=True, exist_ok=True)
            (dst / "product_profile.json").write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
            (dst / "raw_videos/urls.txt").write_text("# 每行贴一条 TikTok / 抖音 / YouTube 链接\n", encoding="utf-8")
            img_b64 = body.get("identity_b64", "")
            if img_b64:
                if "," in img_b64:
                    img_b64 = img_b64.split(",", 1)[1]
                (dst / "product_identity.png").write_bytes(base64.b64decode(img_b64))
            self._send_json({"ok": True, "sku_id": sku_id})
            return

        if path == "/api/sku/save_urls":
            sku_id = body.get("sku_id", "")
            urls_text = body.get("urls_text", "")
            u_path = PRODUCTS_DIR / sku_id / "raw_videos/urls.txt"
            u_path.parent.mkdir(parents=True, exist_ok=True)
            u_path.write_text(urls_text, encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/sku/import_fastmoss":
            sku_id = body.get("sku_id", "")
            filename = Path(body.get("filename", "fastmoss.csv")).name
            file_b64 = body.get("file_b64", "")
            exclude_vn = bool(body.get("exclude_vn", True))
            max_per_creator = max(1, min(10, int(body.get("max_per_creator", 1))))
            limit = max(1, min(500, int(body.get("limit", 150))))
            if not file_b64:
                self._send_json({"error": "请先选择 FastMoss 导出的 .csv / .xlsx / .txt 文件"}, 400)
                return
            if "," in file_b64:
                file_b64 = file_b64.split(",", 1)[1]
            sku_dir = PRODUCTS_DIR / sku_id
            tmp_file = sku_dir / "raw_videos" / f"_import_{filename}"
            tmp_file.parent.mkdir(parents=True, exist_ok=True)
            tmp_file.write_bytes(base64.b64decode(file_b64))
            try:
                sys.path.insert(0, str(ENGINE_DIR))
                import importlib.util
                spec = importlib.util.spec_from_file_location("fm", str(ENGINE_DIR / "00_import_fastmoss.py"))
                fm = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(fm)
                summary = fm.import_into_sku(tmp_file, sku_dir, exclude_vn=exclude_vn, max_per_creator=max_per_creator, limit=limit)
            finally:
                tmp_file.unlink(missing_ok=True)
            self._send_json({"ok": True, "summary": summary})
            return

        if path == "/api/vision_config/save":
            cfg_path = ROOT / "config/ai_vision.json"
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            old = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
            new_key = body.get("api_key", "").strip()
            saved = {
                "provider": body.get("provider", "dashscope"),
                "base_url": body.get("base_url", "").strip(),
                "model": body.get("model", "").strip(),
                "api_key": new_key if new_key else old.get("api_key", ""),
            }
            cfg_path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/vision_config/test":
            import importlib.util
            spec = importlib.util.spec_from_file_location("ai_t", str(ENGINE_DIR / "01d_ai_smart_slicer.py"))
            ai_t = importlib.util.module_from_spec(spec)
            assert spec and spec.loader
            spec.loader.exec_module(ai_t)
            try:
                res = ai_t.test_vision_connection()
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        if path == "/api/sku/save_prices":
            sku_id = body.get("sku_id", "")
            prof_path = PRODUCTS_DIR / sku_id / "product_profile.json"
            prof = json.loads(prof_path.read_text(encoding="utf-8"))
            p1, p2 = body.get("price_1", "17.000₫"), body.get("price_2", "32.000₫")
            prof["prices_vnd"] = {"1": p1, "2": p2}
            prof["packshot_price_badge"] = f"1 CÂY {p1}  •  COMBO 2 CÂY {p2}"
            prof_path.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/run":
            sku_id = body.get("sku_id", "")
            action = body.get("action", "")
            sku_dir = str(PRODUCTS_DIR / sku_id)
            py = sys.executable

            if action == "fetch_urls":
                cmd = [py, str(ENGINE_DIR / "00_fetch_sources.py"), "--sku-dir", sku_dir, "--max-total", "0", "--auto-ingest"]
                ok, msg = run_background_cmd(f"下载 urls.txt 并自动拆镜 ({sku_id})", cmd)
            elif action == "ingest":
                cmd = [py, str(ENGINE_DIR / "01_ingest_and_cut.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"拆镜 + 更新越南语尾帧 ({sku_id})", cmd)
            elif action == "filter":
                cmd = [py, str(ENGINE_DIR / "01b_filter_and_tag.py"), "--sku-dir", sku_dir, "--local-only"]
                ok, msg = run_background_cmd(f"黑边/静帧自动过筛 ({sku_id})", cmd)
            elif action == "ai_slice":
                cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"AI 视觉大脑智能看片拆镜 + 自动改色入库 ({sku_id})", cmd)
            elif action == "ai_slice_and_render":
                count = max(1, min(500, int(body.get("count", 10))))
                cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir, "--auto-render", str(count)]
                ok, msg = run_background_cmd(f"AI 智能看片拆镜 -> 6维防重出片 {count} 条 ({sku_id})", cmd)
            elif action == "render":
                count = max(1, min(500, int(body.get("count", 5))))
                cmd = [py, str(ENGINE_DIR / "02_mix_and_render.py"), "--sku-dir", sku_dir, "--count", str(count)]
                ok, msg = run_background_cmd(f"6维防重批量生成 {count} 条投流片 ({sku_id})", cmd)
            elif action == "autopilot":
                count = max(1, min(500, int(body.get("count", 20))))
                max_dl = max(0, min(200, int(body.get("max_downloads", 20))))
                cmd = [py, str(ENGINE_DIR / "03_local_autopilot.py"), "--sku", sku_id, "--max-downloads", str(max_dl), "--render-count", str(count)]
                ok, msg = run_background_cmd(f"零Token全自动流水线 (增量下载{max_dl}+质检+出片{count}条: {sku_id})", cmd)
            elif action == "git_sync":
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "sync_to_git.ps1")]
                ok, msg = run_background_cmd("一键同步最新配置与代码到 GitHub", cmd)
            else:
                self._send_json({"error": f"Unknown action: {action}"}, 400)
                return

            self._send_json({"ok": ok, "message": msg}, 200 if ok else 409)
            return

        self.send_error(404, "Not found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8788)
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), FactoryHandler)
    print(f"TikTok Factory Web UI listening on http://127.0.0.1:{args.port} (LAN: http://<本机IP>:{args.port})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
