"""CPU-only B/C action and A/B/C face review sheets."""
from pathlib import Path
import json
import subprocess
from PIL import Image, ImageDraw

TRIAL = Path(__file__).resolve().parent
pair = json.loads((TRIAL / 'pair-manifest.json').read_text())
c = json.loads((TRIAL / 'C-trained-with-portraits-receipt.json').read_text())
results = pair['results'] + [c]
frames = [0, 24, 48, 72, 96, 123]
actions = Image.new('RGB', (2 * 390, 6 * 550), 'white')
draw = ImageDraw.Draw(actions)
faces = Image.new('RGB', (4 * 290, 6 * 330), 'white')
face_draw = ImageDraw.Draw(faces)
face_crop = (220, 70, 510, 370)
with Image.open(TRIAL / 'matched-opening.png') as reference:
    reference_face = reference.resize((768, 1024)).crop(face_crop)
for row, frame in enumerate(frames):
    faces.paste(reference_face, (0, row * 330 + 30))
    face_draw.text((6, row * 330 + 8), 'Original opening (same crop)', fill='black')
for column, result in enumerate(results):
    label = result['label']
    for row, frame in enumerate(frames):
        path = TRIAL / f'{label}-frame-{frame:03}.png'
        if not path.exists():
            subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', result['final'],
                            '-vf', f'select=eq(n\\,{frame})', '-frames:v', '1', str(path)],
                           check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        with Image.open(path) as im:
            faces.paste(im.crop(face_crop), ((column + 1) * 290, row * 330 + 30))
            if column > 0:
                actions.paste(im.resize((384, 512)), ((column - 1) * 390, row * 550 + 30))
                draw.text(((column - 1) * 390 + 6, row * 550 + 8), f'{label} | {frame / 24:.3f}s', fill='black')
        face_draw.text(((column + 1) * 290 + 6, row * 330 + 8), f'{label} | {frame / 24:.3f}s', fill='black')
actions.save(TRIAL / 'B-C-review-sheet.jpg', quality=92)
faces.save(TRIAL / 'A-B-C-face-review-sheet.jpg', quality=94)
print('B-C action and A-B-C face sheets saved.')
