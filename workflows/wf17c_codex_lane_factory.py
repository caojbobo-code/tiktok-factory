'''Independent wave-one production for lane B.'''
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import textwrap

TEMP = Path('D:/CodexData/Temp/wf17c')
FF = shutil.which('ffmpeg') or imageio_ffmpeg.get_ffmpeg_exe()
CLOTH, PAD, BROW = 'dishcloth_zero_vn', 'bathroom_magic_eraser_vn', 'eyebrow_razor_fulltest'
PLANS = {
    '01_pan': (CLOTH, 'vn_saigon_mom', 'Chà đáy chảo, sao mình lại gấp khăn?', '刷锅底为什么把布折起来？',
        'Đáy chảo bám thế này, bạn thường ngâm hay chà luôn? Mình thì làm ướt trước, rồi gấp miếng khăn lại cho vừa lòng bàn tay. Khăn lưới bạc này chỉ có một lớp thôi nha. Gấp lại thì dễ cầm hơn, nhất là lúc đưa tay vòng quanh thành chảo. Mình chà từng vùng nhỏ, chỗ nào còn bám thì ngâm thêm, không cần cố ghì tay. Nhớ xem chất liệu chảo có hợp không nhé. Muốn thử trước thì trong giỏ có gói mười miếng, mười chín nghìn.'),
    '02_foam': (CLOTH, 'vn_saigon_bestie', 'Một lớp lưới thôi, lúc có bọt trông thế nào?', '单层银丝网起泡后什么样？',
        'Nhìn lớp bọt này nè, đố bạn đoán bên dưới là khăn gì? Là miếng lưới bạc một lớp đó. Mình thích nhất là lúc mở ra, nhìn thấy rõ từng mắt lưới nhỏ xíu. Lúc rửa thì cứ gấp gọn theo tay, xoay cái đĩa tới đâu mình rửa tới đó. Rửa xong nhớ xả lại cả hai mặt khăn, giũ ra rồi treo lên cho ráo. Nhà bạn hay thay khăn rửa chén không? Nếu muốn chia ra dùng dần thì gói hai mươi miếng là ba mươi tư nghìn nha.'),
    '03_glass': (PAD, 'vn_husband_tester', 'Đứng sau tấm kính mới thấy rõ vệt vừa lau', '站在玻璃后面看擦过的地方',
        'Đứng bên này nhìn qua kính, bạn thấy mấy đốm trắng không? Đừng lau hết một lượt, cứ thử một góc nhỏ trước đã. Nhìn theo đường tay đi nè, chỗ vừa lau với phần bên cạnh có khác nhau không? Muốn nhìn rõ hơn thì đổi góc, để ánh sáng chiếu nghiêng qua mặt kính. Đây là miếng mình đang nói tới, phần giữa màu xanh, hai bên màu xám. Nhớ thử ở góc khuất trước khi dùng nhé. Trong giỏ có một miếng giá hai mươi hai nghìn.'),
    '04_tap': (PAD, 'vn_saigon_mom', 'Vệt nước quanh vòi, nhìn nghiêng mới thấy', '侧着看才发现龙头周围的水痕',
        'Có ai vừa rửa tay xong là thấy mấy vệt nước quanh vòi giống mình không? Cái chỗ cong cong này mới khó lau nè. Mình cầm sát cạnh miếng chà, đưa nhẹ theo đường cong, rồi nhìn nghiêng xem còn vệt nào không. Nhìn gần mới thấy phần màu xanh nằm giữa hai mặt xám. Với bề mặt dễ trầy thì nhớ thử ở chỗ khuất trước nha. Mình thích để riêng một miếng cho lavabo, một miếng cho kính. Hai miếng trong giỏ giá ba mươi bảy nghìn.'),
    '05_tail': (BROW, 'vn_genz_beauty', 'Đuôi mày hơi rối? Nhìn gần rồi hãy quyết định tỉa', '眉尾有点乱？靠近看再决定怎么修',
        'Đuôi mày hơi rối mà bạn vẫn muốn giữ dáng tự nhiên hả? Mình chỉ để ý mấy sợi mọc lẻ ở ngoài đường chân mày thôi. Lâu lâu phải nhìn lại cả khuôn mặt, chứ soi gần quá dễ tỉa quá tay lắm. Cây dao tỉa mày màu tím nhạt này trong giỏ là mười bảy nghìn một cây nha.'),
    '06_pair': (BROW, 'vn_genz_beauty', 'Một cây hai đầu, bạn hay dùng đầu nào hơn?', '一支双头，你更常用哪一头？',
        'Ủa, nhìn nhỏ vậy mà có tới hai đầu luôn hả? Đúng rồi, đây là dao tỉa chân mày màu tím nhạt nè. Mình thích giữ nguyên phần đầu mày, chỉ dọn mấy sợi lẻ cho đường mày nhìn gọn hơn thôi. Còn bạn thích dáng ngang hay hơi cong? Nếu mua chung với bạn thân thì hai cây là ba mươi hai nghìn nha.'),
}


DETAILS = {
    '01_pan': ('Mình chà từng', 'Bạn để ý phần mép khăn nha, mình giữ mép ở phía trong để lúc xoay tay khăn không bị bung ra. Mình chà từng'),
    '02_foam': ('Rửa xong', 'Có hôm bọt nhiều quá, mình mở miếng khăn ra xem có vụn thức ăn nào còn mắc trong lưới không. Rửa xong'),
    '03_glass': ('Nhớ thử', 'Cầm ngang lên là thấy rõ độ dày của miếng chà. Mình để riêng miếng lau kính, không dùng chung với đồ rửa chén. Nhớ thử'),
    '04_tap': ('Với bề mặt', 'Lúc lấy ra khỏi gói mình cứ tưởng phải cắt nhỏ, ai dè nguyên miếng cũng vừa tay. Cạnh ngắn thì dễ xoay trở hơn. Với bề mặt'),
}
for key, change in DETAILS.items():
    PLANS[key] = (*PLANS[key][:-1], PLANS[key][-1].replace(*change))


