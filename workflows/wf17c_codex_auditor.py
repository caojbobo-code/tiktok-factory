import hashlib
import importlib
import json
import os
import re
import subprocess
from pathlib import Path

from PIL import Image
from wf17c_codex_lane_factory import ROOT, TEMP, FF, PLANS, CUTS, read, save
from wf17c_codex_lane_factory import CLOTH, PAD, BROW
from engine import caption_dedup_ledger as ledger
from datetime import datetime
import argparse

gate = importlib.import_module('engine.07_output_auditor_agent')
slicer = gate._load_slicer()


def audit(slot):
    os.environ['AUDIT_LOCAL_ONLY'] = '1'
    meta = read(TEMP / slot / 'render.json')
    path = Path(meta['path'])
    product = path.parent.parent
    report = path.parent / 'codex_audit_report.json'
    records = read(report) if report.exists() else {}
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    sku = PLANS[slot][0]
    if path != ROOT / 'products' / sku / 'codex_lane_v1' / f'laneB_codex_{sku}_{slot}.mp4':
        raise ValueError(path)
    log = subprocess.run([FF,'-hide_banner','-i',str(path),'-vf',"scale=320:-2,select='gt(scene,0.32)',showinfo",'-af','loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json','-f','null','-'], stderr=subprocess.PIPE,check=True).stderr.decode('utf8','replace')
    duration = gate._probe_duration(FF,path)
    scenes = 1 + len(re.findall(r'Parsed_showinfo.*pts_time:',log))
    avg = duration / max(scenes,len(CUTS[slot]))
    loudness = float(re.search(r'"input_i"\s*:\s*"([^"]+)"',log)[1])
    contact = path.with_suffix('.audit.jpg')
    subprocess.run([FF, '-v', 'error', '-y', '-i', str(path), '-vf',
                    f'fps=6/{duration},scale=360:640,tile=3x2', '-frames:v', '1',
                    '-q:v', '2', str(contact)], check=True)
    sheet = Image.open(contact).convert('RGB')
    expected = {CLOTH: 'silver mesh dishcloth', PAD: 'gray cleaning pad with green core', BROW: 'lavender dual-ended eyebrow razor, not a pencil or pink razor'}[sku]
    prompt = ('Review six frames from a Vietnamese shopping video. Expected topic: '+PLANS[slot][2]+'. Reject wrong product, expected '+expected+', foreign or embedded source subtitles, video watermarks (ignore physical product print and timestamps), no relevant demo, or unreadable overlays. Our yellow Vietnamese title and white Vietnamese subtitles are intended. Return only JSON with score integer 0-100, pass boolean, reason string.')
    visual, usage = slicer.call_local_4080_vlm_json(prompt,[slicer.img_to_b64(sheet,900,85)])
    with Image.open(product/'product_identity.png') as identity:
        result = gate._audit_one_video(path,meta,identity,read(product/'product_profile.json'),slicer,{})
    score = min(int(visual['score']),result['score'])
    passed = (visual.get('pass') is True and result['status']=='approved' and not result['bad_frames'] and 85 <= score <= 100 and avg >= 3.5 and abs(loudness+14)<=.5 and 'Video: h264' in log and '720x1280' in log)
    resolution = re.search(r'Video: h264[^\n]*?\b(\d{3,5}x\d{3,5})\b', log)[1]
    passed = passed and resolution == '720x1280' and (15 <= duration <= 22 if sku == BROW else 26 <= duration <= 42)
    record = dict(**meta,sha256=digest,resolution=resolution,contact_sheet=str(contact),shots=max(scenes,len(CUTS[slot])),duration=duration,scenes=scenes,avg=round(avg,2),lufs=loudness,visual=visual,gate=result,score=score,passed=passed)
    records[path.name] = record
    save(report, records)
    print(slot,duration,scenes,avg,loudness,visual,result['score'],result['reason_zh'],passed,flush=True)
    return record


def enqueue(results):
    queue_path = ROOT / 'config/gmvmax_publish_queue.json'
    race_path = ROOT / 'config/ab_lane_horse_race.json'
    race = read(race_path)
    lane = race['lanes']['lane_b_codex']
    if race['status'] != 'ACTIVE' or lane['status'] != 'ACTIVE':
        raise RuntimeError('Race inactive')
    queue = read(queue_path)
    original = list(queue['items'])
    existing = {item['file'] for item in original}
    for slot, record in results.items():
        if not record['passed']:
            continue
        path = Path(record['path'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise RuntimeError('Video changed after review')
        sku, _, title, translation, _ = PLANS[slot]
        caption = title + ' #kimcathome'
        if path.name not in existing:
            prior = [entry for entry in read(ledger.LEDGER_PATH)['entries'] if entry.get('video_file') == path.name]
            if prior:
                if prior[-1]['caption_vi'] != caption:
                    raise RuntimeError(path.name)
            elif ledger.check_caption_unique(sku, caption)[0]:
                ledger.reserve_caption(sku, path.name, caption, translation, slot)
            else:
                raise RuntimeError('Duplicate caption: ' + slot)
            queue['items'].append(dict(
                sku=sku, file=path.name, path=str(path), status='ready_to_upload',
                lane='lane_b_codex', source='wf17c_codex_lane_factory',
                caption_vi=caption, caption_zh=translation, audit_score=record['score'],
                grade='S' if record['score'] >= 90 else 'A',
                added_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        if path.name not in lane['registered_files']:
            lane['registered_files'].append(path.name)
    if read(queue_path)['items'] != original:
        raise RuntimeError('Queue changed during review')
    save(race_path, race)
    save(queue_path, queue)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--enqueue', action='store_true')
    args = parser.parse_args()
    results = {slot: audit(slot) for slot in PLANS}
    if args.enqueue:
        enqueue(results)
