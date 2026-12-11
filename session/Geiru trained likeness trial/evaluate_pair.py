"""Private matched CPU-only evaluation; writes only beside this script.

No inference/training API, torch, GPU, or downloads. Uses existing Faces CPU class.
"""
import argparse
import csv
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'evaluation'
SOURCE = Path(r'D:\AI\Solo Motion Studio\checks\Likeness comparison')
spec = importlib.util.spec_from_file_location('existing_compare_faces', SOURCE / 'compare_faces.py')
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)
SETTINGS = dict(detector_threshold=.52, min_face_pixels=16)
REFS = [
    dict(id='opening_1546', path=str(ROOT / 'matched-opening.png'), role='opening_diagnostic_only', face_index=0),
    dict(id='heldout_3031', path=r'D:\AI\Solo Motion Studio\LongTake\identity_training\dataset\validation\02_IMG_3031.png', role='heldout_scoring_only', face_index=0),
    dict(id='heldout_7369', path=r'D:\AI\Solo Motion Studio\LongTake\identity_training\dataset\validation\03_IMG_7369.png', role='heldout_scoring_only', face_index=0),
]


def font(size):
    return ImageFont.truetype('C:/Windows/Fonts/arial.ttf', size)


def tile(image, size):
    return ImageOps.contain(image, size, Image.Resampling.LANCZOS)


def stats(values):
    if not values:
        return None
    return dict(count=len(values), mean=float(np.mean(values)), median=float(np.median(values)),
                minimum=float(np.min(values)), maximum=float(np.max(values)),
                standard_deviation=float(np.std(values)), p10=float(np.percentile(values, 10)))


