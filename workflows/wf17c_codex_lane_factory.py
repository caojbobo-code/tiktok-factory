"""WF17C: Vietnam-day lane B production and recovery."""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import textwrap
import wave
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import cv2
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import caption_dedup_ledger as ledger, clip_usage_ledger as clip_ledger, vn_voice_bank as voices

TEMP = Path('D:/CodexData/Temp/wf17c/v2')
CACHE = Path('D:/CodexData/Cache/wf17c')
OUTPUT = Path('D:/CodexProjects/ChatGPT/精选/wf17c')
FF = shutil.which('ffmpeg') or imageio_ffmpeg.get_ffmpeg_exe()
VN = timezone(timedelta(hours=7))
QUEUE = ROOT / 'config/gmvmax_publish_queue.json'
RACE = ROOT / 'config/ab_lane_horse_race.json'
QUOTA = ROOT / 'config/video_daily_quota.json'
LANE = 'lane_b_codex'
SLOTS = '01_hook_pain 02_action_demo 03_proof_result 04_product_closeup 05_ending_packshot'.split()
PERSONAS = 'vn_saigon_mom vn_saigon_bestie vn_genz_beauty vn_husband_tester vn_hanoi_reviewer'.split()
CLOTH, PAD, BROW = 'dishcloth_zero_vn', 'bathroom_magic_eraser_vn', 'eyebrow_razor_fulltest'
ANGLES = {
    CLOTH: '''Rửa nồi sau bữa tối?|晚饭后洗锅|Mình ngâm phần còn bám trước, rồi mới lấy khăn ra rửa.
Bồn rửa chật quá ha?|小水槽|Gấp khăn vừa lòng bàn tay thì xoay trở đỡ vướng hơn.
Nhà ít người mua bao nhiêu khăn?|小家庭选量|Mình tính theo số lần thay khăn, chứ không chọn gói to ngay.
Rửa chén xong cất khăn ở đâu?|洗后收纳|Mình chọn chỗ thoáng bên bồn, không để khăn nằm trong nước.
Tay nhỏ cầm khăn sao cho gọn?|小手握布|Mình gập nhẹ một góc, cầm thử xem có vừa tay không.
Có cần chà mạnh ngay không?|需要用力吗|Mình thử nhẹ ở một góc trước, còn bám thì ngâm thêm.
Sau bữa sáng ai rửa chén?|早餐后洗碗|Nhà mình chia nhau, người dọn bàn còn người kia rửa luôn.
Lần đầu thử khăn lưới bạc à?|初试银丝布|Mình hay xem kỹ mặt lưới trước khi chọn đồ để rửa.
Sao mình để riêng khăn rửa nồi?|分开用布|Mình không dùng chung chiếc này với khăn lau bàn ăn.
Khăn mỏng hay khăn dày?|薄布还是厚布|Bạn thích loại nhẹ tay thì xem kỹ kiểu lưới này nha.
Gặp đồ ăn khô bám lại thì sao?|干结残渣|Mình cho nước vào trước rồi tranh thủ dọn mấy cái chén.
Rửa một lần cả đống bát đĩa?|集中洗碗|Mình thường xếp đồ ít dầu riêng, rửa xong mới tới nồi.
Bạn hay thay khăn lúc nào?|何时换布|Thấy lưới bị sờn là mình lấy miếng khác, không cố dùng tiếp.
Chọn khăn cho căn bếp mới?|新家厨房|Mình xem những món đang dùng trong bếp có hợp với khăn lưới không.
Rửa xong sao vẫn còn bọt?|冲净泡沫|Mình mở khăn ra, xả cả hai mặt rồi mới đem hong.
Ngại dọn bếp sau khi chiên?|煎炸后清洗|Mình đợi nồi nguội, gạt bớt dầu rồi mới bắt đầu rửa.
Đồ chống dính có dùng được không?|涂层适用性|Nếu nhà sản xuất dặn dùng miếng mềm thì mình để khăn này sang bên.
Mua chung khăn với người nhà?|家庭拼购|Mình hỏi mỗi nhà cần mấy miếng rồi mới chọn số lượng.''',
    PAD: '''Kính nhà tắm khô rồi mới thấy vệt?|干后水痕|Mình thường chờ mặt kính ráo rồi mới nhìn lại cho rõ.
Mỗi lần tắm xong bạn có lau luôn không?|洗澡后清洁|Mình hay tranh thủ vài phút, làm từng vùng nhỏ thôi.
Cọ mãi một chỗ mà chưa ưng?|局部清理|Mình dừng lại xem kỹ bề mặt, không cố ghì mạnh hơn.
Phòng tắm nhỏ bắt đầu từ đâu?|小浴室|Mình chọn phần ngay tầm tay trước, xong mới chuyển chỗ khác.
Lần đầu dùng miếng chà này hả?|初次试用|Chọn một góc khuất để thử trước nha, đừng làm cả mảng liền.
Nhìn thẳng tưởng sạch rồi đúng không?|斜看余痕|Mình đổi góc nhìn một chút để kiểm tra vệt nước còn lại.
Cuối tuần mới có giờ dọn nhà tắm?|周末打扫|Mình chia từng khu ra làm, đỡ phải chà một lèo.
Miếng chà dùng xong để đâu?|擦后收纳|Mình để chỗ thoáng nước, tách khỏi mấy món dùng cho bếp.
Bạn hay lau theo vòng tròn à?|擦拭方向|Mình thích đi từng đường ngắn để dễ nhìn chỗ nào đã lau.
Vệt mới hay vệt để lâu?|新旧水痕|Mình thử trước một đoạn, vì không phải vệt nào cũng giống nhau.
Có cần mua cả bộ ngay không?|选购数量|Nếu chưa biết có hợp nhà mình không thì cứ thử một miếng trước.
Chà xong có cần lau lại không?|清水复擦|Mình lau lại bằng nước sạch rồi chờ ráo mới kiểm tra.
Nhà có hai phòng tắm thì sao?|两间浴室|Mình để riêng mỗi phòng một miếng, khỏi mang qua mang lại.
Mặt có phủ lớp bảo vệ thì sao?|保护涂层|Mình xem hướng dẫn trước, không rõ thì không chà lên đó.
Bạn có hay bỏ sót mấy góc nhỏ?|边角清洁|Mình làm chậm ở phần rìa, tránh tì mạnh vào đường nối.
Đang vội mà vẫn muốn dọn một chút?|快速打理|Mình chọn phần hay nhìn thấy nhất, phần còn lại để sau.
Sao phải giặt miếng chà giữa chừng?|中途冲洗|Mình xả bớt phần bẩn trước khi chuyển sang vùng kế bên.
Dọn nhà thuê sợ làm xước bề mặt?|租房清洁|Mình kiểm tra vật liệu trước, chỗ dễ trầy thì đổi sang khăn mềm.''',
    BROW: '''Hai bên mày nhìn hơi lệch à?|眉形对比|Mình lùi ra xa gương một chút rồi mới quyết định có cần tỉa.
Sáng vội có nên sửa cả dáng mày?|早晨赶时间|Mình chỉ nhìn phần mọc ngoài dáng, không đổi cả khuôn lúc đang vội.
Mới tập tỉa mày bắt đầu từ đâu?|新手修眉|Mình chải theo chiều lông mọc để nhìn rõ dáng tự nhiên trước.
Sao mình không soi gương quá gần?|镜前距离|Nhìn gần dễ quên mất tổng thể hai bên chân mày lắm.
Đuôi mày có cần ngắn thêm không?|眉尾留长|Mình hay giữ lại độ dài rồi nhìn cả khuôn mặt một lượt.
Đi chơi mang gì trong túi trang điểm?|随身化妆包|Mình thích món gọn, nhưng phải đậy kỹ rồi mới cất nha.
Tỉa trước hay sau khi kẻ mày?|修眉顺序|Mình thích nhìn rõ đường mày thật trước khi trang điểm.
Bạn có hay đổi dáng mày không?|自然眉形|Mình giữ dáng sẵn có, chỉ chỉnh một chút khi cần thôi.
Ánh sáng thế nào thì dễ nhìn mày?|光线选择|Mình ngồi chỗ đủ sáng, tránh để một bên mặt bị tối.
Vì sao mình hay dừng giữa chừng?|中途检查|Mình muốn so hai bên trước, tỉa quá tay thì khó sửa lắm.
Lông mày thưa có cần tỉa nhiều?|稀疏眉毛|Mình giữ phần trong khuôn, không cố làm đường viền thật mỏng.
Chọn một cây hay mua một cặp?|单支双支|Mình xem nhu cầu trước, nếu mua hai thì để riêng cây dự phòng.
Bạn có dùng chung đồ tỉa mày không?|个人专用|Riêng món này mình để từng người dùng riêng nha.
Đang để mày mọc lại thì sao?|留眉阶段|Mình để yên phần muốn nuôi dài, không vội chỉnh lại cả dáng.
Túi đồ làm đẹp toàn màu giống nhau?|淡紫外观|Mình để ý màu tím nhạt này vì dễ nhận ra trong túi.
Có cần chạy theo dáng mày đang hot?|保留个人眉形|Mình chọn kiểu hợp mặt mình hơn là cố bắt chước người khác.
Trước buổi hẹn có nên thử dáng mới?|约会前整理|Mình không thử kiểu lạ sát giờ, chỉ kiểm tra lại dáng quen thôi.
Dọn bàn trang điểm nhớ món gì?|梳妆台收纳|Đồ tỉa mày mình cất riêng, ở chỗ khô và ngoài tầm với của trẻ.'''
}
BODIES = {
    CLOTH: ('Khăn lưới bạc này chỉ có một lớp thôi nha. Mình làm ướt khăn, thêm chút nước rửa chén rồi chà nhẹ từng phần. Xả lại xem còn chỗ nào bám không. Nhớ kiểm tra chất liệu đồ dùng trước, mặt dễ trầy thì đừng chà nhé.',
            'Với đồ dùng hợp loại lưới này, mình làm ướt rồi lau từng khoảng vừa tay. Mình xả nước kiểm tra trước khi chuyển sang món khác. Đây là khăn lưới bạc một lớp, dùng xong nhớ giặt sạch rồi hong ở chỗ thoáng nha.'),
    PAD: ('Mình làm ẩm miếng chà rồi thử thật nhẹ trên phần phù hợp. Lau từng đoạn ngắn, xả sạch miếng chà rồi kiểm tra lại dưới ánh sáng. Nếu bề mặt dễ trầy hoặc có lớp phủ đặc biệt thì mình không dùng cách này nha.',
          'Đây là miếng chà nhà tắm. Mình xem chất liệu có phù hợp không rồi mới làm ẩm và lau nhẹ. Chỗ nào chưa rõ thì thử ở góc khuất trước. Sau đó lau lại bằng nước sạch, đợi ráo rồi nhìn nghiêng xem kết quả nha.'),
    BROW: ('Đây là dao tỉa chân mày hai đầu màu tím nhạt. Mình dùng riêng, không dùng trên da đang kích ứng. Xong rồi nhớ cất gọn nha.',
           'Cây màu tím nhạt này có hai đầu. Mình để riêng dao tỉa chân mày, dùng xong vệ sinh sạch rồi cất chỗ khô nhé.')
}
OFFERS = {
    CLOTH: ('Mười miếng giá mười chín nghìn', 'Hai mươi miếng giá ba mươi tư nghìn', 'Năm mươi miếng giá sáu mươi lăm nghìn'),
    PAD: ('Một miếng giá mười bảy nghìn chín trăm', 'Hai miếng giá ba mươi bảy nghìn', 'Ba miếng giá bốn mươi chín nghìn'),
    BROW: ('Một cây giá mười bảy nghìn', 'Hai cây giá ba mươi hai nghìn')
}


