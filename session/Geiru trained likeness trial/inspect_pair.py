"""CPU-only review aids for the matched pair; run after rendering."""
from pathlib import Path
import json
import subprocess
from PIL import Image, ImageDraw

TRIAL = Path(__file__).resolve().parent
manifest = json.loads((TRIAL / 'pair-manifest.json').read_text())
frames = [0, 24, 48, 72, 96, 123]
sheet = Image.new('RGB', (2 * 390, 6 * 550), 'white')
draw = ImageDraw.Draw(sheet)
faces = Image.new('RGB', (3 * 290, 6 * 330), 'white')
face_draw = ImageDraw.Draw(faces)
face_crop = (220, 70, 510, 370)
with Image.open(TRIAL / 'matched-opening.png') as reference:
    reference_face = reference.resize((768, 1024)).crop(face_crop)
for row, frame in enumerate(frames):
    faces.paste(reference_face, (0, row * 330 + 30))
    face_draw.text((6, row * 330 + 8), 'Original opening (same crop)', fill='black')
for column, result in enumerate(manifest['results']):
    label = result['label']
    for row, frame in enumerate(frames):
        path = TRIAL / f'{label}-frame-{frame:03}.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', result['final'],
                        '-vf', f'select=eq(n\\,{frame})', '-frames:v', '1', str(path)],
                       check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        with Image.open(path) as im:
            sheet.paste(im.resize((384, 512)), (column * 390, row * 550 + 30))
            faces.paste(im.crop(face_crop), ((column + 1) * 290, row * 330 + 30))
        draw.text((column * 390 + 6, row * 550 + 8), f'{label} | frame {frame} | {frame / 24:.3f}s', fill='black')
        face_draw.text(((column + 1) * 290 + 6, row * 330 + 8), f'{label} | {frame / 24:.3f}s', fill='black')
    events = json.loads((TRIAL / (label + '-events.json')).read_text())
    executed = [e for e in events if e['type'] == 'executing']
    starts = {e['data']['node']: e['elapsed_seconds'] for e in executed}
    progress = [e for e in events if e['type'] == 'progress' and e['data'].get('node') == '8']
    step_ends = [e['elapsed_seconds'] for e in progress]
    result['sampler_node_seconds'] = starts.get('49', 0) - starts.get('8', 0)
    result['step_seconds'] = [round(t - (step_ends[i-1] if i else starts['8']), 3) for i, t in enumerate(step_ends)]
    result['node_start_seconds'] = starts
    logs = json.loads((TRIAL / (label + '-server-log.json')).read_text())
    result['patch_evidence'] = [r for r in logs if any(w in r['m'].lower() for w in (
        'patches attached', 'not loaded', 'lora key', 'error', 'exception', 'prompt executed'))]
    config = json.loads((TRIAL.parent / 'phone-config.json').read_text())
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request('http://127.0.0.1:8766/media/' + Path(result['final']).parent.name.replace(' ', '%20'),
        headers={'Tailscale-User-Login': config['login'], 'Range': 'bytes=0-1023'})
    with opener.open(req) as response:
        result['phone_local_range_check'] = {'status': response.status, 'content_type': response.headers.get('Content-Type'),
            'content_range': response.headers.get('Content-Range'), 'received_bytes': len(response.read())}
sheet.save(TRIAL / 'matched-review-sheet.jpg', quality=92)
faces.save(TRIAL / 'matched-face-review-sheet.jpg', quality=94)
(TRIAL / 'pair-review.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(json.dumps([{k:v for k,v in r.items() if k not in ('node_start_seconds','patch_evidence')} for r in manifest['results']], indent=2))
