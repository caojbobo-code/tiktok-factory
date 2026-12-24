"""Package lazy_ledger_app (code + current SQLite ledger + vouchers + Gemini config) into a single VPS tarball."""
from __future__ import annotations

import json
import tarfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = APP_DIR.parent
OUT_TAR = APP_DIR / "data" / "lazy_ledger_vps_bundle.tar.gz"
LOCAL_VISION_CFG = ROOT_DIR / "config" / "ai_vision.json"
VPS_VISION_CFG = APP_DIR / "data" / "vision_config.json"

EXCLUDE_PARTS = {"__pycache__", ".venv", "_staged", "lazy_ledger_vps_bundle.tar.gz"}


def main() -> None:
    # Copy local Gemini vision config into data/vision_config.json (gitignored) so VPS works out-of-the-box
    if LOCAL_VISION_CFG.exists() and not VPS_VISION_CFG.exists():
        cfg = json.loads(LOCAL_VISION_CFG.read_text(encoding="utf-8"))
        slim = {
            "mode": "vlm",
            "provider": cfg.get("provider", "gemini"),
            "base_url": cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta"),
            "model": cfg.get("model", "gemini-3.5-flash-lite"),
            "api_key": cfg.get("api_key", ""),
        }
        VPS_VISION_CFG.parent.mkdir(parents=True, exist_ok=True)
        VPS_VISION_CFG.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")

    OUT_TAR.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with tarfile.open(OUT_TAR, "w:gz") as tf:
        for fp in sorted(APP_DIR.rglob("*")):
            if any(part in EXCLUDE_PARTS for part in fp.parts):
                continue
            if fp.suffix in (".pyc", ".pyo", ".log"):
                continue
            if fp.is_file():
                arcname = fp.relative_to(APP_DIR).as_posix()
                tf.add(fp, arcname=arcname)
                count += 1
    size_kb = OUT_TAR.stat().st_size / 1024.0
    print(f"Packed {count} files -> {OUT_TAR} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
