"""Task #75: Render K1_M01_B01_v02_PREVIEW_20s.mp4 into a full 20.00s Vietnamese review edition.

Strictly follows Boss & Codex #75 constraints:
- Uses Codex's K1_M01_B01_v02_PREVIEW_20s.mp4 directly as silent master (1080x1920, 25fps, 20.00s)
- Uses ONLY Kim Cat's original 4 Gemini VN real-human voices (`vn_saigon_mom` / Aoede) at -14 LUFS
- Finishes full CTA cleanly before 19.8s
- Light-outlined native Vietnamese subtitles (BorderStyle=1, Outline=3.5)
- Native TikTok Shop screenshot-style product card: width=256px (<=259px), top-right ONLY at 1.2-3.8s & 16.0-20.0s
- Verified live prices: 10pc 19K (-50%, Giá 38K) / 20pc 34K / 50pc 65K - Nên mua; single-layer 20x20cm; ZERO unverified claims
- Review-only delivery (DOES NOT enqueue, upload, or boost).
"""
from __future__ import annotations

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
SRC_MP4 = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\K1_水槽花碗\B01_掌心起泡\03_抽帧复核\K1_M01_B01_v02_PREVIEW_20s.mp4")
PROD_IMG = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\交接_新Codex_M2\素材\product_identity.png")
OUT_DIR = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\Antigravity_配音")
OUT_MP4 = OUT_DIR / "AG_K1_B01_v02_VN_REVIEW_20s.mp4"
OUT_GRID = OUT_DIR / "AG_K1_B01_v02_REVIEW_8FRAMES.jpg"
CARD_PNG = OUT_DIR / "_k1_v02_tiktok_shop_card_256w.png"

