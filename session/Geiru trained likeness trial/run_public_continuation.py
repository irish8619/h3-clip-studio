"""One CLI continuation with inherited model, references and silence."""
from pathlib import Path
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
from geiru_project import load_timeline

def save(name, data):
    (TRIAL / name).write_text(json.dumps(data, indent=2), encoding='utf-8')

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

parent = Path(json.loads((TRIAL / 'C-trained-with-portraits-receipt.json').read_text())['final'])
timeline = load_timeline(parent)
assert timeline.model == 'triprism_her' and timeline.audio_mode == 'silent'
assert len(timeline.references.pictures) == 2 and timeline.references.picture_roles == ('her', 'her')
assert timeline.shot_number == 1 and timeline.frames == 124
parent_hashes = {str(p): sha(p) for p in (parent, parent.with_suffix('.geiru.json'), timeline.last_latent)}
engine.check_server(engine.api('/system_stats'))
assert engine.queue_idle() and engine.queue_idle(base='http://127.0.0.1:8212')
jobs = json.loads((ROOT / 'session' / 'web-jobs' / 'queue.json').read_text())['jobs']
assert not any(j['status'] in ('queued', 'waiting', 'running', 'pausing') for j in jobs)
engine.wait_for_gpu()
history_before = set(engine.api('/history'))
seed = 102602068207
command = [sys.executable, '-u', str(ROOT / 'geiru_app_engine.py'), 'render', '--source', str(parent),
           '--frames', '141', '--prompts-file', str(TRIAL / 'D-continuation-prompt.txt'), '--seed', str(seed)]
assert not any(flag in command for flag in ('--model', '--references-file', '--audio-mode', '--reduce-voices'))
save('D-continuation-command.json', {'argv': command, 'started': dt.datetime.now().astimezone().isoformat(),
    'parent_hashes_before': parent_hashes, 'preflight_jobs': [(j['id'], j['status']) for j in jobs]})
start = time.perf_counter()
lines = []
output = None
with (TRIAL / 'D-continuation-cli.log').open('w', encoding='utf-8') as log:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding='utf-8', errors='replace', cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
    for line in process.stdout:
        log.write(line)
        log.flush()
        elapsed = time.perf_counter() - start
        lines.append({'elapsed_seconds': elapsed, 'line': line.rstrip()})
        print(round(elapsed, 3), line.rstrip(), flush=True)
        if line.startswith('OUTPUT '):
            output = Path(line.removeprefix('OUTPUT ').strip())
    code = process.wait()
total_seconds = time.perf_counter() - start
save('D-continuation-cli-events.json', lines)
save('D-continuation-exit.json', {'exit_code': code, 'total_cli_seconds_including_export': total_seconds,
    'output': str(output) if output else None})
assert code == 0 and output and output.is_file(), 'CLI failed; no second shot will be enqueued.'
state = load_timeline(output)
assert output != parent and output.parent != parent.parent
assert state.model == timeline.model and state.audio_mode == timeline.audio_mode
assert state.references == timeline.references and state.reference == timeline.reference
assert state.shot_number == 2 and state.frames == 226 and not state.full_tail
assert all(sha(p) == value for p, value in parent_hashes.items())
history = engine.api('/history')
new = {k:v for k,v in history.items() if k not in history_before}
own = {k:v for k,v in new.items() if v['prompt'][2].get('13', {}).get('inputs', {}).get('noise_seed') == seed}
assert len(own) == 1
save('D-continuation-history.json', own)
record = next(iter(own.values()))
graph = record['prompt'][2]
save('D-continuation-graph.json', graph)
assert graph['her_identity_lora']['inputs']['strength_model'] == .8
assert 'ohwx woman' in graph['77']['inputs']['prompt'].casefold()
assert len([k for k in graph['27']['inputs'] if k.startswith('ref_images.ref_image_')]) == 3
assert graph['17']['inputs']['steps'] == 8 and 'audio' not in graph['102']['inputs']
probe_start = time.perf_counter()
info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-show_streams',
    '-show_format', '-of', 'json', str(output)], creationflags=subprocess.CREATE_NO_WINDOW))
video = next(s for s in info['streams'] if s['codec_type'] == 'video')
assert int(video['nb_read_frames']) == 226 and video['avg_frame_rate'] == '24/1'
assert (video['width'], video['height']) == (768, 1024)
assert not any(s['codec_type'] == 'audio' for s in info['streams'])
subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(output), '-f', 'null', '-'],
    check=True, creationflags=subprocess.CREATE_NO_WINDOW)
verification_seconds = time.perf_counter() - probe_start
save('D-continuation-probe.json', info)
shutil.copyfile(output, TRIAL / 'D-C-with-continuation.mp4')
config = json.loads((ROOT / 'session' / 'phone-config.json').read_text())
path = '/media/' + output.parent.name.replace(' ', '%20')
request = urllib.request.Request('http://127.0.0.1:8766' + path,
    headers={'Tailscale-User-Login': config['login'], 'Range': 'bytes=0-1023'})
with engine.LOCAL.open(request) as response:
    range_check = {'status': response.status, 'content_type': response.headers.get('Content-Type'),
        'content_range': response.headers.get('Content-Range'), 'received_bytes': len(response.read())}
logs = engine.api('/internal/logs/raw')
save('D-continuation-server-log.json', logs)
receipt = {'label': 'D-C-with-continuation', 'parent': str(parent), 'final': str(output),
    'trial_copy': str(TRIAL / 'D-C-with-continuation.mp4'), 'seed': seed,
    'cli_argv': command, 'exit_code': code, 'total_cli_seconds_including_export': total_seconds,
    'verification_seconds': verification_seconds, 'inherited_model': state.model, 'inherited_audio_mode': state.audio_mode,
    'inherited_references': state.references.to_dict(), 'shot_number': state.shot_number,
    'parent_frames': 124, 'new_native_frames': 141, 'added_usable_frames': 102, 'output_frames': 226,
    'fps': 24, 'duration_seconds': video['duration'], 'join_frame_index': 124,
    'phone_url': 'https://' + config['authority'] + path, 'phone_local_range_check': range_check,
    'parent_hashes_unchanged': True, 'sha256': sha(output), 'queue_after': engine.api('/queue'),
    'automatic_trigger_verified': 'ohwx woman' in graph['77']['inputs']['prompt'].casefold(),
    'engine_settings': json.loads((output.parent / 'engine-settings.json').read_text())}
save('D-continuation-receipt.json', receipt)
print('CONTINUATION COMPLETE GPU FREE', json.dumps(receipt), flush=True)