def scripts(sku):
    for index, row in enumerate(ANGLES[sku].splitlines()):
        hook, topic, detail = row.split('|')
        for version, body in enumerate(BODIES[sku]):
            title, follow = (hook, detail) if not version else (detail, hook)
            offer = OFFERS[sku][(index + version) % len(OFFERS[sku])]
            text = f'{title} {follow} {body} {offer}, bạn xem trong giỏ nha.'
            if re.search(r'\d|%|vĩnh viễn|tuyệt đối|hai lớp|[\u0e00-\u0e7f\u3400-\u9fff]', text, re.I):
                raise ValueError(text)
            yield dict(script=index + 18 * version, title=title, topic=topic, text=text,
                       caption=title + ' #kimcathome', persona=PERSONAS[(index + version) % 5])


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data, expected=None):
    temp = path.with_suffix('.' + uuid4().hex + '.tmp')
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if expected is not None and path.read_bytes() != expected:
            raise RuntimeError(f'Concurrent update: {path}')
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def now():
    return datetime.now(VN)


def active(race):
    stamp = now().strftime('%Y-%m-%d %H:%M:%S')
    return (race['status'] == race['lanes'][LANE]['status'] == 'ACTIVE'
            and race['started_at_vn'] <= stamp < race['ends_at_vn'])


