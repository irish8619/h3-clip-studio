# Inspection notes

The complete fixed-sample contact sheet was inspected after scoring. Both candidates show the small turn and raised open hand, then lowering the hand. Their sampled full-frame appearance and face crops are broadly similar. This sheet cannot establish complete temporal quality between samples.

The held-out aggregate changes are small: ArcFace +0.01619 and SFace +0.00370 for B minus A. The separate SFace reference deltas are +0.00805 for IMG_3031 and -0.00065 for IMG_7369. These measurements do not establish a clear likeness improvement from the adapter.

At the fixed 4.5-second sample, A has a blink/pursed expression while B is smiling. This timestamp has the largest paired aggregate difference: +0.15449 ArcFace and +0.08418 SFace. It contributes about +0.01404 of the overall +0.01619 ArcFace mean change. This is an influence observation; the sample remains included and no score or timestamp was removed.

Both references were inspected in their annotated full-image views and in the contact sheet's aligned crops. Each held-out portrait contains one clear foreground target. The opening has distant small background people; its sole detected foreground face is the target and is diagnostic only. IMG_1546 is excluded from the held-out scoring aggregate because it supplies the opening image.

The evaluator is CPU-only using the existing Faces class. Syntax validation, reference detection, actual A/B scoring, matched timestamp/sole-face/first-frame-exclusion assertions, independent delta arithmetic, and full ffprobe decode counts passed. Only the trial directory received evaluation writes. No app, model, training, conditioning, or GPU work was changed by this evaluation.