def prepare(detector):
    refs, audit = [], []
    for ref in REFS:
        image = comparison.image_read(ref['path'])
        faces = detector(image)
        record = dict(**ref, sha256=comparison.sha(ref['path']), detected_faces=len(faces), faces=[])
        annotated = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(annotated)
        for index, face in enumerate(faces):
            box = face['box'].tolist()
            record['faces'].append(dict(index=index, box=box, confidence=face['confidence'], face_width_px=face['face_width_px']))
            draw.rectangle(box, outline='#ff542a', width=8)
            draw.text((box[0], max(0, box[1] - 70)), f'Face {index}', font=font(55), fill='#ff542a')
            Image.fromarray(cv2.cvtColor(face['chip'], cv2.COLOR_BGR2RGB)).resize((448, 448)).save(OUT / f"{ref['id']}-face-{index}.png")
        annotated.thumbnail((1000, 1200))
        annotated.save(OUT / f"{ref['id']}-detection-audit.jpg", quality=94)
        if len(faces) != 1:
            raise ValueError(f'Reference count changed from manually reviewed one-face detection: {ref}')
        refs.append(dict(**ref, face=faces[ref['face_index']]))
        audit.append(record)
    (OUT / 'reference-audit.json').write_text(json.dumps(audit, indent=2), encoding='utf-8')
    return refs


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--references-only', action='store_true')
    parser.add_argument('--baseline', default='A-baseline', help='Baseline video stem or mp4 filename inside the trial')
    parser.add_argument('--variant', default='B-adapter-0.8', help='Variant video stem or mp4 filename inside the trial')
    parser.add_argument('--out', help='Output subdirectory inside the trial; defaults to a distinct directory per pair')
    args = parser.parse_args()
    labels = []
    for value in [args.baseline, args.variant]:
        if Path(value).name != value or '/' in value or '\\' in value:
            parser.error('Video arguments must be filenames or stems inside the trial')
        labels.append(value[:-4] if value.lower().endswith('.mp4') else value)
    if labels[0] == labels[1]:
        parser.error('Baseline and variant must differ')
    pair_id = labels[0].split('-')[0] + '-' + labels[1].split('-')[0]
    output_name = args.out or ('evaluation' if labels == ['A-baseline','B-adapter-0.8'] else 'evaluation-' + pair_id)
    OUT = (ROOT / output_name).resolve()
    if not OUT.is_relative_to(ROOT) or OUT == ROOT:
        parser.error('Output must be a subdirectory inside the trial')
    if labels != ['A-baseline','B-adapter-0.8'] and OUT.is_relative_to(ROOT / 'evaluation'):
        parser.error('Original A/B evaluation artifacts must be preserved')
    OUT.mkdir(parents=True, exist_ok=True)
    config = json.loads((SOURCE / 'comparison.json').read_text(encoding='utf-8-sig'))
    assert comparison.sha(config['sface_model']['path']) == config['sface_model']['sha256']
    detector = comparison.Faces(Path(config['model_dir']), SETTINGS, Path(config['sface_model']['path']))
    refs = prepare(detector)
    if args.references_only:
        print((OUT / 'reference-audit.json').read_text())
        return
    metadata = []
    for label in labels:
        path = ROOT / (label + '.mp4')
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            raise ValueError(f'Missing/unreadable video {path}')
        metadata.append(dict(label=label, path=str(path), sha256=comparison.sha(path), fps=cap.get(cv2.CAP_PROP_FPS),
                             frame_count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                             height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))))
        cap.release()
    for key in ['fps', 'frame_count', 'width', 'height']:
        if metadata[0][key] != metadata[1][key]:
            raise ValueError(f'Clips are not matched: {key}')
    fps, count = metadata[0]['fps'], metadata[0]['frame_count']
    # Fixed before inspecting outputs: every half-second, plus final frame.
    # Frame zero is shown for context and measured separately, never aggregated.
    indices = sorted(set([0] + [round(t * fps) for t in np.arange(.5, count / fps, .5)] + [count - 1]))
    rows, frames, selected = [], {}, {}
    for meta in metadata:
        cap = cv2.VideoCapture(meta['path'])
        previous = None
        for index in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, image = cap.read()
            if not ok:
                raise ValueError(f'Cannot decode {meta["label"]} frame {index}')
            frames[meta['label'], index] = image
            faces = detector(image)
            for face_index, detected in enumerate(faces):
                Image.fromarray(cv2.cvtColor(detected['chip'], cv2.COLOR_BGR2RGB)).save(
                    OUT / f"{meta['label']}-frame-{index:04d}-face-{face_index}.png")
            chosen, selection = None, 'no_detection'
            if len(faces) == 1:
                chosen, selection = 0, 'sole_face_geometry'
            elif len(faces) > 1 and previous is not None:
                distances = [float(np.linalg.norm(face['center'] - previous)) for face in faces]
                eligible = [i for i, distance in enumerate(distances) if distance <= .16]
                if len(eligible) == 1:
                    chosen, selection = eligible[0], 'unique_spatial_track'
                else:
                    selection = 'ambiguous_multiple_faces'
            elif len(faces) > 1:
                selection = 'ambiguous_multiple_faces'
            row = dict(candidate=meta['label'], frame=index, time_seconds=index / fps, included_in_summary=index > 0,
                       face_count=len(faces), selected_face_index=chosen, selection=selection,
                       all_face_boxes=[f['box'].tolist() for f in faces])
            if chosen is not None:
                face = faces[chosen]
                row.update(face_width_px=face['face_width_px'], sharpness=face['sharpness'], confidence=face['confidence'],
                           center_displacement=None if previous is None else float(np.linalg.norm(face['center'] - previous)))
                for ref in refs:
                    row['arcface_' + ref['id']] = float(face['vector'] @ ref['face']['vector'])
                    row['sface_' + ref['id']] = float(face['sface_vector'] @ ref['face']['sface_vector'])
                for metric in ['arcface', 'sface']:
                    row[metric + '_heldout_mean'] = float(np.mean([row[metric + '_' + ref['id']] for ref in refs if ref['role'] == 'heldout_scoring_only']))
                selected[meta['label'], index] = face['chip']
                previous = face['center']
            else:
                previous = None
            rows.append(row)
        cap.release()
    metrics = [m + '_' + r['id'] for m in ['arcface', 'sface'] for r in refs] + ['arcface_heldout_mean', 'sface_heldout_mean', 'face_width_px']
    summary = {meta['label']: {metric: stats([row[metric] for row in rows if row['candidate'] == meta['label'] and row['included_in_summary'] and metric in row]) for metric in metrics} for meta in metadata}
    paired, consistency = {}, {}
    for metric in metrics:
        deltas, times = [], []
        for index in indices:
            if index == 0:
                continue
            pair = [row for row in rows if row['frame'] == index]
            if all(metric in row for row in pair):
                deltas.append(pair[1][metric] - pair[0][metric])
                times.append(index / fps)
        paired[metric] = stats(deltas)
        consistency[metric] = dict(variant_higher=sum(v>0 for v in deltas), variant_lower=sum(v<0 for v in deltas),
                                   equal=sum(v==0 for v in deltas),
                                   largest_absolute_delta_time=None if not deltas else times[int(np.argmax(np.abs(deltas)))])
    report = dict(provider='CPUExecutionProvider', model_hashes={name: comparison.sha(Path(config['model_dir']) / name) for name in ['det_10g.onnx','w600k_r50.onnx']},
                  sface_model=config['sface_model'], detector_settings=SETTINGS, sampling='0.5-second intervals plus last frame; frame zero diagnostic only',
                  selection='Sole face independent of identity score, then unique geometric gate if multiple; unresolved frames retained and never zero-filled',
                  videos=metadata, references=[{k:v for k,v in ref.items() if k != 'face'} for ref in refs],
                  reference_pair_scores={ref['id']: {other['id']: {metric: float(ref['face'][vector] @ other['face'][vector]) for metric,vector in [('arcface','vector'),('sface','sface_vector')]} for other in refs} for ref in refs},
                  summary_excluding_first_frame=summary, paired_variant_minus_baseline=paired,
                  paired_consistency=consistency, paired_delta_definition=labels[1] + ' minus ' + labels[0], samples=rows)
    if labels == ['A-baseline','B-adapter-0.8']:
        report['paired_B_minus_A'] = paired
    (OUT / 'matched-results.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    fields = sorted({key for row in rows for key in row})
    with (OUT / 'matched-scores.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    # One readable sheet: real refs at top, every sampled matched full frame and aligned crop below.
    width, header, row_height = 3560, 620, 590
    sheet = Image.new('RGB', (width, header + row_height * ((len(indices) + 1) // 2)), '#202329')
    draw = ImageDraw.Draw(sheet)
    draw.text((25, 15), 'Matched likeness trial: ' + ' / '.join(labels), fill='white', font=font(32))
    draw.text((25, 60), 'Fixed half-second samples + final frame. Opening and frame 0 excluded from held-out aggregate.', fill='white', font=font(24))
    for n, ref in enumerate(refs):
        x = 25 + n * 1175
        draw.text((x, 108), ref['id'] + (' | diagnostic only' if n == 0 else ' | scoring only'), fill='white', font=font(24))
        original = Image.open(ref['path']).convert('RGB')
        sheet.paste(tile(original, (450, 420)), (x, 155))
        sheet.paste(Image.fromarray(cv2.cvtColor(ref['face']['chip'], cv2.COLOR_BGR2RGB)).resize((330,330)), (x + 475, 180))
    for r, index in enumerate(indices):
        y = header + (r // 2) * row_height
        pair_x = (r % 2) * 1780
        draw.line((0,y,width,y), fill='#77808c', width=2)
        draw.text((pair_x+20, y+8), f'{index / fps:.3f}s | frame {index}' + (' | NOT SCORED' if index == 0 else ''), font=font(25), fill='white')
        for n, meta in enumerate(metadata):
            x = pair_x + 20 + n * 880
            draw.text((x, y+44), meta['label'], font=font(28), fill='white')
            frame = Image.fromarray(cv2.cvtColor(frames[meta['label'], index], cv2.COLOR_BGR2RGB))
            sheet.paste(tile(frame, (365,480)), (x, y+88))
            chip = selected.get((meta['label'], index))
            row = next(row for row in rows if row['candidate'] == meta['label'] and row['frame'] == index)
            if chip is not None:
                sheet.paste(Image.fromarray(cv2.cvtColor(chip, cv2.COLOR_BGR2RGB)).resize((300,300)), (x+390,y+105))
                text = f"Heldouts mean\nArcFace {row['arcface_heldout_mean']:.4f}\nSFace   {row['sface_heldout_mean']:.4f}\nFace width {row['face_width_px']:.1f}px"
            else:
                text = row['selection']
            draw.multiline_text((x+390,y+420), text, font=font(24), fill='white', spacing=3)
    sheet.save(OUT / (pair_id + '-contact-sheet.jpg'), quality=95)
    # Fixed phone review timestamps chosen before observing any variant:
    # .5s, 1.5s, 3s, final. Standard sheet and metrics retain all samples.
    phone_indices = sorted(set([i for i in [round(.5*fps),round(1.5*fps),round(3*fps),count-1] if i in indices]))
    phone = Image.new('RGB', (1080, 470 + 490 * len(phone_indices)), '#202329')
    pd = ImageDraw.Draw(phone)
    pd.text((20,15), f'{pair_id} | fixed motion and likeness review', font=font(32), fill='white')
    pd.text((20,60), 'Left: '+labels[0], font=font(24), fill='white')
    pd.text((20,94), 'Right: '+labels[1], font=font(24), fill='white')
    for n, ref in enumerate(refs):
        x = 20 + n * 350
        pd.text((x,140), ref['id'], font=font(24), fill='white')
        pd.text((x,173), 'opening only' if n == 0 else 'held-out scoring', font=font(21), fill='white')
        phone.paste(Image.fromarray(cv2.cvtColor(ref['face']['chip'],cv2.COLOR_BGR2RGB)).resize((230,230)),(x,210))
    for n,index in enumerate(phone_indices):
        y = 470+n*490
        pd.line((0,y,1080,y), fill='#77808c',width=2)
        pd.text((20,y+8),f'{index/fps:.3f}s | frame {index}',font=font(28),fill='white')
        for side,meta in enumerate(metadata):
            x = 20+side*540
            pd.text((x,y+45),meta['label'].split('-')[0],font=font(30),fill='white')
            frame = Image.fromarray(cv2.cvtColor(frames[meta['label'],index],cv2.COLOR_BGR2RGB))
            phone.paste(tile(frame,(250,360)),(x,y+90))
            chip = selected.get((meta['label'],index))
            if chip is not None:
                phone.paste(Image.fromarray(cv2.cvtColor(chip,cv2.COLOR_BGR2RGB)).resize((235,235)),(x+265,y+90))
                row = next(row for row in rows if row['candidate']==meta['label'] and row['frame']==index)
                pd.multiline_text((x+265,y+345),f"Heldouts mean\nArc {row['arcface_heldout_mean']:.3f}\nSF  {row['sface_heldout_mean']:.3f}",font=font(25),fill='white',spacing=3)
    phone.save(OUT/(pair_id+'-phone-review.jpg'),quality=95)
    lines = ['# Matched Geiru likeness evaluation', '',
             'Private CPU-only diagnostic. Cosines are unitless similarity measurements, not identity probabilities or percent accuracy.', '',
             'The two clips must match fps, dimensions and frame count. Samples were fixed in advance at every half-second plus the last frame. '
             'Frame zero is shown and measured separately but excluded from all summaries. The opening IMG_1546 capture is diagnostic only; '
             'only validation 02_IMG_3031 and 03_IMG_7369 contribute to held-out aggregates. No conditioning, training or GPU work was performed by this evaluator.', '',
             '## Reference curation', '',
             'Detection-audit images and aligned crops were manually inspected before clip scoring. Both independent validation portraits contain one clear foreground target face. '
             'The opening contains tiny distant people on the deck; only the foreground woman is detected and used for opening diagnostics. '
             'Each image produced exactly one detected face; evaluation fails if that count changes. No reference selection uses generated-image scores.', '',
             '## Descriptive scores after frame zero', '',
             f'Baseline: {labels[0]}. Variant: {labels[1]}. Delta is variant minus baseline.', '',
             '| Metric / reference | Baseline mean / median / minimum | Variant mean / median / minimum | Paired delta mean / median |',
             '|---|---:|---:|---:|']
    for metric in metrics:
        if metric == 'face_width_px':
            continue
        a, b, delta = summary[labels[0]][metric], summary[labels[1]][metric], paired[metric]
        fmt = lambda value: 'unavailable' if value is None else f"{value['mean']:.4f} / {value['median']:.4f} / {value['minimum']:.4f}"
        d = 'unavailable' if delta is None else f"{delta['mean']:+.4f} / {delta['median']:+.4f}"
        lines.append(f'| {metric} | {fmt(a)} | {fmt(b)} | {d} |')
    lines += ['', '## Per-reference consistency', '',
              '| Metric / reference | Variant higher / lower / equal samples | Paired delta min / max | Largest absolute difference at |',
              '|---|---:|---:|---:|']
    for metric in metrics:
        if metric == 'face_width_px':
            continue
        c, p = consistency[metric], paired[metric]
        extent = 'unavailable' if p is None else f"{p['minimum']:+.4f} / {p['maximum']:+.4f}"
        lines.append(f"| {metric} | {c['variant_higher']} / {c['variant_lower']} / {c['equal']} | {extent} | {c['largest_absolute_delta_time']}s |")
    lines += ['', '## Detection and matching', '']
    for meta in metadata:
        candidate_rows = [row for row in rows if row['candidate'] == meta['label'] and row['included_in_summary']]
        tracked = sum(row['selected_face_index'] is not None for row in candidate_rows)
        lines.append(f"- {meta['label']}: {tracked}/{len(candidate_rows)} post-zero samples tracked; "
                     f"{meta['frame_count']} frames, {meta['fps']:g} fps, {meta['width']} x {meta['height']}. "
                     f"Detected-face counts: {[row['face_count'] for row in candidate_rows]}.")
    lines += ['', '## Interpretation limits', '',
              '- All tracked samples are retained regardless of similarity; identity scores never choose the face. Missing or ambiguous detections are reported and never converted to zero.',
              '- Differences near 0.01 are small descriptive changes on the cosine scale. This single seed and short clip provide no calibrated meaningful-change threshold, confidence interval or generalization claim. Both per-reference scores and both recognizers must be considered.',
              '- ArcFace and SFace use separate recognizer networks but share the detector, five-point alignment and chosen face track. Lighting, pose, expression, face size and compression affect them.',
              '- Frame zero and opening similarity can reward copying the source; the two different real portraits provide the held-out comparison. Their split is based on the existing dataset curation, not proof about all possible earlier model exposure.',
              '- Scores do not establish natural motion, anatomy, wave quality, temporal continuity or overall visual preference. Inspect the contact sheet and play both complete clips.',
              '- The standard sheet includes every fixed sample, paired at identical timestamps. The additional phone sheet uses only predetermined .5s, 1.5s, 3s and final samples for compact review. Raw aligned crops, per-frame CSV, hashes and complete JSON retain the full evaluation.', '']
    (OUT / 'Readout.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps(dict(summary=summary, paired=paired), indent=2))


if __name__ == '__main__':
    main()