def voice(plan):
    persona, text = plan['persona'], plan['text']
    CACHE.mkdir(parents=True, exist_ok=True)
    audio = CACHE / (hashlib.sha256((persona + text).encode()).hexdigest() + '.wav')
    record = audio.with_suffix('.json')
    native = re.compile(r'gemini-3\.8-flash(?:-lite)?-tts:vi-vn-[\w-]+')
    if audio.exists() and record.exists():
        meta = read(record)
        if meta['persona_id'] == persona and native.fullmatch(meta['engine']) and meta['sha256'] == digest(audio):
            return audio, meta
    synth = getattr(voices, 'synthesize_vn_voice', voices.synth_vn_ugc_beat)
    pending = audio.with_suffix('.pending.wav')
    _, meta = synth(text=text, out_wav=pending, persona_id=persona, sku=plan['sku'])
    if meta['persona_id'] != persona or not native.fullmatch(meta['engine']):
        raise RuntimeError('Non-native TTS rejected: ' + meta['engine'])
    with wave.open(str(pending)) as stream:
        meta['duration_s'] = stream.getnframes() / stream.getframerate()
    meta['sha256'] = digest(pending)
    pending.replace(audio)
    save(record, meta)
    return audio, meta


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@lru_cache(maxsize=2048)
def probe(path):
    cap = cv2.VideoCapture(str(path))
    try:
        duration = cap.get(7) / max(1, cap.get(5))
        if duration < 3.3 or not cap.grab():
            return None
        return dict(source=str(path), seconds=duration, key=digest(path))
    finally:
        cap.release()