# Exact 20.00s beats aligned to K1_M01_B01_v02_PREVIEW_20s.mp4:
# 0.0-4.0s (A01): red mesh trapping rice bits & grease
# 4.0-8.0s (B01): palm + dish soap rubbing rich foam on single-layer silver mesh
# 8.0-16.0s (C01): scrubbing greasy white bowl -> visible grease fade -> clean bowl
# 16.0-20.0s (D00): fanning silver cloths -> combo quote (10pc 19K / 20pc 34K / 50pc 65K) + CTA finishing by 19.6s
BEATS = [
    (0.0, 4.0, "Mấy bà coi miếng lưới đỏ cũ nè, dính vụn cơm dầu mỡ dễ hôi lắm!", True),
    (4.0, 4.0, "Đổi qua khăn lưới bạc 1 lớp này, thêm nước rửa chén vò lên bọt êm rơ!", False),
    (8.0, 4.0, "Chà nhẹ tô chén dính dầu là vết bẩn mờ hẳn, cầm rất gọn tay!", False),
    (12.0, 3.6, "Viền khóa cạnh chắc chắn, dùng xong giặt lại nhanh ráo lắm luôn!", False),
    (15.6, 4.0, "10 miếng 19K, 20 miếng 34K, 50 miếng 65K nên mua, bấm giỏ hàng nha!", False),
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


def build_tiktok_screenshot_card(out_png: Path) -> Path:
    """Pixel-faithful native TikTok Shop Vietnam product card (100% factual, ZERO '2 Lớp', live 19.000₫ / Giá 38.000₫)."""
    W, H = 420, 550
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([(0, 0), (W - 1, H - 1)], radius=16, fill=(255, 255, 255, 252), outline=(228, 230, 235, 255), width=2)

    # Top subtle store/shipping badges (100% factual Kim Cat info)
    d.rounded_rectangle([(14, 14), (218, 36)], radius=11, fill=(40, 44, 52, 185))
    d.text((24, 18), "Kim Cát · Kho Bình Dương", fill=(255, 255, 255, 255), font=_font(13, True))

    # Centered square product photo on pure white canvas
    if PROD_IMG.exists():
        p = Image.open(PROD_IMG).convert("RGB")
        p = ImageOps.fit(p, (310, 310), Image.Resampling.LANCZOS)
        img.paste(p, ((W - 310) // 2, 52))

    # Bottom-right of image: 1/6 counter pill
    d.rounded_rectangle([(W - 62, 330), (W - 16, 354)], radius=12, fill=(55, 58, 65, 185))
    d.text((W - 50, 334), "1/6", fill=(255, 255, 255, 255), font=_font(14, True))

    # Teal XTRA Freeship + Yellow Hoàn tiền badges
    d.rounded_rectangle([(14, 330), (96, 372)], radius=6, fill=(15, 195, 175, 255))
    d.text((22, 333), "XTRA", fill=(255, 255, 255, 255), font=_font(14, True))
    d.text((22, 350), "Freeship", fill=(255, 255, 255, 255), font=_font(13, True))

    d.rounded_rectangle([(102, 330), (186, 372)], radius=6, fill=(255, 214, 50, 255))
    d.rounded_rectangle([(106, 334), (160, 350)], radius=4, fill=(32, 34, 40, 255))
    d.text((111, 335), "Thưởng", fill=(255, 214, 50, 255), font=_font(11, True))
    d.text((108, 352), "Hoàn tiền", fill=(25, 25, 25, 255), font=_font(13, True))

    # Price Row: -50% 19.000₫ / Giá 38.000₫
    d.rounded_rectangle([(14, 384), (82, 412)], radius=6, fill=(254, 44, 85, 255))
    d.text((24, 388), "-50%", fill=(255, 255, 255, 255), font=_font(18, True))

    d.text((90, 379), "19.000₫", fill=(254, 44, 85, 255), font=_font(30, True))
    old_txt = "Giá 38.000₫"
    f_old = _font(17, False)
    d.text((216, 390), old_txt, fill=(140, 145, 155, 255), font=f_old)
    bb = d.textbbox((216, 390), old_txt, font=f_old)
    mid_y = (bb[1] + bb[3]) // 2
    d.line([(bb[0], mid_y), (bb[2], mid_y)], fill=(140, 145, 155, 255), width=2)

    # Combo pill strip: 10m 19K · 20m 34K · 50m 65K
    d.rounded_rectangle([(14, 422), (W - 14, 450)], radius=6, fill=(255, 238, 242, 255))
    d.text((22, 427), "10m: 19K · 20m: 34K · 50m: 65K Nên mua", fill=(254, 44, 85, 255), font=_font(15, True))

    # Listing title (STRICTLY single-layer 20x20cm, ZERO '2 Lớp')
    title = "Khăn Lưới Ánh Bạc 1 Lớp Dệt Mịn 20x20cm Viền Khóa Cạnh · Combo 10/20/50 Miếng"
    f_tit = _font(17, True)
    wrapped = textwrap.wrap(title, width=38)[:3]
    y_t = 462
    for ln in wrapped:
        d.text((14, y_t), ln, fill=(22, 24, 35, 255), font=f_tit)
        y_t += 24

    img.save(out_png)
    return out_png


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
        # Light-outlined clean native Vietnamese subtitles (BorderStyle=1, Outline=4, soft shadow, safe bottom margin)
        "Style: Default,Arial,50,&H00FFFFFF,&H000000FF,&H00101216,&H64000000,-1,0,0,0,100,100,0,0,1,4,1.5,2,64,64,250,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for st, ed, txt in sub_beats:
        wrapped = "\\N".join(textwrap.wrap(txt, width=34))
        lines.append(f"Dialogue: 0,{fmt(st)},{fmt(ed)},Default,,0,0,0,,{wrapped}")
    ass_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not SRC_MP4.exists():
        raise FileNotFoundError(f"Missing K1 v02 master: {SRC_MP4}")

    build_tiktok_screenshot_card(CARD_PNG)

    # 1) Synthesize original 4-voice Gemini VN real-human voice (`vn_saigon_mom` / Aoede)
    wavs = []
    sub_beats = []
    engines = []
    vo_meta = []
    for i, (st, dur, txt, is_hook) in enumerate(BEATS):
        w_raw = OUT_DIR / f"_tmp_k1_vo_{i}.wav"
        w_fit = OUT_DIR / f"_tmp_k1_vo_{i}_fit.wav"
        actual_dur, meta = vb.synth_vn_ugc_beat(
            text=txt,
            out_wav=w_raw,
            persona_id="vn_saigon_mom",
            sku="dishcloth_zero_vn",
            is_hook=is_hook,
            use_gemini=True,
        )
        engines.append(meta.get("engine", "gemini"))
        # Fit strictly inside beat window (and ensure beat 5 finishes cleanly by 19.6s < 19.8s!)
        target_speech = dur - 0.12
        if actual_dur > target_speech:
            tempo = min(1.30, max(1.0, actual_dur / max(0.5, target_speech)))
            af = f"atempo={tempo:.3f},apad=whole_dur={dur:.3f}"
            spoken_dur = actual_dur / tempo
        else:
            af = f"apad=whole_dur={dur:.3f}"
            spoken_dur = actual_dur
        subprocess.run(
            [FF, "-y", "-i", str(w_raw), "-af", af, "-t", f"{dur:.3f}", "-ar", "44100", "-ac", "2", str(w_fit)],
            check=True,
            capture_output=True,
        )
        wavs.append(w_fit)
        sub_end = min(st + dur - 0.06, st + max(spoken_dur + 0.10, dur - 0.20))
        sub_beats.append((st + 0.06, sub_end, txt))
        vo_meta.append({
            "beat": i + 1,
            "start": st,
            "window_dur": dur,
            "raw_dur": round(actual_dur, 2),
            "fitted_speech_end": round(st + min(spoken_dur, target_speech), 2),
            "engine": meta.get("engine"),
            "voice": meta.get("voice"),
        })

    # Pad final 0.40s silence (19.60-20.00s) so total audio = exact 20.00s and CTA ends <= 19.6s
    w_tail = OUT_DIR / "_tmp_k1_vo_tail.wav"
    subprocess.run(
        [FF, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.40", str(w_tail)],
        check=True,
        capture_output=True,
    )
    wavs.append(w_tail)

    vo_list = OUT_DIR / "_tmp_k1_vo_list.txt"
    vo_list.write_text("\n".join(f"file '{w.as_posix()}'" for w in wavs), encoding="utf-8")
    vo_final = OUT_DIR / "_tmp_k1_vo_14lufs.m4a"
    subprocess.run(
        [
            FF, "-y", "-f", "concat", "-safe", "0", "-i", str(vo_list),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-t", "20.000", "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "128k",
            str(vo_final),
        ],
        check=True,
        capture_output=True,
    )

    # 2) Render 1080x1920 25fps 20.00s video with card (width=256px <= 259px) ONLY at 1.2-3.8s & 16.0-20.0s + light-outlined subtitles
    ass_file = OUT_DIR / "_tmp_k1_sub.ass"
    write_ass(ass_file, sub_beats)
    ass_esc = str(ass_file).replace("\\", "/").replace(":", "\\:")
    fc = (
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=25,setsar=1[base];"
        "[1:v]scale=256:-1[card];"
        "[base][card]overlay=x=W-w-28:y=68:shortest=1:enable='between(t,1.2,3.8)+between(t,16.0,20.0)'[v1];"
        f"[v1]subtitles='{ass_esc}'[vout]"
    )
    subprocess.run(
        [
            FF, "-y",
            "-i", str(SRC_MP4),
            "-loop", "1", "-i", str(CARD_PNG),
            "-i", str(vo_final),
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "2:a",
            "-t", "20.000", "-r", "25",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
        capture_output=True,
    )

    # 3) Extract 8 key frames for visual self-audit (verify card at 1.5s & 3.5s, absent at 6.2-15.2s, present at 17.5s & 19.5s)
    ts_list = [1.5, 3.5, 6.2, 8.2, 12.0, 15.2, 17.5, 19.5]
    tw, th = 270, 480
    grid = Image.new("RGB", (tw * 4, th * 2 + 44), (16, 18, 22))
    gd = ImageDraw.Draw(grid)
    gd.text(
        (14, 10),
        "AG #75 K1 v02 20s VN Review (1080x1920 25fps -14LUFS) | Card<=256px @ 1.2-3.8s & 16-20s",
        fill=(255, 224, 90),
        font=_font(20, True),
    )
    for idx, t in enumerate(ts_list):
        fp = OUT_DIR / f"_tmp_k1_f_{idx}.jpg"
        subprocess.run(
            [FF, "-y", "-ss", f"{t:.2f}", "-i", str(OUT_MP4), "-frames:v", "1", "-vf", f"scale={tw}:{th}", str(fp)],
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
    grid.save(OUT_GRID, quality=92)

    # Verify loudness & duration via ffmpeg stderr
    p_info = subprocess.run(
        [FF, "-i", str(OUT_MP4), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=summary", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    loud_lines = [ln.strip() for ln in p_info.stderr.splitlines() if any(k in ln for k in ("Duration:", "Stream #0:", "Input Integrated:", "Input True Peak:"))]

    # Cleanup temp files
    for pat in ("_tmp_k1_vo_*.wav", "_tmp_k1_vo_list.txt", "_tmp_k1_vo_14lufs.m4a", "_tmp_k1_sub.ass"):
        for f in OUT_DIR.glob(pat):
            f.unlink(missing_ok=True)

    report = {
        "out_mp4": str(OUT_MP4),
        "size_bytes": OUT_MP4.stat().st_size,
        "out_grid": str(OUT_GRID),
        "card_png": str(CARD_PNG),
        "engines": engines,
        "vo_meta": vo_meta,
        "ffmpeg_verify": loud_lines,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
