# Added continuation frames

Video: D:\AI\H3 Clip Studio\clips\Long videos\2026-12-06 22-54-56-850d4f4c\Long video.mp4

Only the 102 newly added frames (timeline indices 124 through 225) were eligible. Samples start at the first new frame and repeat every half-second relative to that segment, with its final frame added. No parent frames enter the range.

Selected 7 of 10 fixed samples. Missing or ambiguous detections are retained, never assigned a zero, and excluded from similarity statistics only because no crop is available.

IMG_3031 and IMG_7369 are the independent held-out scoring references. IMG_1546 supplied the original opening and is diagnostic only. Identity scores never select the face.

| Metric / reference | Count | Mean | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|---:|
| arcface_opening_1546 | 7 | 0.6079 | 0.7081 | 0.2831 | 0.7828 |
| arcface_heldout_3031 | 7 | 0.5073 | 0.5895 | 0.2170 | 0.6198 |
| arcface_heldout_7369 | 7 | 0.4544 | 0.4887 | 0.2314 | 0.5882 |
| sface_opening_1546 | 7 | 0.6774 | 0.7377 | 0.4297 | 0.8098 |
| sface_heldout_3031 | 7 | 0.5099 | 0.5398 | 0.4048 | 0.5621 |
| sface_heldout_7369 | 7 | 0.5290 | 0.5591 | 0.4402 | 0.6120 |
| arcface_heldout_mean | 7 | 0.4808 | 0.5391 | 0.2242 | 0.6019 |
| sface_heldout_mean | 7 | 0.5194 | 0.5446 | 0.4225 | 0.5855 |
| face_width_px | 7 | 118.2766 | 120.0978 | 104.1650 | 125.6415 |

These absolute cosine ranges are descriptive diagnostics, not identity probabilities or an acceptance threshold. A turn away can lower scores or prevent detection even if the generated person is visually consistent. Missing detection does not prove the face is absent. Both recognizers share detection and alignment. Fixed visual samples do not establish motion quality between samples or a successful full turn and return. Inspect the review sheet and complete playback.