def select_shots(sku, bank, history, day, seed, global_ledger=None):
    """Select 5 non-colliding shots enforcing Global Cross-Lane SHA-256 Clip Usage Ledger:
    - S1<=2/7d, S2&S3<=3/3d, S4<=4/2d, S5<=3/3d, total<=4; static packshot hard-banned
    - Unlocks Result-First S1 hooks from S2/S3 & dynamic handheld S5 endings from S4/S3/S2
    - Strictly <=1 shared clip across ALL historical Lane A & Lane B videos + 0 repeated pairs!
    """
    ledger_data = global_ledger if global_ledger is not None else clip_ledger.load_ledger()
    bank_by_slot = dict(zip(SLOTS, bank))
    used_today_main = {item['shots'][1]['key'] for item in history if item['day'] == day and len(item.get('shots', [])) > 1}
    blocked = {key for item in history for key in item.get('blocked', [])}
    combo_ban_hashes = set()
    last_err = ''

    for attempt in range(12):
        rng = random.Random(f'{seed}:{attempt}')
        selected = []
        used_ledger_hashes = set()
        used_keys = set()
        failed_slot = None
        for index, target_slot in enumerate(SLOTS):
            recent = {item['shots'][index]['source']: rank for rank, item in enumerate(history, 1) if len(item.get('shots', [])) > index}
            source_slots = clip_ledger.ALLOWED_SOURCE_SLOTS.get(target_slot, (target_slot,))
            eligible_pool = []
            seen_h = set()
            for s_slot in source_slots:
                for path in bank_by_slot.get(s_slot, []):
                    if clip_ledger.is_banned_static_clip(path):
                        continue
                    ok_el, _, info_el = clip_ledger.check_clip_eligibility(sku, path, target_slot, ledger_data)
                    if not ok_el:
                        continue
                    lh = info_el['sha256']
                    if lh in used_ledger_hashes or lh in seen_h or lh in combo_ban_hashes:
                        continue
                    seen_h.add(lh)
                    native_rank = 0 if s_slot == target_slot else 1
                    eligible_pool.append((
                        int(info_el['total_uses']),
                        -float(info_el['days_since']),
                        native_rank,
                        recent.get(str(path), 0),
                        rng.random(),
                        path,
                        s_slot,
                        info_el,
                    ))
            eligible_pool.sort(key=lambda x: x[:5])
            picked = None
            for _, _, _, _, _, path, s_slot, info_el in eligible_pool:
                shot = probe(path)
                if not shot or shot['key'] in blocked or shot['key'] in used_keys:
                    continue
                if index == 1 and shot['key'] in used_today_main:
                    continue
                shot_copy = dict(shot)
                shot_copy['ledger_hash'] = info_el['sha256']
                shot_copy['ledger_uses'] = int(info_el['total_uses'])
                shot_copy['source_slot'] = s_slot
                shot_copy['target_slot'] = target_slot
                shot_copy['dedup_spec'] = clip_ledger.compute_physical_dedup_spec(
                    info_el['sha256'],
                    int(info_el['total_uses']),
                    target_slot,
                    float(shot['seconds']),
                    5.3,
                    borrowed_from_slot=s_slot,
                )
                picked = shot_copy
                break
            if not picked:
                failed_slot = target_slot
                break
            selected.append(picked)
            used_ledger_hashes.add(picked['ledger_hash'])
            used_keys.add(picked['key'])

        if failed_slot:
            raise RuntimeError('CLIP_AMMO_EXHAUSTED: no eligible shot for ' + failed_slot)

        ok_combo, combo_reason = clip_ledger.check_video_combo_dedup(sku, [s['ledger_hash'] for s in selected], ledger_data)
        if ok_combo and not any([s['key'] for s in item['shots']] == [s['key'] for s in selected] for item in history):
            return selected
        last_err = combo_reason
        worst = max(selected, key=lambda s: (s['ledger_uses'], rng.random()))
        combo_ban_hashes.add(worst['ledger_hash'])

    raise RuntimeError(f'CLIP_AMMO_EXHAUSTED: combo dedup ({last_err})')


