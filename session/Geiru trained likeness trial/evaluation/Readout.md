# Matched Geiru likeness evaluation

Private CPU-only diagnostic. Cosines are unitless similarity measurements, not identity probabilities or percent accuracy.

The two clips must match fps, dimensions and frame count. Samples were fixed in advance at every half-second plus the last frame. Frame zero is shown and measured separately but excluded from all summaries. The opening IMG_1546 capture is diagnostic only; only validation 02_IMG_3031 and 03_IMG_7369 contribute to held-out aggregates. No conditioning, training or GPU work was performed by this evaluator.

## Reference curation

Detection-audit images and aligned crops were manually inspected before clip scoring. Both independent validation portraits contain one clear foreground target face. The opening contains tiny distant people on the deck; only the foreground woman is detected and used for opening diagnostics. Each image produced exactly one detected face; evaluation fails if that count changes. No reference selection uses generated-image scores.

## Descriptive scores after frame zero

| Metric / reference | A mean / median / minimum | B mean / median / minimum | Paired B minus A mean / median |
|---|---:|---:|---:|
| arcface_opening_1546 | 0.7203 / 0.7572 / 0.5879 | 0.7157 / 0.7423 / 0.5447 | -0.0046 / -0.0122 |
| arcface_heldout_3031 | 0.5121 / 0.5355 / 0.3666 | 0.5360 / 0.5720 / 0.3856 | +0.0239 / +0.0129 |
| arcface_heldout_7369 | 0.4603 / 0.4621 / 0.3874 | 0.4689 / 0.4867 / 0.3831 | +0.0085 / +0.0016 |
| sface_opening_1546 | 0.7597 / 0.7706 / 0.6569 | 0.7477 / 0.7660 / 0.5831 | -0.0119 / +0.0011 |
| sface_heldout_3031 | 0.5237 / 0.5380 / 0.4229 | 0.5317 / 0.5350 / 0.4147 | +0.0081 / -0.0082 |
| sface_heldout_7369 | 0.5194 / 0.5011 / 0.4533 | 0.5188 / 0.5138 / 0.4620 | -0.0007 / +0.0048 |
| arcface_heldout_mean | 0.4862 / 0.5004 / 0.3801 | 0.5024 / 0.5366 / 0.3944 | +0.0162 / +0.0111 |
| sface_heldout_mean | 0.5215 / 0.5159 / 0.4467 | 0.5252 / 0.5224 / 0.4435 | +0.0037 / +0.0012 |

## Detection and matching

- A-baseline: 11/11 post-zero samples tracked; 124 frames, 24 fps, 768 x 1024. Detected-face counts: [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1].
- B-adapter-0.8: 11/11 post-zero samples tracked; 124 frames, 24 fps, 768 x 1024. Detected-face counts: [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1].

## Interpretation limits

- All tracked samples are retained regardless of similarity; identity scores never choose the face. Missing or ambiguous detections are reported and never converted to zero.
- Differences near 0.01 are small descriptive changes on the cosine scale. This single seed and short clip provide no calibrated meaningful-change threshold, confidence interval or generalization claim. Both per-reference scores and both recognizers must be considered.
- ArcFace and SFace use separate recognizer networks but share the detector, five-point alignment and chosen face track. Lighting, pose, expression, face size and compression affect them.
- Frame zero and opening similarity can reward copying the source; the two different real portraits provide the held-out comparison. Their split is based on the existing dataset curation, not proof about all possible earlier model exposure.
- Scores do not establish natural motion, anatomy, wave quality, temporal continuity or overall visual preference. Inspect the contact sheet and play both complete clips.
- The sheet includes every fixed sample, with A and B paired at identical timestamps. Raw aligned crops, per-frame CSV, hashes and complete JSON are retained for audit.
