"""Bounded real TriPRISM A/B; no product files, drafts or job queues edited."""
from pathlib import Path
import asyncio
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(r'D:\AI\H3 Clip Studio')
TRIAL = ROOT / 'session' / 'Geiru trained likeness trial'
sys.path.insert(0, str(ROOT))
import geiru_app_engine as engine
from geiru_project import Take, finish_take
from geiru_references import ReferenceSet
from PIL import Image
import aiohttp

ADAPTER = 'Her H3 Ref2VA 100 102602dd.safetensors'
SEED = 102602068206
FRAMES = 141
ACTION = ('ohwx woman. She turns slightly to her right, raises one open hand in a small wave, '
          'lowers it and looks back toward the camera.')

def save(name, data):
    (TRIAL / name).write_text(json.dumps(data, indent=2), encoding='utf-8')

def probe(path):
    cmd = ['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', str(path)]
    return json.loads(subprocess.check_output(cmd, creationflags=subprocess.CREATE_NO_WINDOW))

async def render(graph, label):
    events = []
    client = str(uuid.uuid4())
    start = time.perf_counter()
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect('ws://127.0.0.1:8206/ws?clientId=' + client) as ws:
            answer = engine.api('/prompt', {'prompt': graph, 'client_id': client,
                'extra_data': {'extra_pnginfo': {'workflow': {'extra': {
                    'VHS_MetadataImage': False, 'VHS_KeepIntermediate': False}}}}})
            save(label + '-submission.json', answer)
            if answer.get('node_errors') or not answer.get('prompt_id'):
                raise RuntimeError(answer)
            prompt_id = answer['prompt_id']
            print(label, 'PROMPT', prompt_id, flush=True)
            last_poll = 0.
            while True:
                try:
                    message = await ws.receive(timeout=2)
                    if message.type == aiohttp.WSMsgType.TEXT:
                        event = json.loads(message.data)
                        data = event.get('data', {})
                        if data.get('prompt_id') in (None, prompt_id) and event['type'] != 'status':
                            event['elapsed_seconds'] = time.perf_counter() - start
                            events.append(event)
                            if event['type'] in ('executing', 'progress', 'execution_error'):
                                print(label, round(event['elapsed_seconds'], 2), event['type'],
                                      str(data)[:450], flush=True)
                            if event['type'] in ('execution_error', 'execution_interrupted'):
                                save(label + '-events.json', events)
                                raise RuntimeError(data)
                except asyncio.TimeoutError:
                    pass
                if time.perf_counter() - last_poll > 2:
                    last_poll = time.perf_counter()
                    history = engine.api('/history/' + prompt_id).get(prompt_id)
                    if history:
                        save(label + '-history.json', history)
                        if history.get('status', {}).get('status_str') == 'error':
                            raise RuntimeError(history['status'])
                        if history.get('status', {}).get('completed'):
                            save(label + '-events.json', events)
                            return history, time.perf_counter() - start, events

