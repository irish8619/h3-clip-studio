# B versus C inspection

C adds saved subject portraits IMG_0976 and IMG_5299 to the trained-adapter run. The evaluated held-outs remain validation IMG_3031 and IMG_7369; neither is an added C conditioning image. IMG_1546 supplies the opening and remains excluded from held-out aggregates. Frame zero is also excluded.

The descriptive evidence favors C's retained likeness in this short matched trial, with agreement across both held-outs and both recognizers:

| Held-out | ArcFace C minus B mean | C higher samples | SFace C minus B mean | C higher samples |
|---|---:|---:|---:|---:|
| IMG_3031 | +0.0491 | 9/11 | +0.0396 | 10/11 |
| IMG_7369 | +0.0707 | 9/11 | +0.0744 | 10/11 |

The combined mean changes are +0.0599 ArcFace and +0.0570 SFace. Both per-reference minima are higher with C in both networks. C also has lower sampled standard deviation for every held-out/network pair. These are descriptive measurements from one seed and one short action, not calibrated identity confidence, a statistical significance claim, or proof of generalization.

Both the standard all-samples sheet and compact phone sheet were inspected. C keeps a more restrained, mostly closed-mouth smile in the samples after the opening, while B changes its mouth and expression more. Both raise an open hand; at 3 seconds C's hand remains partly raised while B's has lowered. C has lowered it by the next sampled 3.5-second view. These expression and timing differences can affect face scores and overall preference. Full-clip playback is still needed to assess natural motion and transitions.

The phone sheet uses four predetermined timestamps: 0.5s, 1.5s, 3s, and the final 5.125s frame. It is only a compact visual review; every half-second sample plus the final frame remains in the standard sheet and numerical evaluation. No sample was removed or chosen by its score.

Verification passed: all 36 original A/B artifact hashes are unchanged; the rerun B summary exactly reproduces the original B summary; both comparison clips have matching 124 readable frames at 768 x 1024 and 24 fps; all 11 post-zero samples in each have exactly one selected face. Matching timestamps and first-frame exclusion were asserted. Syntax and output-preservation guards passed. See verification.json, matched-results.json and matched-scores.csv.

Only evaluate_pair.py and the new evaluation-B-C artifacts were written for this extension. The evaluator uses CPUExecutionProvider through the existing Faces class; it performs no training, conditioning, rendering, GPU work or app edits.

Reproduce from the trial directory:

```powershell
& 'C:\AI\Comfy-runtime-cu130\Scripts\python.exe' .\evaluate_pair.py --baseline B-adapter-0.8 --variant C-trained-with-portraits
```
