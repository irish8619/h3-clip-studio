"""CPU-only audit of the 102 newly added continuation frames; no rendering."""
import sys
sys.dont_write_bytecode = True
import argparse
import csv
import importlib.util
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
TRIAL = OUT.parent
spec = importlib.util.spec_from_file_location('trial_pair_evaluation', TRIAL / 'evaluate_pair.py')
pair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pair)
pair.OUT = OUT
START = 124
ADDED = 102


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--video', type=Path)
    args = parser.parse_args()
    receipt_path = TRIAL / 'D-continuation-receipt.json'
    video = args.video or Path(json.loads(receipt_path.read_text())['final'])
    config = json.loads((pair.SOURCE / 'comparison.json').read_text(encoding='utf-8-sig'))
    if pair.comparison.sha(config['sface_model']['path']) != config['sface_model']['sha256']:
        raise ValueError('SFace hash changed')
    detector = pair.comparison.Faces(Path(config['model_dir']), pair.SETTINGS, Path(config['sface_model']['path']))
    refs = pair.prepare(detector)
    cap = cv2.VideoCapture(str(video))
    fps, count = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if not cap.isOpened() or count != START + ADDED or fps != 24:
        raise ValueError(f'Expected 226 total frames / 24fps, got {count} / {fps}')
    offsets = sorted(set([round(t*fps) for t in np.arange(0, ADDED/fps, .5)] + [ADDED-1]))
    rows, images, chips, previous = [], {}, {}, None
    for offset in offsets:
        frame = START+offset
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame)
        ok, image = cap.read()
        if not ok:
            raise ValueError(f'Cannot decode frame {frame}')
        images[frame] = image
        Image.fromarray(cv2.cvtColor(image,cv2.COLOR_BGR2RGB)).save(OUT/f'frame-{frame:03d}.jpg',quality=95)
        faces = detector(image)
        chosen, reason = None, 'no_face_detected'
        if len(faces) == 1:
            chosen, reason = 0, 'sole_face_geometry'
        elif len(faces) > 1 and previous is not None:
            eligible = [i for i,face in enumerate(faces) if np.linalg.norm(face['center']-previous)<=.16]
            if len(eligible)==1:
                chosen,reason=eligible[0],'unique_spatial_track'
            else:
                reason='ambiguous_multiple_faces'
        elif len(faces)>1:
            reason='ambiguous_multiple_faces'
        row=dict(frame=frame,added_frame_offset=offset,added_time_seconds=offset/fps,timeline_time_seconds=frame/fps,
                 face_count=len(faces),selected_face_index=chosen,selection=reason,
                 all_face_boxes=[face['box'].tolist() for face in faces])
        for i,face in enumerate(faces):
            Image.fromarray(cv2.cvtColor(face['chip'],cv2.COLOR_BGR2RGB)).save(OUT/f'frame-{frame:03d}-face-{i}.png')
        if chosen is not None:
            face=faces[chosen]
            chips[frame]=face['chip']
            row.update(face_width_px=face['face_width_px'],confidence=face['confidence'],sharpness=face['sharpness'],
                       center_displacement=None if previous is None else float(np.linalg.norm(face['center']-previous)))
            for ref in refs:
                for metric,vector in [('arcface','vector'),('sface','sface_vector')]:
                    row[metric+'_'+ref['id']]=float(face[vector]@ref['face'][vector])
            for metric in ['arcface','sface']:
                row[metric+'_heldout_mean']=float(np.mean([row[metric+'_'+ref['id']] for ref in refs if ref['role']=='heldout_scoring_only']))
            previous=face['center']
        else:
            previous=None
        rows.append(row)
    width,height=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    metrics=[metric+'_'+ref['id'] for metric in ['arcface','sface'] for ref in refs]+['arcface_heldout_mean','sface_heldout_mean','face_width_px']
    summary={metric:pair.stats([row[metric] for row in rows if metric in row]) for metric in metrics}
    report=dict(provider='CPUExecutionProvider',video=str(video),video_sha256=pair.comparison.sha(video),fps=fps,total_frame_count=count,
                dimensions=[width,height],first_new_frame=START,added_frames=ADDED,
                sampling='First new frame, then 0.5-second intervals relative to added segment, plus final new frame; no parent frames scored',
                reference_roles={ref['id']:ref['role'] for ref in refs},sample_count=len(rows),
                selected_count=sum(row['selected_face_index'] is not None for row in rows),
                summary=summary,samples=rows)
    (OUT/'continuation-results.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    with (OUT/'continuation-scores.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=sorted({key for row in rows for key in row}))
        writer.writeheader()
        writer.writerows(rows)
    sheet=Image.new('RGB',(1080,410+500*((len(rows)+1)//2)),'#202329')
    draw=ImageDraw.Draw(sheet)
    draw.text((20,15),'Continuation | only the 102 added frames',font=pair.font(31),fill='white')
    draw.text((20,60),'Fixed samples: new frame 124 onward, every 0.5s + final',font=pair.font(24),fill='white')
    for n,ref in enumerate(refs):
        x=20+n*350
        draw.text((x,105),ref['id'],font=pair.font(24),fill='white')
        draw.text((x,137),'diagnostic only' if n==0 else 'held-out scoring',font=pair.font(22),fill='white')
        sheet.paste(Image.fromarray(cv2.cvtColor(ref['face']['chip'],cv2.COLOR_BGR2RGB)).resize((220,220)),(x,175))
    for i,row in enumerate(rows):
        x=20+(i%2)*540
        y=410+(i//2)*500
        draw.line((x,y,x+510,y),fill='#77808c',width=2)
        draw.text((x,y+10),f"Added +{row['added_time_seconds']:.3f}s | #{row['frame']}",font=pair.font(25),fill='white')
        image=Image.fromarray(cv2.cvtColor(images[row['frame']],cv2.COLOR_BGR2RGB))
        sheet.paste(pair.tile(image,(245,360)),(x,y+65))
        chip=chips.get(row['frame'])
        if chip is not None:
            sheet.paste(Image.fromarray(cv2.cvtColor(chip,cv2.COLOR_BGR2RGB)).resize((235,235)),(x+260,y+65))
            text=f"Heldouts mean\nArc {row['arcface_heldout_mean']:.3f}\nSF  {row['sface_heldout_mean']:.3f}"
        else:
            text='NO SELECTED FACE\n'+row['selection'].replace('_',' ')
        draw.multiline_text((x+260,y+325),text,font=pair.font(24),fill='white',spacing=4)
    sheet.save(OUT/'continuation-review.jpg',quality=95)
    lines=['# Added continuation frames', '',
           f"Video: {video}", '',
           'Only the 102 newly added frames (timeline indices 124 through 225) were eligible. Samples start at the first new frame and repeat every half-second relative to that segment, with its final frame added. No parent frames enter the range.', '',
           f"Selected {report['selected_count']} of {len(rows)} fixed samples. Missing or ambiguous detections are retained, never assigned a zero, and excluded from similarity statistics only because no crop is available.", '',
           'IMG_3031 and IMG_7369 are the independent held-out scoring references. IMG_1546 supplied the original opening and is diagnostic only. Identity scores never select the face.', '',
           '| Metric / reference | Count | Mean | Median | Minimum | Maximum |', '|---|---:|---:|---:|---:|---:|']
    for metric,values in summary.items():
        if values is not None:
            lines.append(f"| {metric} | {values['count']} | {values['mean']:.4f} | {values['median']:.4f} | {values['minimum']:.4f} | {values['maximum']:.4f} |")
    lines+=['', 'These absolute cosine ranges are descriptive diagnostics, not identity probabilities or an acceptance threshold. A turn away can lower scores or prevent detection even if the generated person is visually consistent. Missing detection does not prove the face is absent. Both recognizers share detection and alignment. Fixed visual samples do not establish motion quality between samples or a successful full turn and return. Inspect the review sheet and complete playback.', '']
    (OUT/'Readout.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps(dict(video=str(video),sample_count=len(rows),selected_count=report['selected_count'],summary=summary),indent=2))


if __name__=='__main__':
    main()
