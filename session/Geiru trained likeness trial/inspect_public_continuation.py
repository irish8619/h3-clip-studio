"""CPU-only parent preservation and join review for public CLI continuation."""
from pathlib import Path
import json
import subprocess
from PIL import Image, ImageDraw

TRIAL = Path(__file__).resolve().parent
receipt = json.loads((TRIAL / 'D-continuation-receipt.json').read_text())
parent, final = Path(receipt['parent']), Path(receipt['final'])
graph = json.loads((TRIAL / 'D-continuation-graph.json').read_text())
assert 'ohwx woman' in graph['77']['inputs']['prompt'].casefold()
receipt['automatic_trigger_verified'] = True
receipt['engine_settings'] = json.loads((final.parent / 'engine-settings.json').read_text())

def ffmpeg(args):
    return subprocess.check_output(['ffmpeg', '-v', 'error', '-nostdin', *args], creationflags=subprocess.CREATE_NO_WINDOW)

parent_md5 = ffmpeg(['-i', str(parent), '-map', '0:v:0', '-f', 'framemd5', '-']).decode()
final_md5 = ffmpeg(['-i', str(final), '-map', '0:v:0', '-frames:v', '124', '-f', 'framemd5', '-']).decode()
(TRIAL / 'D-parent-decoded-frames.md5').write_text(parent_md5)
(TRIAL / 'D-output-first124-decoded-frames.md5').write_text(final_md5)
def hashes(text):
    return [line.split(',')[-1].strip() for line in text.splitlines() if line and not line.startswith('#')]
assert hashes(parent_md5) == hashes(final_md5) and len(hashes(parent_md5)) == 124

samples = [('Original C end', parent, 123), *[(f'D frame {n}', final, n) for n in
    (122, 123, 124, 125, 126, 130, 136, 148, 160, 172, 184, 196, 208, 220, 225)]]
sheet = Image.new('RGB', (4 * 390, 4 * 550), 'white')
draw = ImageDraw.Draw(sheet)
paths = []
for i, (label, source, frame) in enumerate(samples):
    path = TRIAL / ('D-original-C-end.png' if source == parent else f'D-timeline-frame-{frame:03}.png')
    ffmpeg(['-y', '-i', str(source), '-vf', f'select=eq(n\\,{frame})', '-frames:v', '1', str(path)])
    paths.append(path)
    col, row = i % 4, i // 4
    with Image.open(path) as im:
        sheet.paste(im.resize((384, 512)), (col * 390, row * 550 + 30))
    draw.text((col * 390 + 5, row * 550 + 7), f'{label} | {frame / 24:.3f}s', fill='black')
sheet.save(TRIAL / 'D-continuation-transition-sheet.jpg', quality=94)
join_frames = (120, 121, 122, 123, 124, 125, 126, 127, 128)
join = Image.new('RGB', (3 * 350, 3 * 430), 'white')
join_draw = ImageDraw.Draw(join)
for i, frame in enumerate(join_frames):
    path = TRIAL / f'D-timeline-frame-{frame:03}.png'
    if not path.exists():
        ffmpeg(['-y', '-i', str(final), '-vf', f'select=eq(n\\,{frame})', '-frames:v', '1', str(path)])
    with Image.open(path) as im:
        join.paste(im.crop((200, 100, 550, 500)), ((i % 3) * 350, (i // 3) * 430 + 30))
    join_draw.text(((i % 3) * 350 + 5, (i // 3) * 430 + 7), f'frame {frame} | {frame / 24:.3f}s', fill='black')
join.save(TRIAL / 'D-continuation-join-face-sheet.jpg', quality=95)
receipt['parent_first124_decoded_frames_identical'] = True
receipt['transition_sheet'] = str(TRIAL / 'D-continuation-transition-sheet.jpg')
receipt['join_face_sheet'] = str(TRIAL / 'D-continuation-join-face-sheet.jpg')
(TRIAL / 'D-continuation-receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
print('All 124 parent frames preserved exactly after decoding; transition sheets saved.')