def plan_next(sku, day, bank, history, names, global_ledger=None):
    pool = list(scripts(sku))
    recent = {item['script']: rank for rank, item in enumerate(history, 1) if not item.get('blocked')}
    for script in sorted(pool, key=lambda item: (recent.get(item['script'], 0), item['script'])):
        if any(item['day'] == day and item['script'] == script['script'] for item in history):
            continue
        if not ledger.check_caption_unique(sku, script['caption'])[0]:
            continue
        persona = voices.pick_persona(persona_id=script['persona'])
        if persona['id'] != script['persona'] or not persona['gemini_voice'].startswith('vi-vn-'):
            raise RuntimeError('Missing Vietnamese persona')
        prefix = f'laneB_codex_{sku}_{day}_'
        number = 1
        while f'{prefix}{number:03}.mp4' in names:
            number += 1
        name = f'{prefix}{number:03}.mp4'
        shots = select_shots(sku, bank, history, day, name, global_ledger=global_ledger)
        return dict(**script, sku=sku, day=day, shots=shots, clips=[shot['source'] for shot in shots],
                    path=str(OUTPUT / sku / name), duration=20 if sku == BROW else 26.5)
    raise RuntimeError('No unique script/caption available')


def render(plan):
    path = Path(plan['path'])
    folder = TEMP / path.stem
    folder.mkdir(parents=True, exist_ok=True)
    duration = plan['duration']
    length = duration / 5
    checks = dict(total_dur_ok=15 <= duration <= 22 if plan['sku'] == BROW else 26 <= duration <= 42,
                  avg_shot_ok=length >= 4, all_clips_long_ok=all(shot['seconds'] >= 3.3 for shot in plan['shots']),
                  no_hardad_overlay_ok=True, live_price_ok=any(offer in plan['text'] for offer in OFFERS[plan['sku']]),
                  visual_match_ok=all(
                      Path(source).parent.name in clip_ledger.ALLOWED_SOURCE_SLOTS[slot]
                      and not clip_ledger.is_banned_static_clip(source)
                      for source, slot in zip(plan['clips'], SLOTS, strict=True)
                  ))
    checks['gate_verdict'] = 'PASS' if all(checks.values()) else 'FAIL'
    with (folder / 'pre_render_audit.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=checks)
        writer.writeheader()
        writer.writerow(checks)
    if checks['gate_verdict'] != 'PASS':
        raise RuntimeError(checks)
    audio, meta = voice(plan)
    speed = meta['duration_s'] / (duration - .25)
    if not .5 <= speed <= 1.5:
        raise RuntimeError(f'Unexpected voice duration: {meta}')
    words = plan['text'].split()
    captions = []

    def stamp(pos):
        return f'00:00:{pos*duration/len(words):06.3f}'.replace('.', ',')

    for start in range(0, len(words), 9):
        end = min(len(words), start + 9)
        line = textwrap.fill(' '.join(words[start:end]), 24)
        captions.append(f'{len(captions)+1}\n{stamp(start)} --> {stamp(end)}\n{line}\n')
    (folder / 'voice.srt').write_text('\n'.join(captions), encoding='utf8')
    args = [FF, '-v', 'error', '-y', '-filter_complex_threads', '3']
    filters = []
    for index, shot in enumerate(plan['shots']):
        ds = shot.get('dedup_spec') or {}
        req_ss = float(ds.get('start_offset_s', 0.0))
        max_ss = max(0.0, shot['seconds'] - min(length, max(3.2, shot['seconds'] * 0.72)) - 0.08)
        ss = round(min(req_ss, max_ss), 2)
        avail = max(0.5, shot['seconds'] - ss - 0.08)
        take = min(length, avail)
        z_sc = max(1.03, float(ds.get('zoom_scale', 1.03)))
        sw = int(round(720 * z_sc / 2.0)) * 2
        sh = int(round(1280 * z_sc / 2.0)) * 2
        cx = float(ds.get('crop_x_frac', 0.50))
        cy = float(ds.get('crop_y_frac', 0.50))
        con = float(ds.get('contrast', 1.02))
        sat = float(ds.get('saturation', 1.04))
        bri = float(ds.get('brightness', 0.0))
        hue = float(ds.get('hue_deg', 0.0))
        args.extend(['-threads', '2', '-ss', f'{ss:.2f}', '-t', str(take), '-i', shot['source']])
        filters.append(
            f"[{index}:v]setpts=(PTS-STARTPTS)*{length/take:.4f},fps=30,"
            f"scale={sw}:{sh}:force_original_aspect_ratio=increase,"
            f"crop=720:1280:'(iw-720)*{cx:.2f}':'(ih-1280)*{cy:.2f}',"
            f"eq=contrast={con:.2f}:saturation={sat:.3f}:brightness={bri:.3f},hue=h={hue:.2f},"
            f"setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.2,trim=duration={length}[v{index}]"
        )
    chain = ''.join(f'[v{index}]' for index in range(5))
    filters.append(chain+"concat=n=5:v=1:a=0,subtitles=voice.srt:force_style='Fontname=Arial,Fontsize=12,Bold=1,MarginV=62,Outline=1'[out]")
    temp = folder / 'render.mp4'
    subprocess.run(args + ['-i', str(audio), '-filter_complex', ';'.join(filters), '-map', '[out]', '-map', '5:a',
                   '-af', f'atempo={speed},apad=pad_dur=0.5,loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000',
                   '-t', str(duration), '-c:a', 'aac', '-c:v', 'h264_nvenc', '-preset', 'p4', '-cq', '19',
                   '-movflags', '+faststart', '-map_metadata', '-1', str(temp)], cwd=folder, check=True, timeout=180)
    plan['voice'] = meta
    save(path.with_suffix('.json'), plan)
    os.link(temp, path)
    temp.unlink()


def run_sku(sku, day, limit, dry, auditor):
    quota = read(QUOTA)
    race = read(RACE)
    cap = min(5, quota['race_lane_split']['lane_b_codex_daily_per_sku'], quota['per_sku_daily_quota'][sku]['daily_quota'],
              race['fairness_rules']['daily_quota_per_lane_per_sku'])
    folder = OUTPUT / sku
    prefix = f'laneB_codex_{sku}_'
    history = [read(path) for path in sorted(folder.glob(prefix + '*.json'))]
    queued = {item['file'] for item in read(QUEUE)['items'] if item.get('file', '').startswith(prefix)}
    registered = set(race['lanes'][LANE]['registered_files'])
    names = queued | registered | {path.name for path in folder.glob('*.mp4')} | {Path(item['path']).name for item in history}
    today = prefix + day + '_'
    counted = {name for name in names if name.startswith(today)}
    for item in history:
        path = Path(item['path'])
        if item['day'] != day or path.name in queued:
            continue
        if not path.exists() or item.get('passed') is False:
            if path.name not in registered:
                counted.discard(path.name)
        elif not dry:
            if 'passed' not in item:
                item.update(auditor.audit(item))
            if item['passed']:
                auditor.enqueue(item)
            else:
                counted.discard(path.name)
    goal = max(0, min(limit, cap - len(counted)))
    ammo = clip_ledger.get_sku_ammo_health(sku)
    if ammo['auto_brake'] or ammo['safe_videos_now'] < 1:
        print(sku, day, '[WF17C AUTO-BRAKE] safe_videos_now=0 unique=', ammo['total_unique_clips'], 'cd=', ammo['cooldown_clips'], 'ret=', ammo['retired_clips'], flush=True)
        return
    if goal > ammo['safe_videos_now']:
        print(sku, day, f"[WF17C AMMO-CAP] scaling goal {goal} -> {ammo['safe_videos_now']}", flush=True)
        goal = int(ammo['safe_videos_now'])
    bank = [sorted((ROOT / 'products' / sku / 'shot_bank' / slot).glob('*.mp4')) for slot in SLOTS]
    print(sku, day, 'slots=', list(map(len, bank)), 'safeNow=', ammo['safe_videos_now'], 'virgin=', ammo['virgin_clips'], 'count=', len(counted), 'cap=', cap, 'target=', goal, 'dry=', dry)
    completed = 0
    for attempt in range(goal * 3):
        if completed >= goal:
            break
        if not active(read(RACE)) or now().strftime('%Y%m%d') != day:
            raise RuntimeError('Race or Vietnam day changed')
        plan = plan_next(sku, day, bank, history, names, global_ledger=clip_ledger.load_ledger())
        path = Path(plan['path'])
        history.append(plan)
        names.add(path.name)
        print(path.name, plan['persona'], plan['caption'], 'main=', Path(plan['clips'][1]).name, flush=True)
        if not dry:
            folder.mkdir(parents=True, exist_ok=True)
            render(plan)
            plan.update(auditor.audit(plan))
            if not plan['passed']:
                continue
            auditor.enqueue(plan)
        completed += 1
    if completed != goal:
        raise RuntimeError(f'Approved {completed}/{goal}')


def run(limit, dry):
    import wf17c_codex_auditor as auditor
    race = read(RACE)
    if not active(race):
        print('Race inactive; skipped')
        return 0
    day = now().strftime('%Y%m%d')
    if not dry and not auditor.slicer.is_local_4080_vlm_up():
        raise RuntimeError('4080 offline')
    failures = 0
    for sku in ANGLES:
        if sku not in race['battleground_skus']:
            continue
        try:
            run_sku(sku, day, limit, dry, auditor)
        except Exception as error:
            failures += 1
            print(sku, type(error).__name__, str(error), file=sys.stderr)
    return int(bool(failures))


if __name__ == '__main__':
    import msvcrt
    sys.modules['wf17c_codex_lane_factory'] = sys.modules[__name__]
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-per-sku', type=int, default=2, choices=range(6))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.dry_run:
        sys.exit(run(args.max_per_sku, True))
    TEMP.mkdir(parents=True, exist_ok=True)
    with (TEMP / 'production.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        sys.exit(run(args.max_per_sku, False))
