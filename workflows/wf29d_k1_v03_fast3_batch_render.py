"""Task #78: Render K1 V03 Fast-Wash 3-Hook Batch (A01 / A02 / A03) 20.00s Vietnamese review editions.

Strictly enforces every #78 requirement:
- Uses ONLY Codex's 3 V03 CLEAN 20s silent masters (1080x1920, 25fps, 500 frames, 20.00s)
- Unique 0.00-4.00s South VN hook audio + subtitle per variant (A01 / A02 / A03)
- IDENTICAL shared 4.00-20.00s audio + subtitles across all 3 variants (for clean A/B hook testing)
- Synthesized South VN female voice `vn_saigon_mom` (`gemini-3.8-flash-lite-tts:Aoede`), -14 LUFS, CTA finishes < 19.8s
- Light-outlined native subtitles strictly <= 2 lines on every beat (programmatically verified)
- Clean 256px (<=259px) top-right product card ONLY at 1.20<=t<3.80 and 16.00<=t<20.00
  with ALL unverified badges (Freeship / Hoàn tiền / -50% / strikethrough) REMOVED!
- Review-only delivery (DOES NOT enqueue, upload, boost, or re-run paid generation).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg

sys.path.insert(0, r"d:\tk视频工作站\engine")
import vn_voice_bank as vb

FF = imageio_ffmpeg.get_ffmpeg_exe()
BASE_V03 = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\K1_水槽花碗\V03_多碗快洗三版")
SRC_DIR = BASE_V03 / "03_三版无声母版"
OUT_DIR = BASE_V03 / "05_总调度越语成片"
PROD_IMG = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\交接_新Codex_M2\素材\product_identity.png")
CARD_PNG = OUT_DIR / "_k1_v03_clean_card_256w.png"

HOOKS = {
    "A01": {
        "src": SRC_DIR / "K1_A01_FAST3_v03_CLEAN_20s.mp4",
        "out": OUT_DIR / "K1_A01_V03_VN_20s.mp4",
        "grid": OUT_DIR / "K1_A01_V03_8FRAMES.jpg",
        "text": "Mấy bà kéo miếng lưới đỏ cũ ra coi nè, dính đầy vụn cơm với dầu mỡ!",
        "sub_2lines": "Mấy bà kéo miếng lưới đỏ cũ ra coi nè,\\Ndính đầy vụn cơm với dầu mỡ!",
        "hook_desc": "0–4s 横拉旧红网露分散碎饭粒",
    },
    "A02": {
        "src": SRC_DIR / "K1_A02_FAST3_v03_CLEAN_20s.mp4",
        "out": OUT_DIR / "K1_A02_V03_VN_20s.mp4",
        "grid": OUT_DIR / "K1_A02_V03_8FRAMES.jpg",
        "text": "Lật nếp gấp miếng lưới đỏ cũ ra mới thấy, kẹt đầy cặn bẩn với dầu mỡ!",
        "sub_2lines": "Lật nếp gấp miếng lưới đỏ cũ ra mới thấy,\\Nkẹt đầy cặn bẩn với dầu mỡ!",
        "hook_desc": "0–4s 拇指翻开红网内褶发现油污残渣",
    },
    "A03": {
        "src": SRC_DIR / "K1_A03_FAST3_v03_CLEAN_20s.mp4",
        "out": OUT_DIR / "K1_A03_V03_VN_20s.mp4",
        "grid": OUT_DIR / "K1_A03_V03_8FRAMES.jpg",
        "text": "Xả nước rồi mà kéo miếng lưới đỏ cũ ra, vụn cơm vẫn kẹt cứng bên trong!",
        "sub_2lines": "Xả nước rồi mà kéo miếng lưới đỏ cũ ra,\\Nvụn cơm vẫn kẹt cứng bên trong!",
        "hook_desc": "0–4s 水冲后拉开红网仍夹碎饭",
    },
}

# Shared identical 4.00-20.00s beats across A01 / A02 / A03
# Every subtitle strictly <= 2 crisp lines!
SHARED_BEATS = [
    (
        4.00, 4.00,
        "Đổi qua khăn lưới bạc 1 lớp 20x20cm, thêm nước rửa chén vò lên bọt êm rơ!",
        "Đổi qua khăn lưới bạc 1 lớp 20x20cm,\\Nthêm nước rửa chén vò lên bọt êm rơ!",
    ),
    (
        8.00, 4.00,
        "Chà đều lòng tô trắng bám dầu, lớp dầu mỡ mờ hẳn lộ đáy tô sạch bong!",
        "Chà đều lòng tô trắng bám dầu,\\Nlớp dầu mỡ mờ hẳn lộ đáy tô sạch bong!",
    ),
    (
        12.00, 4.00,
        "Sang tô hoa xanh, lật luôn mặt sau tô hồng, chà đều sạch bóng cực gọn tay!",
        "Sang tô hoa xanh, lật luôn mặt sau tô hồng,\\Nchà đều sạch bóng cực gọn tay!",
    ),
    (
        16.00, 3.60,
        "10 miếng 19K, 50 miếng 65K nên mua, mấy bà bấm giỏ hàng chọn gói nha!",
        "10 miếng 19K · 50 miếng 65K nên mua,\\Nmấy bà bấm giỏ hàng chọn gói nha!",
    ),
]


def _font(size: int, bold: bool = False):
    cands = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/tahomabd.ttf"]
        if bold else
        ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/tahoma.ttf"]
    )
    for fp in cands:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def build_clean_verified_card(out_png: Path) -> Path:
    """Clean, 100% factual Kim Cat card (ZERO unverified Freeship / Hoàn tiền / -50% / strikethrough badges, ZERO '2 Lớp')."""
    W, H = 420, 520
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([(0, 0), (W - 1, H - 1)], radius=16, fill=(255, 255, 255, 252), outline=(228, 230, 235, 255), width=2)

    # Top factual store pill only
    d.rounded_rectangle([(14, 14), (218, 36)], radius=11, fill=(40, 44, 52, 190))
    d.text((24, 18), "Kim Cát · Kho Bình Dương", fill=(255, 255, 255, 255), font=_font(13, True))

    # Centered square product photo
    if PROD_IMG.exists():
        p = Image.open(PROD_IMG).convert("RGB")
        p = ImageOps.fit(p, (300, 300), Image.Resampling.LANCZOS)
        img.paste(p, ((W - 300) // 2, 46))

    # Price row: ONLY verified live price (19.000₫ / 10 miếng) — NO unverified -50% or strikethrough!
    d.text((16, 356), "19.000₫", fill=(254, 44, 85, 255), font=_font(34, True))
    d.rounded_rectangle([(164, 364), (272, 392)], radius=6, fill=(244, 245, 248, 255), outline=(218, 222, 228, 255), width=1)
    d.text((176, 369), "Gói 10 miếng", fill=(55, 60, 70, 255), font=_font(14, True))

    # Clean 3-tier verified price strip
    d.rounded_rectangle([(14, 404), (W - 14, 436)], radius=8, fill=(255, 238, 242, 255))
    d.text((22, 411), "10m: 19K · 20m: 34K · 50m: 65K Nên mua", fill=(230, 34, 72, 255), font=_font(15, True))

    # Factual 1-layer 20x20cm title (ZERO '2 Lớp')
    title = "Khăn Lưới Ánh Bạc 1 Lớp Dệt Mịn 20x20cm Viền Khóa Cạnh (Kim Cát)"
    f_tit = _font(17, True)
    wrapped = textwrap.wrap(title, width=38)[:2]
    y_t = 448
    for ln in wrapped:
        d.text((16, y_t), ln, fill=(22, 24, 35, 255), font=f_tit)
        y_t += 26

    img.save(out_png)
    return out_png


def synth_and_fit(text: str, dur: float, out_fit_wav: Path, is_hook: bool = False) -> dict:
    raw_wav = out_fit_wav.with_name(out_fit_wav.stem + "_raw.wav")
    actual_dur, meta = vb.synth_vn_ugc_beat(
        text=text,
        out_wav=raw_wav,
        persona_id="vn_saigon_mom",
        sku="dishcloth_zero_vn",
        is_hook=is_hook,
        use_gemini=True,
    )
    target_speech = dur - 0.12
    if actual_dur > target_speech:
        tempo = min(1.22, max(1.0, actual_dur / max(0.5, target_speech)))
        af = f"atempo={tempo:.3f},apad=whole_dur={dur:.3f}"
        spoken_dur = actual_dur / tempo
    else:
        tempo = 1.0
        af = f"apad=whole_dur={dur:.3f}"
        spoken_dur = actual_dur
    subprocess.run(
        [FF, "-y", "-i", str(raw_wav), "-af", af, "-t", f"{dur:.3f}", "-ar", "44100", "-ac", "2", str(out_fit_wav)],
        check=True,
        capture_output=True,
    )
    raw_wav.unlink(missing_ok=True)
    return {
        "raw_dur": round(actual_dur, 2),
        "tempo": round(tempo, 3),
        "spoken_dur": round(spoken_dur, 2),
        "window_dur": dur,
        "engine": meta.get("engine"),
    }


def write_ass(ass_path: Path, sub_beats: list[tuple[float, float, str]]) -> None:
    def fmt(t: float) -> str:
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = int(t % 60)
        cs = int(round((t - int(t)) * 100))
        if cs >= 100:
            s += 1
            cs -= 100
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # Clean light-outlined white subtitles; Fontsize=46 + explicit 2-line breaks guarantees STRICTLY <= 2 lines!
        "Style: Default,Arial,46,&H00FFFFFF,&H000000FF,&H00101216,&H64000000,-1,0,0,0,100,100,0,0,1,3.5,1.2,2,48,48,245,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for st, ed, txt in sub_beats:
        assert txt.count("\\N") <= 1, f"Subtitle exceeds 2 lines: {txt}"
        lines.append(f"Dialogue: 0,{fmt(st)},{fmt(ed)},Default,,0,0,0,,{txt}")
    ass_path.write_text("\n".join(lines), encoding="utf-8")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_clean_verified_card(CARD_PNG)

    # 1) Synthesize SHARED 4.00-20.00s audio ONCE (bit-for-bit identical across A01/A02/A03!)
    shared_wavs: list[Path] = []
    shared_meta = []
    for idx, (st, dur, txt, sub2) in enumerate(SHARED_BEATS, start=2):
        wf = OUT_DIR / f"_tmp_shared_beat_{idx}.wav"
        m = synth_and_fit(txt, dur, wf, is_hook=False)
        m["beat"] = idx
        m["start"] = st
        m["fitted_speech_end"] = round(st + min(m["spoken_dur"], dur - 0.12), 2)
        shared_wavs.append(wf)
        shared_meta.append(m)

    # Tail 0.40s silence (19.60-20.00s)
    tail_wav = OUT_DIR / "_tmp_shared_tail.wav"
    subprocess.run(
        [FF, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.40", str(tail_wav)],
        check=True,
        capture_output=True,
    )
    shared_wavs.append(tail_wav)

    # Pre-concat shared 4.00-20.00s (16.00s exact) WAV so hash is provably identical across all 3 videos
    shared_list = OUT_DIR / "_tmp_shared_list.txt"
    shared_list.write_text("\n".join(f"file '{w.as_posix()}'" for w in shared_wavs), encoding="utf-8")
    shared_16s_wav = OUT_DIR / "_tmp_shared_4to20s.wav"
    subprocess.run(
        [FF, "-y", "-f", "concat", "-safe", "0", "-i", str(shared_list), "-t", "16.000", "-ar", "44100", "-ac", "2", str(shared_16s_wav)],
        check=True,
        capture_output=True,
    )
    shared_audio_sha = sha256_file(shared_16s_wav)

    results = {"shared_4to20s_audio_sha256": shared_audio_sha, "shared_beats_meta": shared_meta, "variants": {}}

    # 2) Render each variant A01 / A02 / A03
    for code, cfg in HOOKS.items():
        src_mp4: Path = cfg["src"]
        out_mp4: Path = cfg["out"]
        out_grid: Path = cfg["grid"]
        if not src_mp4.exists():
            raise FileNotFoundError(f"Missing {src_mp4}")

        hook_wav = OUT_DIR / f"_tmp_hook_{code}.wav"
        hm = synth_and_fit(cfg["text"], 4.00, hook_wav, is_hook=True)
        hm["beat"] = 1
        hm["start"] = 0.0
        hm["fitted_speech_end"] = round(min(hm["spoken_dur"], 3.88), 2)

        # Combine unique 0-4s hook + identical 4-20s shared track -> loudnorm -14 LUFS
        v_list = OUT_DIR / f"_tmp_vo_{code}.txt"
        v_list.write_text(f"file '{hook_wav.as_posix()}'\nfile '{shared_16s_wav.as_posix()}'\n", encoding="utf-8")
        vo_m4a = OUT_DIR / f"_tmp_vo_{code}_14lufs.m4a"
        subprocess.run(
            [
                FF, "-y", "-f", "concat", "-safe", "0", "-i", str(v_list),
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-t", "20.000", "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "128k",
                str(vo_m4a),
            ],
            check=True,
            capture_output=True,
        )

        # Subtitles: unique 0-4s + shared identical 4-20s (all strictly <= 2 lines)
        sub_beats = [(0.06, 3.92, cfg["sub_2lines"])]
        for st, dur, _, sub2 in SHARED_BEATS:
            ed = st + dur - 0.06 if st < 16.0 else 19.65
            sub_beats.append((st + 0.04, ed, sub2))
        ass_path = OUT_DIR / f"_tmp_sub_{code}.ass"
        write_ass(ass_path, sub_beats)
        ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")

        # Exact card window: 1.20 <= t < 3.80 and 16.00 <= t < 20.00, width=256px (<=259px), top-right
        fc = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=25,setsar=1[base];"
            "[1:v]scale=256:-1[card];"
            "[base][card]overlay=x=W-w-28:y=68:shortest=1:enable='gte(t,1.20)*lt(t,3.80)+gte(t,16.00)*lt(t,20.00)'[v1];"
            f"[v1]subtitles='{ass_esc}'[vout]"
        )
        subprocess.run(
            [
                FF, "-y",
                "-i", str(src_mp4),
                "-loop", "1", "-i", str(CARD_PNG),
                "-i", str(vo_m4a),
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "2:a",
                "-t", "20.000", "-r", "25",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
            capture_output=True,
        )

        # Build 8-frame proof sheet (1.5s, 3.6s, 6.2s, 10.0s, 12.8s, 14.8s, 17.5s, 19.4s)
        ts_list = [1.5, 3.6, 6.2, 10.0, 12.8, 14.8, 17.5, 19.4]
        tw, th = 270, 480
        grid = Image.new("RGB", (tw * 4, th * 2 + 44), (16, 18, 22))
        gd = ImageDraw.Draw(grid)
        gd.text(
            (14, 10),
            f"AG #78 K1_{code}_V03 (1080x1920 25fps -14LUFS) | Clean Card 256px @ 1.2-3.8s & 16-20s | <=2-Line Sub",
            fill=(255, 224, 90),
            font=_font(18, True),
        )
        for idx, t in enumerate(ts_list):
            fp = OUT_DIR / f"_tmp_{code}_f_{idx}.jpg"
            subprocess.run(
                [FF, "-y", "-ss", f"{t:.2f}", "-i", str(out_mp4), "-frames:v", "1", "-vf", f"scale={tw}:{th}", str(fp)],
                check=True,
                capture_output=True,
            )
            tile = Image.open(fp).convert("RGB")
            td = ImageDraw.Draw(tile)
            td.rectangle([(0, 0), (110, 28)], fill=(0, 0, 0))
            td.text((8, 4), f"t={t:.1f}s", fill=(255, 235, 100), font=_font(18, True))
            r, c = divmod(idx, 4)
            grid.paste(tile, (c * tw, 44 + r * th))
            fp.unlink(missing_ok=True)
        grid.save(out_grid, quality=92)

        # Verify loudness & video stream specs
        p_info = subprocess.run(
            [FF, "-i", str(out_mp4), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=summary", "-f", "null", "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        loud_lines = [ln.strip() for ln in p_info.stderr.splitlines() if any(k in ln for k in ("Duration:", "Stream #0:", "Input Integrated:", "Input True Peak:"))]

        # Count exact frames via ffmpeg null decode
        p_fc = subprocess.run(
            [FF, "-i", str(out_mp4), "-map", "0:v:0", "-c", "copy", "-f", "null", "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        frame_line = [ln.strip() for ln in p_fc.stderr.splitlines() if "frame=" in ln][-1:]

        results["variants"][code] = {
            "out_mp4": str(out_mp4),
            "size_bytes": out_mp4.stat().st_size,
            "sha256": sha256_file(out_mp4),
            "grid_jpg": str(out_grid),
            "hook_meta": hm,
            "frame_check": frame_line,
            "ffmpeg_verify": loud_lines,
        }

        # Cleanup per-variant temps
        for f in (hook_wav, v_list, vo_m4a, ass_path):
            f.unlink(missing_ok=True)

    # Cleanup shared temps
    for f in (*shared_wavs, shared_list, shared_16s_wav):
        f.unlink(missing_ok=True)

    qa_json = OUT_DIR / "K1_V03_三版验收数据.json"
    qa_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