def save(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def voice(slot):
    sku, persona, title, _, text = PLANS[slot]
    if re.search(r'100\s*%|vĩnh viễn|tuyệt đối|(?:2|hai) lớp|[\u0e00-\u0e7f\u3400-\u9fff]', title + text, re.I):
        raise ValueError(slot)
    folder = TEMP / slot
    folder.mkdir(parents=True, exist_ok=True)
    audio = folder / (hashlib.sha256((persona + text).encode()).hexdigest()[:16] + '.wav')
    record = audio.with_suffix('.json')
    if not (audio.exists() and record.exists() and read(record)['engine'].startswith('gemini-3.8-flash-lite-tts:vi-vn-')):
        raise RuntimeError('Missing native cache: ' + slot)
    meta = read(record)
    print(slot, meta['engine'], meta['duration_s'], flush=True)
    if not meta['engine'].startswith('gemini-3.8-flash-lite-tts:vi-vn-') or meta['persona_id'] != persona:
        raise RuntimeError('Unexpected voice: ' + slot)
    return audio, meta


CUTS = dict(zip(PLANS, [[36,21,37,25,29],[20,21,22,25,29],[9,8,6,3,2],[13,14,15,3,2],[44,45,47],[30,39,40]]))


def render(slot):
    sku, persona, title, _, text = PLANS[slot]
    audio, meta = voice(slot)
    folder = ROOT / 'products' / sku / 'codex_lane_v1'
    folder.mkdir(exist_ok=True)
    output = folder / f'laneB_codex_{sku}_{slot}.mp4'
    bank = read(TEMP / f'{(CLOTH, PAD, BROW).index(sku)}.json')
    if slot == '04_tap':
        bank.extend([[f'products/{PAD}/raw_videos/fm_viral_7700622397937847572.mp4', 6]] * 3)
    shots = [bank[index] for index in CUTS[slot]]
    duration = 16 if sku == BROW else 26.5
    length = duration / len(shots)
    words = text.split()
    captions = []
    def stamp(pos):
        return f'00:00:{pos*duration/len(words):06.3f}'.replace('.', ',')
    for start in range(0, len(words), 9):
        end = min(len(words), start + 9)
        line = textwrap.fill(' '.join(words[start:end]), 24)
        captions.append(f'{len(captions)+1}\n{stamp(start)} --> {stamp(end)}\n{line}\n')
    (audio.parent / 'voice.srt').write_text('\n'.join(captions), encoding='utf8')
    (audio.parent / 'title.srt').write_text('1\n00:00:00,100 --> 00:00:03,600\n'+textwrap.fill(title, 25)+'\n', encoding='utf8')
    args = [FF, '-v', 'error', '-y', '-filter_complex_threads', '3']
    filters = []
    for index, (source, available) in enumerate(shots):
        take = min(length, available-.12)
        start = [0, 9, 37][index] if slot == '04_tap' and index < 3 else 0
        if slot == '03_glass' and index == 2:
            start = 1.25
            take -= start
        args.extend(['-threads','2','-ss',str(start),'-t',str(take),'-i',str(ROOT/source)])
        filters.append(f'[{index}:v]setpts=(PTS-STARTPTS)*{length/take},fps=30,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.2,trim=duration={length}[v{index}]')
        if slot == '04_tap' and index < 3:
            filters[-1] = filters[-1].replace('fps=30,', 'fps=30,crop=iw*0.75:ih*0.75:iw*0.125:ih*0.25,')
    chain = ''.join(f'[v{index}]' for index in range(len(shots)))
    filters.append(chain+f"concat=n={len(shots)}:v=1:a=0,subtitles=title.srt:force_style='Fontname=Arial,Fontsize=14,Bold=1,Alignment=8,MarginV=35,PrimaryColour=&H99FFFF,Outline=1',subtitles=voice.srt:force_style='Fontname=Arial,Fontsize=12,Bold=1,MarginV=62,Outline=1'[out]")
    filters[-1] = filters[-1].replace('Alignment=8', 'Alignment=6')
    temp = audio.parent / 'render.mp4'
    subprocess.run(args+['-i',str(audio),'-filter_complex',';'.join(filters),'-map','[out]','-map',f'{len(shots)}:a','-af',f"atempo={meta['duration_s']/(duration-.25)},apad=pad_dur=0.5,loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000",'-t',str(duration),'-c:a','aac','-c:v','h264_nvenc','-preset','p4','-cq','19','-movflags','+faststart',str(temp)], cwd=audio.parent, check=True)
    corrected = audio.parent / 'normalized.mp4'
    subprocess.run([FF,'-v','error','-y','-i',str(temp),'-c:v','copy','-af','volume=0.58dB','-c:a','aac','-movflags','+faststart',str(corrected)],check=True)
    corrected.replace(output)
    save(audio.parent/'render.json',dict(clips=[source for source, seconds in shots],voice=meta,path=str(output)))
    print(output,flush=True)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-per-sku', type=int, default=2)
    limit = parser.parse_args().max_per_sku
    slots = [slot for index, slot in enumerate(PLANS) if index%2 < limit]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(render, slots))
