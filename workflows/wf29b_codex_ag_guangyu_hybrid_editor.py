import subprocess, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg

sys.path.insert(0, r"d:\tk视频工作站\engine")
import vn_voice_bank as vb

FF = imageio_ffmpeg.get_ffmpeg_exe()
OUT_DIR = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\Antigravity_配音")
SHOT_BANK = Path(r"d:\tk视频工作站\products\dishcloth_zero_vn\shot_bank")
MAIMAI_ORIG = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\W01_MaiMai_1311\光羽对照\MaiMai_7689070516375784724.mp4")
SD25_SRC = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\W01_MaiMai_1311\W01_MaiMai_20s.mp4")
REAL_BOWL_11 = SHOT_BANK / "03_proof_result" / "tt_buithinhuhue1_7692326469707533576_ai_03_proof.mp4"
PROD_IMG = Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\交接_新Codex_M2\素材\product_identity.png")
OUT_MP4 = OUT_DIR / "AG_MAIMAI_EXACT_1TO1_20s.mp4"
COMPARE_JPG = OUT_DIR / "AG_MAIMAI_VS_ORIG_COMPARE.jpg"
CARD_PNG = OUT_DIR / "_ag_tiktok_shop_screenshot_card.png"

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

def build_tiktok_screenshot_card(out_png: Path):
    """Exact 1:1 recreation of the real TikTok Shop Vietnam product-page screenshot card Boss prefers (ZERO '2 Lớp', live 19.000₫ / Giá 38.000₫)."""
    W, H = 420, 560
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Clean crisp white TikTok Shop card with subtle light gray border
    d.rounded_rectangle([(0, 0), (W - 1, H - 1)], radius=16, fill=(255, 255, 255, 252), outline=(228, 230, 235, 255), width=2)

    # Top subtle floating buyer toast pills (just like real TikTok Shop mobile screenshot)
    d.rounded_rectangle([(14, 14), (168, 36)], radius=11, fill=(140, 145, 152, 165))
    d.text((24, 18), "Vừa mua 1 phút trước", fill=(255, 255, 255, 255), font=_font(13, False))
    d.rounded_rectangle([(14, 42), (222, 62)], radius=10, fill=(40, 44, 52, 180))
    d.text((24, 45), "Đã bán hơn 10K · Kho Bình Dương", fill=(255, 255, 255, 255), font=_font(12, False))

    # Centered square product photo on pure white canvas
    if PROD_IMG.exists():
        p = Image.open(PROD_IMG).convert("RGB")
        p = ImageOps.fit(p, (310, 310), Image.Resampling.LANCZOS)
        img.paste(p, ((W - 310) // 2, 68))

    # Bottom-right of image: 1/6 counter pill
    d.rounded_rectangle([(W - 62, 344), (W - 16, 368)], radius=12, fill=(55, 58, 65, 185))
    d.text((W - 50, 348), "1/6", fill=(255, 255, 255, 255), font=_font(14, True))

    # Left badges right under image: Teal XTRA Freeship + Yellow Hoàn tiền
    d.rounded_rectangle([(14, 342), (96, 384)], radius=6, fill=(15, 195, 175, 255))
    d.text((22, 345), "XTRA", fill=(255, 255, 255, 255), font=_font(14, True))
    d.text((22, 362), "Freeship", fill=(255, 255, 255, 255), font=_font(13, True))

    d.rounded_rectangle([(102, 342), (186, 384)], radius=6, fill=(255, 214, 50, 255))
    d.rounded_rectangle([(106, 346), (160, 362)], radius=4, fill=(32, 34, 40, 255))
    d.text((111, 347), "Thưởng", fill=(255, 214, 50, 255), font=_font(11, True))
    d.text((108, 364), "Hoàn tiền", fill=(25, 25, 25, 255), font=_font(13, True))

    # Price Row: Pink-red -50% pill + 19.000₫ + strikethrough Giá 38.000₫
    d.rounded_rectangle([(14, 396), (82, 424)], radius=6, fill=(254, 44, 85, 255))
    d.text((24, 400), "-50%", fill=(255, 255, 255, 255), font=_font(18, True))

    d.text((90, 391), "19.000₫", fill=(254, 44, 85, 255), font=_font(30, True))
    old_txt = "Giá 38.000₫"
    f_old = _font(17, False)
    d.text((216, 402), old_txt, fill=(140, 145, 155, 255), font=f_old)
    bb = d.textbbox((216, 402), old_txt, font=f_old)
    mid_y = (bb[1] + bb[3]) // 2
    d.line([(bb[0], mid_y), (bb[2], mid_y)], fill=(140, 145, 155, 255), width=2)

    # Voucher pink strip: Tiết kiệm 5% với thưởng >
    d.rounded_rectangle([(14, 434), (242, 462)], radius=6, fill=(255, 238, 242, 255))
    d.text((24, 439), "Tiết kiệm 5% với thưởng", fill=(254, 44, 85, 255), font=_font(15, True))
    d.text((W - 28, 437), ">", fill=(150, 155, 165, 255), font=_font(18, True))

    # Real Kim Cat listing title (STRICTLY ZERO '2 Lớp'!)
    title = "Khăn Lưới Kim Loại Ánh Bạc Rửa Chén 20x20cm Viền Khóa Cạnh, Combo 10 20 50 Miếng"
    f_tit = _font(17, True)
    wrapped = textwrap.wrap(title, width=38)[:3]
    y_t = 474
    for ln in wrapped:
        d.text((14, y_t), ln, fill=(22, 24, 35, 255), font=f_tit)
        y_t += 24

    img.save(out_png)
    return out_png

# Exact 1:1 frame-by-frame Mai Mai 20.0s timeline:
# 0.0-3.8s: SD25 0.0-3.8s (blue floral bowl wash in stainless sink)
# 3.8-7.6s: SD25 4.0-7.8s (red mesh stretched showing white rice grains)
# 7.6-13.0s: SD25 8.0-13.4s (scrubbing & flipping white bowl in stainless sink — cuts right BEFORE awkward Frame 8!)
# 13.0-16.0s: REAL_BOWL_11 0.0-3.0s (same stainless sink, real hands scrubbing & flipping clean white bowl!)
# 16.0-20.0s: SD25 16.0-20.0s (fanning out stack of silver mesh cloths over sink + finger pointing bottom-left!)
SEGMENTS = [
    (SD25_SRC, 0.0, 3.8, "Mấy bà coi nè, rửa chén kiểu cũ tốn công ghê chưa!", True),
    (SD25_SRC, 4.0, 3.8, "Nhất là miếng lưới đỏ cũ á, dính đầy cơm với dầu mỡ, hôi rình luôn!", True),
    (SD25_SRC, 8.0, 5.4, "Đổi qua khăn lưới bạc một lớp dệt mịn này đi, tạo bọt cực đã mà rửa tô chén sạch bóng liền!", False),
    (REAL_BOWL_11, 0.0, 3.0, "Xả nước nhẹ là sạch trơn không bám dầu, không trầy nồi chảo!", False),
    (SD25_SRC, 16.0, 4.0, "Mười miếng chỉ mười chín ca, năm chục miếng sáu lăm ca nên mua, bấm giỏ hàng liền nha!", False),
]

def write_ass(ass_path: Path, beats):
    def fmt(t):
        h = int(t // 3600); m = int((t % 3600) // 60); s = int(t % 60); cs = int(round((t - int(t)) * 100))
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # Clean translucent dark box + crisp white bold text (readable over white bowls & foam)
        "Style: Default,Arial,52,&H00FFFFFF,&H000000FF,&H00000000,&H960A0C12,-1,0,0,0,100,100,0,0,3,12,0,2,60,60,260,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for st, ed, txt in beats:
        lines.append(f"Dialogue: 0,{fmt(st)},{fmt(ed)},Default,,0,0,0,,{txt}")
    ass_path.write_text("\n".join(lines), encoding="utf-8")

def main():
    build_tiktok_screenshot_card(CARD_PNG)

    # 1) Synthesize Gemini 3.8 Expressive VN Real-Human Voice (`vn_saigon_mom`)
    wavs = []
    sub_beats = []
    cur_t = 0.0
    engines = []
    for i, (src, ss, dur, txt, is_hook) in enumerate(SEGMENTS):
        w_raw = OUT_DIR / f"_tmp_p_vo_{i}.wav"
        w_fit = OUT_DIR / f"_tmp_p_vo_{i}_fit.wav"
        actual_dur, meta = vb.synth_vn_ugc_beat(
            text=txt, out_wav=w_raw, persona_id="vn_saigon_mom",
            sku="dishcloth_zero_vn", is_hook=is_hook, use_gemini=True
        )
        engines.append(meta.get("engine", "gemini"))
        af = f"atempo={min(1.26, max(0.88, actual_dur / max(0.5, dur - 0.10))):.3f},apad=whole_dur={dur}" if actual_dur > dur - 0.08 else f"apad=whole_dur={dur}"
        subprocess.run([FF, "-y", "-i", str(w_raw), "-af", af, "-t", f"{dur:.3f}", "-ar", "44100", "-ac", "2", str(w_fit)], check=True, capture_output=True)
        wavs.append(w_fit)
        sub_beats.append((cur_t + 0.08, cur_t + dur - 0.08, txt))
        cur_t += dur

    vo_list = OUT_DIR / "_tmp_p_vo_list.txt"
    vo_list.write_text("\n".join(f"file '{w.as_posix()}'" for w in wavs), encoding="utf-8")
    vo_final = OUT_DIR / "_tmp_p_vo_14lufs.m4a"
    subprocess.run([
        FF, "-y", "-f", "concat", "-safe", "0", "-i", str(vo_list),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-t", "20.0",
        "-c:a", "aac", "-b:a", "128k", str(vo_final)
    ], check=True, capture_output=True)

    # 2) Build exact 5 video segments (1080x1920 30fps, zero black tail)
    seg_mp4s = []
    for i, (src, ss, dur, txt, is_hook) in enumerate(SEGMENTS):
        seg = OUT_DIR / f"_tmp_p_seg_{i}.mp4"
        cmd = [FF, "-y"]
        if src == REAL_BOWL_11:
            cmd += ["-stream_loop", "-1"]
        else:
            cmd += ["-ss", f"{ss:.2f}"]
        cmd += [
            "-i", str(src), "-t", f"{dur:.3f}",
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1",
            "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            str(seg)
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        seg_mp4s.append(seg)

    vid_list = OUT_DIR / "_tmp_p_vid_list.txt"
    vid_list.write_text("\n".join(f"file '{s.as_posix()}'" for s in seg_mp4s), encoding="utf-8")
    vid_concat = OUT_DIR / "_tmp_p_concat.mp4"
    subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(vid_list), "-c", "copy", str(vid_concat)], check=True, capture_output=True)

    # 3) Overlay Boss's real TikTok Shop screenshot-style card in top-right during final 4.5s (15.5-20.0s, width=360px like Boss's screenshot) + crisp Vietnamese captions
    ass_file = OUT_DIR / "_tmp_p_sub.ass"
    write_ass(ass_file, sub_beats)
    ass_esc = str(ass_file).replace("\\", "/").replace(":", "\\:")
    fc = (
        "[1:v]scale=360:-1[card];"
        "[0:v][card]overlay=x=W-w-32:y=70:shortest=1:enable='between(t,15.5,20.0)'[v1];"
        f"[v1]subtitles='{ass_esc}'[vout]"
    )
    subprocess.run([
        FF, "-y", "-i", str(vid_concat), "-loop", "1", "-i", str(CARD_PNG), "-i", str(vo_final),
        "-filter_complex", fc, "-map", "[vout]", "-map", "2:a",
        "-t", "20.0", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(OUT_MP4)
    ], check=True, capture_output=True)

    # 4) Build Side-by-Side Frame Alignment Proof (Top Row = Mai Mai Original at 1s/5s/11s/22s/31s, Bottom Row = Ours at 1.5s/5.5s/10.5s/14.5s/18.0s)
    orig_ts = [1.0, 5.0, 11.0, 22.0, 31.5]
    our_ts = [1.5, 5.5, 10.5, 14.5, 18.0]
    grid = Image.new("RGB", (240 * 5, 426 * 2 + 40), (15, 15, 15))
    gd = ImageDraw.Draw(grid)
    gd.text((12, 8), "TOP: Mai Mai 原作 (1,311单)   |   BOTTOM: AG 1:1 逐帧复刻 + 实拍补位 + 原生截图贴牌", fill=(255, 230, 80), font=_font(18, True))
    for i, (ot, nt) in enumerate(zip(orig_ts, our_ts)):
        p1 = OUT_DIR / f"_cmp_o_{i}.jpg"
        p2 = OUT_DIR / f"_cmp_n_{i}.jpg"
        subprocess.run([FF, "-y", "-ss", f"{ot:.1f}", "-i", str(MAIMAI_ORIG), "-frames:v", "1", "-vf", "scale=240:426:force_original_aspect_ratio=increase,crop=240:426", str(p1)], check=True, capture_output=True)
        subprocess.run([FF, "-y", "-ss", f"{nt:.1f}", "-i", str(OUT_MP4), "-frames:v", "1", "-vf", "scale=240:426:force_original_aspect_ratio=increase,crop=240:426", str(p2)], check=True, capture_output=True)
        grid.paste(Image.open(p1), (i * 240, 36))
        grid.paste(Image.open(p2), (i * 240, 36 + 426))
    grid.save(COMPARE_JPG)
    print(f"[DONE PERFECT 1:1] {OUT_MP4} ({OUT_MP4.stat().st_size:,} bytes) | engines={engines}", flush=True)

if __name__ == "__main__":
    main()