def main():
    engine.check_server(engine.api('/system_stats'))
    enum = engine.api('/object_info/LoraLoaderModelOnly')
    assert ADAPTER in enum['LoraLoaderModelOnly']['input']['required']['lora_name'][0]
    save('server-and-loader.json', {'stats': engine.api('/system_stats'), 'loader': enum})
    assert engine.queue_idle()
    engine.wait_for_gpu()
    assert engine.queue_idle(base='http://127.0.0.1:8212')
    source = ROOT / 'input' / 'Solo studio - cruise deck IMG_1546.png'
    crop = (180, 275, 570, 795)
    reference = ROOT / 'input' / ('geiru-likeness-heldout-crop-' + uuid.uuid4().hex[:8] + '.png')
    with Image.open(source) as im:
        original_size = im.size
        im.crop(crop).save(reference)
    shutil.copyfile(reference, TRIAL / 'matched-opening.png')
    manifest = {'started': dt.datetime.now().astimezone().isoformat(), 'seed': SEED,
        'raw_frames': FRAMES, 'expected_usable_frames': 124, 'fps': 24, 'steps': 8,
        'source': str(source), 'source_size': original_size, 'crop_xyxy': crop,
        'crop_size': [390, 520], 'native_canvas_expected': [768, 1024],
        'input': str(reference), 'input_sha256': hashlib.sha256(reference.read_bytes()).hexdigest(),
        'heldout_evidence': str(ROOT / 'input' / 'natural-reference-prep-20261206' / 'training-curation.json'),
        'action': ACTION, 'adapter': ADAPTER, 'strength': .8,
        'timing_caveat': 'A runs first and may incur cold model/text/VAE loading. B reuses caches. Compare sampling and load stages separately; total difference is not adapter overhead.',
        'results': []}
    save('pair-manifest.json', manifest)
    selection = ReferenceSet('her')
    prompt = engine.native_prompt(ACTION, selection, audio_mode='silent')
    (TRIAL / 'native-prompt.txt').write_text(prompt, encoding='utf-8')
    for label in ('A-baseline', 'B-adapter-0.8'):
        assert engine.queue_idle()
        folder = ROOT / 'clips' / 'Long videos' / (dt.datetime.now().strftime('%Y-%m-%d %H-%M-%S') + '-' + uuid.uuid4().hex[:8])
        latent_dir = folder / 'latents'
        latent_dir.mkdir(parents=True)
        take = Take(folder, reference, 1, None, False, latent_dir, selection,
                    anchor_opening=True, audio_mode='silent', model='triprism')
        graph = engine.build_graph(take, FRAMES, prompt, SEED)
        consumers = []
        if label.startswith('B'):
            for node_id, node in graph.items():
                for key, value in node.get('inputs', {}).items():
                    if value == ['92:84', 0]:
                        consumers.append([node_id, key])
                        node['inputs'][key] = ['trial_identity_lora', 0]
            assert consumers
            graph['trial_identity_lora'] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': ['92:84', 0], 'lora_name': ADAPTER, 'strength_model': .8}}
        assert graph['17']['inputs']['steps'] == 8
        assert graph['27']['inputs']['ref_images.ref_image_0'] == ['65', 0]
        assert not any(k.startswith('ref_images.ref_image_') and k != 'ref_images.ref_image_0' for k in graph['27']['inputs'])
        save(label + '-graph.json', graph)
        logs_before = engine.api('/internal/logs/raw').get('entries', [])
        cutoff = logs_before[-1]['t'] if logs_before else ''
        t0 = time.perf_counter()
        history, native_seconds, events = asyncio.run(render(graph, label))
        cut = engine._find_output(history, '102', '.mp4')
        latent = engine._find_output(history, '95', '.safetensors')
        export_start = time.perf_counter()
        final = Path(finish_take(take, cut, latent, FRAMES))
        export_seconds = time.perf_counter() - export_start
        total_seconds = time.perf_counter() - t0
        info = probe(final)
        video = next(s for s in info['streams'] if s['codec_type'] == 'video')
        assert int(video['nb_read_frames']) == 124 and video['avg_frame_rate'] == '24/1'
        assert not any(s['codec_type'] == 'audio' for s in info['streams'])
        assert (video['width'], video['height']) == (768, 1024)
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(final), '-f', 'null', '-'],
                       check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        save(label + '-probe.json', info)
        logs = [r for r in engine.api('/internal/logs/raw').get('entries', []) if r['t'] > cutoff]
        save(label + '-server-log.json', logs)
        (TRIAL / (label + '-server-log.txt')).write_text(''.join(r['m'] for r in logs), encoding='utf-8')
        output = TRIAL / (label + '.mp4')
        shutil.copyfile(final, output)
        row = {'label': label, 'native_seconds_including_load_and_mux': native_seconds,
            'assembly_export_seconds': export_seconds, 'total_seconds_through_assembly': total_seconds,
            'final': str(final), 'trial_copy': str(output), 'latent': str(latent),
            'patched_consumers': consumers, 'phone_url': 'https://jimipc.tail045a49.ts.net:8458/media/' + folder.name.replace(' ', '%20'),
            'sha256': hashlib.sha256(final.read_bytes()).hexdigest()}
        manifest['results'].append(row)
        save('pair-manifest.json', manifest)
        print('RESULT', json.dumps(row), flush=True)
    manifest['finished'] = dt.datetime.now().astimezone().isoformat()
    save('pair-manifest.json', manifest)
    print('PAIR COMPLETE GPU FREE', flush=True)

if __name__ == '__main__':
    main()
