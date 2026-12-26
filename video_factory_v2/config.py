"""
Video Factory V2 — Central Configuration & Constants.
Completely isolated from legacy workflows/ and engine/ scripts.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import imageio_ffmpeg

PROJECT_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = PROJECT_DIR.parent
VAULT_ROOT = Path(r"E:\TK_Video_Factory_V2")

DIR_TRUTH = VAULT_ROOT / "00_sku_truth"
DIR_INBOX = VAULT_ROOT / "01_raw_inbox"
DIR_VERIFIED = VAULT_ROOT / "02_verified_raw"
DIR_SHOTS = VAULT_ROOT / "03_clean_shots"
DIR_PENDING = VAULT_ROOT / "04_pending_review"
DIR_APPROVED = VAULT_ROOT / "05_approved_ready"
DIR_REJECTED = VAULT_ROOT / "99_rejected"

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
FFPROBE = shutil.which("ffprobe") or ""

# Output video standard (9:16 TikTok Shop VN HD)
OUT_W = 720
OUT_H = 1280
OUT_FPS = 30

# Hard TikTok Shop VN UI Safe-Zone bounds (pixels on 720x1280 canvas)
# Top 0..150px: TikTok Following/ForYou header & status bar
# Bottom 910..1280px (bottom 29%): Shop Product Card + Shop Name + Caption + Music bar
# Right 595..720px (right 17.4%): Avatar + Like/Comment/Bookmark/Share buttons
# Safe subtitle band: Y = 720..845px (56.2%..66.0% height), X = 56..576px
UI_SAFE_SUB_Y_TOP = 725
UI_SAFE_SUB_Y_BOT = 845
UI_SAFE_SUB_X_LEFT = 56
UI_SAFE_SUB_X_RIGHT = 580

# Anti-dedup hard cap per clean shot clip
MAX_USES_PER_SHOT = 3

# Gemini TTS config (reuses workspace gitignored config/ai_vision.json)
AI_VISION_CFG = WORKSPACE_ROOT / "config" / "ai_vision.json"
GEMINI_TTS_MODEL = "gemini-3.8-flash-lite-tts"
DEFAULT_PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or "http://127.0.0.1:7897"

# Windows Vietnamese-capable crisp fonts
FONT_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
]
FONT_REG_CANDIDATES = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
]


FONT_CJK_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


def pick_font(bold: bool = True) -> str:
    cands = FONT_BOLD_CANDIDATES if bold else FONT_REG_CANDIDATES
    for p in cands:
        if os.path.exists(p):
            return p
    return cands[0]


def pick_cjk_font() -> str:
    for p in FONT_CJK_CANDIDATES:
        if os.path.exists(p):
            return p
    return pick_font(True)


def ensure_vault_dirs(sku: str) -> dict[str, Path]:
    paths = {
        "truth": DIR_TRUTH / sku,
        "inbox": DIR_INBOX / sku,
        "verified": DIR_VERIFIED / sku,
        "shots": DIR_SHOTS / sku,
        "pending": DIR_PENDING / sku,
        "approved": DIR_APPROVED / sku,
        "rejected": DIR_REJECTED / sku,
    }
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths


def load_truth(sku: str) -> dict:
    p = DIR_TRUTH / sku / "truth.json"
    if not p.exists():
        raise FileNotFoundError(f"Step 0 gate failed: missing truth.json for {sku} at {p}")
    ref = DIR_TRUTH / sku / "ref.jpg"
    if not ref.exists():
        raise FileNotFoundError(f"Step 0 gate failed: missing ref.jpg for {sku} at {ref}")
    return json.loads(p.read_text(encoding="utf-8-sig"))


PIPELINE_RULES_PATH = PROJECT_DIR / "pipeline_rules_v1.json"


def load_pipeline_rules() -> dict:
    if not PIPELINE_RULES_PATH.exists():
        raise FileNotFoundError(f"Missing pipeline rules file: {PIPELINE_RULES_PATH}")
    return json.loads(PIPELINE_RULES_PATH.read_text(encoding="utf-8-sig"))


def get_gemini_api_key() -> str:
    cfg = json.loads(AI_VISION_CFG.read_text(encoding="utf-8"))
    key = str(cfg.get("api_key") or "").strip()
    if not key:
        raise RuntimeError(f"Missing api_key in {AI_VISION_CFG}")
    return key
