# H3 Long Video side-by-side test (Branch A vs Branch B)

**Status:** Instructions only — a portable ComfyUI API JSON for Branch B could not be authored here without the installed ooizj node pack graph. Run locally after installing Branch B.

## Shared inputs (both branches)

| Setting | Value |
|---------|--------|
| Start still | `2026-12-09 20-00-32-ef25.png` (true clip-1 smile still) |
| Prompts | Soft still-feet clips **1–10** (same queue / same wording) |
| Frames | **192** |
| Sparse | Dense-first **0.25** then VSA 10% |
| LoRAs | Realism Slider V2 @ **0.8** + Epoch5 Enhancer @ **0.5** (`production_polish`) |
| Steps | Turbo **8** (Euler; project-proven shifts) |
| Continuity stack polish | Same prompt text; Branch A uses Geiru airlock/latents; Branch B uses its own segment join |

## Branch A — Geiru (current method)

1. Open **Make a Long Video.cmd** (defaults load from `config/production_defaults.json`).
2. Set model to **TriPRISM W6A8**.
3. Choose the start still above; paste soft prompts 1–10 with `---` separators.
4. Confirm length **192**, polish LoRAs present under ComfyUI `models/loras`.
5. Run queue. Keep `.geiru.json` + latents; do not Reset mid-chain.
6. Export / note paths for **clip 1** and **clip 10** (or the cumulative at those shot numbers).

## Branch B — H3 Long Video (ooizj / Motion Context family)

**Source:** https://github.com/ooizj/ComfyUI-H3-Long-Video (Comfy Registry: `comfyui-h3-long-video`; CivitAI workflow “H3 Long Video – One Prompt, Any Length”). Install into the W6A8 (or studio) `custom_nodes` tree per that repo’s README, restart ComfyUI, then open **H3 Long Video - Ref Prompt Builder**. Requires ComfyUI **0.36.0+**. **Uninstall original H3 Motion Context first** (same node ids).

Expected Branch B behavior (from public descriptions):

- Auto-chains segments from previous video + audio latents  
- Trims overlap and joins at **24 fps**  
- LLM / prompt splitter for per-segment dialogue  
- Segment count derived from total seconds ÷ segment seconds  

### Branch B run checklist

1. Load the ooizj Long Video workflow in ComfyUI (`http://127.0.0.1:8227` for W6A8 Lab if that is where the node pack is installed).
2. Point the start image at the same still as Branch A.
3. Feed the **same** soft dialogue/prompt text for ~10 segments totaling the same wall-clock length as Branch A’s 10×192 chain (usable seconds: first shot ~(192−17)/24, later ~(192−39)/24).
4. Match polish: same two LoRAs at 0.8 / 0.5 on the model path if the graph exposes a LoRA loader; same 8-step turbo if exposed.
5. Render the full 10-segment sequence with **zero** manual latent save/load.
6. Save **segment 1** and **segment 10** (or equivalent joined outputs).

If the pack is missing or the graph will not load, mark Branch B **blocked** in the run notes and keep Geiru as production.

## Comparison output

Build a contact sheet or `hstack` of:

1. Branch A clip 1 | Branch B clip 1  
2. Branch A clip 10 | Branch B clip 10  

Optional: full A/B for all ten if disk allows.

### Success criteria

Branch B **matches or beats** Branch A on all four:

1. Skin consistency  
2. Lighting stability (no progressive darken/grain)  
3. Feet / soles clarity (no toe morph spam)  
4. Join artifacts (airlock seams / cut pops)

If Branch B drifts on any metric, **Geiru stays**; discard Branch B for production.

## Suggested ffmpeg contact (local)

```bat
ffmpeg -y -i "branchA_clip01.mp4" -i "branchB_clip01.mp4" -filter_complex hstack -c:v libx264 -crf 18 "compare_clip01.mp4"
ffmpeg -y -i "branchA_clip10.mp4" -i "branchB_clip10.mp4" -filter_complex hstack -c:v libx264 -crf 18 "compare_clip10.mp4"
```

Place compares under `clips\Comparisons\` (or Geiru W6A8 Lab `benchmark\ab\side-by-side\`).

## Notes for Liora / Jimi

- Do **not** change Geiru sparse from 0.25 for this test.  
- Do **not** swap text encoder to Qwen4/Heretic.  
- Branch B JSON is intentionally `.md` until the node pack is installed and an exportable API graph can be saved from a working ComfyUI session.
