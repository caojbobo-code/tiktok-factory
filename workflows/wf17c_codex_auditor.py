"""Local-only review and recoverable, queue-last publication for WF17C."""
import importlib
import json
import math
import os
import re
import subprocess
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import wf17c_codex_lane_factory as factory
from wf17c_codex_lane_factory import ROOT, FF, CLOTH, PAD, BROW, ledger, clip_ledger, read, save, digest

gate = importlib.import_module('engine.07_output_auditor_agent')
slicer = gate._load_slicer()
EXPECTED = {CLOTH: 'single layer silver mesh dishcloth (10/19K, 20/34K, 50/65K)',
            PAD: 'gray cleaning pad with green core (1/17.9K, 2/37K, 3/49K)',
            BROW: 'lavender dual-ended eyebrow razor, not a pencil or pink razor (1/17K, 2/32K)'}


def offline(*args, **kwargs):
    raise RuntimeError('Local review unavailable; cloud fallback disabled')


def audit(plan):
    path = Path(plan['path'])
    sku = plan['sku']
    product = ROOT / 'products' / sku
    checksum = digest(path)
    log = subprocess.run([FF, '-hide_banner', '-i', str(path), '-vf', "scale=320:-2,select='gt(scene,0.32)',showinfo",
                          '-af', 'loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json', '-f', 'null', '-'],
                         stderr=subprocess.PIPE, check=True, timeout=100).stderr.decode('utf8', 'replace')
    duration = gate._probe_duration(FF, path)
    scenes = 1 + len(re.findall(r'Parsed_showinfo.*pts_time:', log))
    avg = duration / max(scenes, len(plan['shots']))
    loudness = float(re.search(r'"input_i"\s*:\s*"([^"]+)"', log)[1])
    resolution = re.search(r'Video: h264[^\n]*?\b(\d{3,5}x\d{3,5})\b', log)[1]
    contact = path.with_suffix('.audit.jpg')
    rows = math.ceil(duration / 5)
    subprocess.run([FF, '-v', 'error', '-y', '-i', str(path), '-vf',
                    f'fps=1,scale=270:480,tile=5x{rows}', '-frames:v', '1', '-q:v', '2', str(contact)],
                   check=True, timeout=90)
    prompt = (f"Review a 1fps Vietnamese shopping video sheet. Ignore unused trailing grid cells. Expected {EXPECTED[sku]}. "
              f"Narration: {plan['text']} Reject mismatched visual evidence, wrong products, inaccurate prices, "
              "discontinuous demos, hard-sell cards, watermarks, foreign or illegible subtitles, black frames or distorted hands. "
              "Return JSON only: score integer 0-100, pass boolean, reason string.")
    with Image.open(contact) as sheet:
        visual, _ = slicer.call_local_4080_vlm_json(prompt, [slicer.img_to_b64(sheet.convert('RGB'), 1350, 85)])
    with Image.open(product / 'product_identity.png') as identity, patch.object(slicer, '_call_vlm_json', offline), \
            patch.dict(os.environ, AUDIT_LOCAL_ONLY='1', AUDIT_FORCE_CLOUD='0'):
        result = gate._audit_one_video(path, plan, identity, read(product / 'product_profile.json'), slicer, {})
    score = min(int(visual['score']), result['score'])
    threshold = max(85, read(factory.QUOTA)['quality_gate']['min_07b_score'])
    passed = (visual.get('pass') is True and result['status'] == 'approved' and not result['bad_frames']
              and threshold <= score <= 100 and avg >= 3.5 and abs(loudness + 14) <= .5
              and resolution == '720x1280' and abs(duration - plan['duration']) < .2)
    blocked = [plan['shots'][round((frame - 1) * 4 / 5)]['key'] for frame in result['bad_frames'] if 1 <= frame <= 6]
    record = dict(plan, sha256=checksum, resolution=resolution, contact_sheet=str(contact), measured_duration=duration,
                  scenes=scenes, avg=round(avg, 2), lufs=loudness, visual=visual, gate=result, score=score,
                  passed=passed, blocked=blocked)
    save(path.with_suffix('.json'), record)
    print(path.name, score, 'avg=', avg, 'LUFS=', loudness, 'passed=', passed, visual.get('reason'), flush=True)
    return record


def reserve(record, name):
    before = ledger.LEDGER_PATH.read_bytes()
    entries = json.loads(before)['entries']
    prior = [entry for entry in entries if entry.get('video_file') == name]
    if prior:
        if prior[-1]['caption_vi'] != record['caption']:
            raise RuntimeError('Caption mismatch')
        return
    if not ledger.check_caption_unique(record['sku'], record['caption'])[0]:
        raise RuntimeError('Duplicate caption')
    with patch.object(ledger, 'load_ledger', lambda: json.loads(before)), \
            patch.object(ledger, 'save_ledger', lambda data: save(ledger.LEDGER_PATH, data, before)):
        ledger.reserve_caption(record['sku'], name, record['caption'], record['topic'], 'wf17c')


def enqueue(record):
    path = Path(record['path'])
    if not record['passed'] or record['score'] < 85 or digest(path) != record['sha256']:
        raise RuntimeError('Unapproved or changed video')
    race_bytes = factory.RACE.read_bytes()
    race = json.loads(race_bytes)
    if not factory.active(race) or record['day'] != factory.now().strftime('%Y%m%d'):
        raise RuntimeError('Inactive race or stale day')
    reserve(record, path.name)
    registered = race['lanes'][factory.LANE]['registered_files']
    if path.name not in registered:
        registered.append(path.name)
        save(factory.RACE, race, race_bytes)
    queue_bytes = factory.QUEUE.read_bytes()
    queue = json.loads(queue_bytes)
    if not any(item.get('file') == path.name for item in queue['items']):
        queue['items'].append(dict(sku=record['sku'], file=path.name, path=str(path), status='ready_to_upload',
                                   lane=factory.LANE, source='wf17c_codex_lane_factory', caption_vi=record['caption'],
                                   caption_zh=record['topic'], audit_score=record['score'],
                                   grade='S' if record['score'] >= 90 else 'A',
                                   added_at=factory.now().strftime('%Y-%m-%d %H:%M:%S')))
        save(factory.QUEUE, queue, queue_bytes)
    clip_ledger.record_video_usage(record['sku'], factory.LANE, path.name, list(zip(factory.SLOTS, record['clips'])))
    if (path.name not in read(factory.RACE)['lanes'][factory.LANE]['registered_files']
            or not any(item.get('file') == path.name and item.get('lane') == factory.LANE for item in read(factory.QUEUE)['items'])
            or not any(entry.get('video_file') == path.name and entry['caption_vi'] == record['caption']
                       for entry in read(ledger.LEDGER_PATH)['entries'])):
        raise RuntimeError('Publication readback failed')
