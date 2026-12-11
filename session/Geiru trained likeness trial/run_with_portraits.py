"""One production triprism_her shot with two existing labeled portraits."""
from pathlib import Path
import asyncio
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
import time
import urllib.request

TRIAL = Path(__file__).resolve().parent
ROOT = TRIAL.parent.parent
sys.path.insert(0, str(ROOT))
import geiru_app_engine as engine
from geiru_project import begin_take, finish_take, load_timeline
from geiru_references import ReferenceSet
from run_matched_pair import render, save, probe

LABEL = 'C-trained-with-portraits'
pair = json.loads((TRIAL / 'pair-manifest.json').read_text())
originals = (ROOT / 'identity-presets' / 'Her in daylight - IMG_0976.png',
             ROOT / 'identity-presets' / 'Her alternate angle - IMG_5299.png')
selection = ReferenceSet('her', pictures=originals, picture_roles=('her', 'her'))
engine.check_server(engine.api('/system_stats'))
assert engine.queue_idle()
engine.wait_for_gpu()
assert engine.queue_idle(base='http://127.0.0.1:8212')
start = time.perf_counter()
take = begin_take(Path(pair['input']), references=selection, audio_mode='silent', model='triprism_her')
assert take.references.picture_roles == ('her', 'her')
assert all(path.is_relative_to(ROOT / 'input' / 'Geiru projects') for path in take.references.pictures)
assert hashlib.sha256(take.reference.read_bytes()).hexdigest() == pair['input_sha256']
prompt = engine.native_prompt(pair['action'], take.references, audio_mode='silent', anchor_opening=take.anchor_opening)
(TRIAL / (LABEL + '-native-prompt.txt')).write_text(prompt, encoding='utf-8')
graph = engine.build_graph(take, pair['raw_frames'], prompt, pair['seed'])
assert graph['17']['inputs']['steps'] == 8
assert graph['her_identity_lora']['inputs']['strength_model'] == .8
assert len([k for k in graph['27']['inputs'] if k.startswith('ref_images.ref_image_')]) == 3
save(LABEL + '-graph.json', graph)
logs_before = engine.api('/internal/logs/raw').get('entries', [])
cutoff = logs_before[-1]['t'] if logs_before else ''
save(LABEL + '-prepared.json', {'source': pair['input'], 'reference': str(take.reference),
    'original_portraits': list(map(str, originals)), 'managed_references': take.references.to_dict(),
    'seed': pair['seed'], 'frames': pair['raw_frames'], 'folder': str(take.folder), 'model': take.model})
try:
    history, native_seconds, events = asyncio.run(render(graph, LABEL))
except Exception:
    save(LABEL + '-failure-log.json', engine.api('/internal/logs/raw'))
    raise
cut = engine._find_output(history, '102', '.mp4')
latent = engine._find_output(history, '95', '.safetensors')
assembly_start = time.perf_counter()
final = Path(finish_take(take, cut, latent, pair['raw_frames']))
assembly_seconds = time.perf_counter() - assembly_start
total_seconds = time.perf_counter() - start
info = probe(final)
video = next(s for s in info['streams'] if s['codec_type'] == 'video')
assert int(video['nb_read_frames']) == 124 and video['avg_frame_rate'] == '24/1'
assert (video['width'], video['height']) == (768, 1024)
assert not any(s['codec_type'] == 'audio' for s in info['streams'])
subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(final), '-f', 'null', '-'],
               check=True, creationflags=subprocess.CREATE_NO_WINDOW)
assert load_timeline(final).model == 'triprism_her'
save(LABEL + '-probe.json', info)
logs = [r for r in engine.api('/internal/logs/raw').get('entries', []) if r['t'] > cutoff]
save(LABEL + '-server-log.json', logs)
(TRIAL / (LABEL + '-server-log.txt')).write_text(''.join(r['m'] for r in logs), encoding='utf-8')
output = TRIAL / (LABEL + '.mp4')
shutil.copyfile(final, output)
config = json.loads((ROOT / 'session' / 'phone-config.json').read_text())
path = '/media/' + take.folder.name.replace(' ', '%20')
req = urllib.request.Request('http://127.0.0.1:8766' + path,
    headers={'Tailscale-User-Login': config['login'], 'Range': 'bytes=0-1023'})
with engine.LOCAL.open(req) as response:
    range_check = {'status': response.status, 'content_type': response.headers.get('Content-Type'),
        'content_range': response.headers.get('Content-Range'), 'received_bytes': len(response.read())}
executing = {e['data']['node']: e['elapsed_seconds'] for e in events if e['type'] == 'executing'}
step_ends = [e['elapsed_seconds'] for e in events if e['type'] == 'progress' and e['data'].get('node') == '8']
receipt = {'label': LABEL, 'final': str(final), 'trial_copy': str(output), 'model': take.model,
    'seed': pair['seed'], 'raw_frames': 141, 'usable_frames': 124, 'fps': 24, 'audio_mode': 'silent',
    'original_portraits': list(map(str, originals)), 'managed_references': take.references.to_dict(),
    'native_seconds_including_load_and_mux': native_seconds, 'assembly_export_seconds': assembly_seconds,
    'total_seconds_including_reference_snapshot_through_assembly': total_seconds,
    'sampler_node_seconds': executing['49'] - executing['8'], 'node_start_seconds': executing,
    'step_seconds': [round(t - (step_ends[i-1] if i else executing['8']), 3) for i, t in enumerate(step_ends)],
    'phone_url': 'https://' + config['authority'] + path, 'phone_local_range_check': range_check,
    'sha256': hashlib.sha256(final.read_bytes()).hexdigest(),
    'comparison_note': 'Same action, seed, opening, native canvas and model as B; normal native prompt adds Picture 2/3 identity labels for the two extra portraits. C follows model unload and includes cold loading, so total is not a pure cost of extra references.',
    'patch_evidence': [r for r in logs if any(w in r['m'].lower() for w in ('patches attached', 'not loaded', 'lora key', 'error', 'exception', 'prompt executed'))]}
save(LABEL + '-receipt.json', receipt)
if engine.queue_idle():
    engine.api('/free', {'unload_models': True, 'free_memory': True})
print('C COMPLETE GPU FREE', json.dumps(receipt), flush=True)
