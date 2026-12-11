# Matched Geiru likeness evaluation

Private CPU-only diagnostic. Cosines are unitless similarity measurements, not identity probabilities or percent accuracy.

The two clips must match fps, dimensions and frame count. Samples were fixed in advance at every half-second plus the last frame. Frame zero is shown and measured separately but excluded from all summaries. The opening IMG_1546 capture is diagnostic only; only validation 02_IMG_3031 and 03_IMG_7369 contribute to held-out aggregates. No conditioning, training or GPU work was performed by this evaluator.

## Reference curation

Detection-audit images and aligned crops were manually inspected before clip scoring. Both independent validation portraits contain one clear foreground target face. The opening contains tiny distant people on the deck; only the foreground woman is detected and used for opening diagnostics. Each image produced exactly one detected face; evaluation fails if that count changes. No reference selection uses generated-image scores.

## Descriptive scores after frame zero

Baseline: B-adapter-0.8. Variant: C-trained-with-portraits. Delta is variant minus baseline.

| Metric / reference | Baseline mean / median / minimum | Variant mean / median / minimum | Paired delta mean / median |
|---|---:|---:|---:|
| arcface_opening_1546 | 0.7157 / 0.7423 / 0.5447 | 0.7285 / 0.7166 / 0.6837 | +0.0128 / -0.0003 |
| arcface_heldout_3031 | 0.5360 / 0.5720 / 0.3856 | 0.5851 / 0.6006 / 0.5107 | +0.0491 / +0.0461 |
| arcface_heldout_7369 | 0.4689 / 0.4867 / 0.3831 | 0.5396 / 0.5565 / 0.4514 | +0.0707 / +0.0557 |
| sface_opening_1546 | 0.7477 / 0.7660 / 0.5831 | 0.7943 / 0.7996 / 0.7464 | +0.0465 / +0.0329 |
| sface_heldout_3031 | 0.5317 / 0.5350 / 0.4147 | 0.5713 / 0.5725 / 0.5120 | +0.0396 / +0.0376 |
| sface_heldout_7369 | 0.5188 / 0.5138 / 0.4620 | 0.5932 / 0.5827 / 0.5172 | +0.0744 / +0.0778 |
| arcface_heldout_mean | 0.5024 / 0.5366 / 0.3944 | 0.5623 / 0.5740 / 0.4844 | +0.0599 / +0.0483 |
| sface_heldout_mean | 0.5252 / 0.5224 / 0.4435 | 0.5822 / 0.5850 / 0.5146 | +0.0570 / +0.0554 |

## Per-reference consistency

| Metric / reference | Variant higher / lower / equal samples | Paired delta min / max | Largest absolute difference at |
|---|---:|---:|---:|
| arcface_opening_1546 | 5 / 6 / 0 | -0.0826 / +0.1645 | 1.0s |
| arcface_heldout_3031 | 9 / 2 / 0 | -0.0939 / +0.1938 | 1.0s |
| arcface_heldout_7369 | 9 / 2 / 0 | -0.0196 / +0.1827 | 2.5s |
| sface_opening_1546 | 9 / 2 / 0 | -0.0778 / +0.2165 | 1.0s |
| sface_heldout_3031 | 10 / 1 / 0 | -0.0628 / +0.1807 | 1.0s |
| sface_heldout_7369 | 10 / 1 / 0 | -0.0786 / +0.1591 | 1.0s |
| arcface_heldout_mean | 9 / 2 / 0 | -0.0342 / +0.1735 | 1.0s |
| sface_heldout_mean | 10 / 1 / 0 | -0.0707 / +0.1699 | 1.0s |

## Detection and matching

- B-adapter-0.8: 11/11 post-zero samples tracked; 124 frames, 24 fps, 768 x 1024. Detected-face counts: [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1].
- C-trained-with-portraits: 11/11 post-zero samples tracked; 124 frames, 24 fps, 768 x 1024. Detected-face counts: [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1].

## Interpretation limits

- All tracked samples are retained regardless of similarity; identity scores never choose the face. Missing or ambiguous detections are reported and never converted to zero.
- Differences near 0.01 are small descriptive changes on the cosine scale. This single seed and short clip provide no calibrated meaningful-change threshold, confidence interval or generalization claim. Both per-reference scores and both recognizers must be considered.
- ArcFace and SFace use separate recognizer networks but share the detector, five-point alignment and chosen face track. Lighting, pose, expression, face size and compression affect them.
- Frame zero and opening similarity can reward copying the source; the two different real portraits provide the held-out comparison. Their split is based on the existing dataset curation, not proof about all possible earlier model exposure.
- Scores do not establish natural motion, anatomy, wave quality, temporal continuity or overall visual preference. Inspect the contact sheet and play both complete clips.
- The standard sheet includes every fixed sample, paired at identical timestamps. The additional phone sheet uses only predetermined .5s, 1.5s, 3s and final samples for compact review. Raw aligned crops, per-frame CSV, hashes and complete JSON retain the full evaluation.
