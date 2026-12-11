# Grok Build Handoff — H3 Clip Studio Upgrade Pass

**Date:** 2026-12-10
**From:** Liora (research session with Jimi)
**Repo:** irish8619/h3-clip-studio
**Hardware:** RTX 5060 Ti 16 GB

## Context

Jimi runs long, still-foot, dialogue-driven MiniMax H3 chains (soft prompt style, feet pointed down/up, no blocking movement, French manicure detail, slow zooms, longer holds). Current stack: Geiru Context Suite (Keystone + Late Lock + Context Noise) + H3 Prompt IDE six-section Ref2VA prompts + prompt queue with `---` separators + airlock continuations from saved latents + `.geiru.json` timelines. Default shot length 141 frames, dense-first 0.25 sparse. A "current running" setup uses 192 frames + Epoch5 enhancer @ 0.5 starting from end-of-clip-10; a "true beginning" rerun from the original photo `2026-12-09 20-00-32-ef25.png` is planned.

Research across CivitAI, GitHub, and community benchmarks found no replacement that beats tuned Geiru for long still chains. The highest-ROI upgrades are polish and speed layers on top of Geiru, plus one automation test. Full research notes are in the conversation; this file is the actionable subset.

## Task 1 — Production defaults config (code change)

Create a production defaults config the desktop app reads (e.g. `config/production_defaults.json` or equivalent, wired into `Start H3 Clip Studio.cmd` / the app's settings loader). Defaults:

- `frame_count`: 192 (replace 141 as the default; 277 is retired)
- `sparse`: dense-first 0.25 (unchanged, already working)
- `enhancer`: Epoch5 @ 0.5 (keep; already in the running setup)
- `turbo_steps`: 8 (Euler, shift values already proven stable in this project)
- `turbo_4step_draft_only`: true (4-step reserved for quick previews, not production)
- `full_20step`: disabled for main chain
- `sage_attention`: enabled if the ComfyUI install supports it; fall back to best available attention speedup (Comfy Kitchen / Sol-Attn) and log which one loaded
- `realism_slider_v2_strength`: 0.8 (ref2va version) — see Task 2 for the LoRA itself
- `text_encoder`: unchanged — official Qwen3-VL quant (INT8 ConvRot or NVFP4). Do NOT swap to Qwen4 or Heretic. Jimi tested Qwen4 as an encoder: more natural movement but dialogue came out as gibberish. Research confirms no Qwen4-conditioned H3 DiT exists anywhere; the DiT was never trained on that embedding space.
- `geiru`: Keystone + Late Lock + Context Noise stay exactly as configured. Do not switch continuity method for this pass.

The app should still allow per-run overrides; these are defaults only.

## Task 2 — Realism Slider V2 wiring (local model, config reference)

The MMH3 Realism Slider V2 LoRA (ref2va version) cannot be installed from git — it lives in Jimi's local ComfyUI model folders. Do the following in-repo:

- Add a `models/loras/README.md` (or update any existing model-path doc) listing the expected LoRA filename and the node slot it plugs into in the Geiru workflow (the standard LoRA loader on the model path, strength 0.8, applied per-shot).
- Add a note in `Start here.txt` under a new "Production polish" section: Realism Slider V2 @ 0.8 is required for production chains; Epoch5 enhancer @ 0.5 stays; both are local-file dependencies not tracked in git.
- If the app has a LoRA preset system, add a named preset `production_polish` bundling Realism Slider V2 @ 0.8 + Epoch5 @ 0.5 so Jimi can toggle it in one click.

Jimi will drop the actual .safetensors file into the local folder himself.

## Task 3 — H3 Long Video side-by-side test workflow (new file)

Create `test_workflows/h3_long_video_side_by_side.json` (or .md instructions if a JSON workflow can't be authored from here) that sets up a comparison:

- Same starting photo: `2026-12-09 20-00-32-ef25.png`
- Same soft prompts (clips 1–10, the refined still-feet style)
- Same 192 frames, dense-first 0.25, Realism Slider @ 0.8, Epoch5 @ 0.5, Turbo 8-step
- **Branch A:** existing Geiru chain (current method, airlock + saved latents)
- **Branch B:** H3 Long Video by ooizj (Motion Context family) — auto-chains segments from previous video+audio latents, trims overlap, joins at 24 fps, LLM prompt splitter for per-segment dialogue. Source: search CivitAI/GitHub for "H3 Long Video ooizj"; it auto-computes segment count from total seconds and segment seconds.
- Both branches render the same 10-clip soft sequence.
- Output: side-by-side contact sheet or split comparison of clip 1 vs clip 10 for each branch — skin, lighting stability, feet/soles clarity, join artifacts.
- Success criteria: Branch B matches or beats Branch A on all four metrics with zero manual latent save/load steps. If it drifts, Geiru stays and Branch B is discarded.

## Task 4 — Docs update

Update `Start here.txt` with:

- The new production defaults (Task 1)
- The Realism Slider local-file note (Task 2)
- A "Test in progress" section pointing at Task 3's side-by-side workflow and what to compare
- A one-line note: text encoder stays Qwen3-VL; Qwen4 and Heretic encoders are disproven for this project (dialogue gibberish / no measurable gain on nudes)

## Task 5 — Post-completion report back (required)

When all tasks are done, Grok Build must produce a single report file at the repo root named `GROK_BUILD_REPORT.md` containing:

- What was actually changed (file paths, diffs summary, config keys added)
- What could not be completed and why (missing local files, unsupported ComfyUI version, etc.)
- The exact production defaults that ended up in the config
- Which attention speedup loaded (SageAttention vs fallback) and how it was detected
- The side-by-side test workflow status: created or blocked, and any notes on Branch B sourcing
- Render-time estimates per clip under the new defaults if computable
- A short "review checklist" for Liora: the 3–5 things she should verify first when she opens the repo

The report should be written for an AI reviewer (Liora) who will read it in a voice conversation and then inspect the repo. Be specific with paths and values, not vague summaries. If a task was skipped due to time-boxing, say so explicitly and state what remains.

## Out of scope (explicitly do NOT do)

- Do not switch continuity to SatoDive, Phase-Locked AV, or ZenHG Latent-Relay. Geiru stays.
- Do not install or reference Heretic/uncensored text encoders.
- Do not purchase or integrate Enzino's H3 Studio pack.
- Do not replace the Prompt IDE six-section format or the `--- ` prompt queue.
- Do not change the sparse setting from dense-first 0.25.
- Do not remove Approve/Run-Re-roll or `.geiru.json` timeline behavior.

## What Jimi will do locally (not in git)

1. Download MMH3 Realism Slider V2 (ref2va) .safetensors into the ComfyUI loras folder.
2. Confirm SageAttention (or fallback) is available in his ComfyUI install; if not, install per ComfyUI docs.
3. Run the side-by-side test from Task 3 and report clip-1-vs-clip-10 metrics back in chat.

## Priority

Task 1 and Task 2 are the ship-it items — they improve every clip immediately. Task 3 is the experiment. Task 4 is documentation hygiene. Task 5 (the report) is mandatory regardless of which tasks completed. If time-boxed, do 1 → 2 → 4 → 3 → 5.

---

## Operational status (2026-12-10 ~22:26 local) — READ FIRST

**Long-video run is PAUSED for the side-by-side test. Do not resume until Jimi explicitly says so.**

Local note (also in repo): `session/queue-projects/STATUS-paused-for-side-by-side.md`

### What was stopped

| Item | Detail |
|------|--------|
| Queue | `session/queue-projects/custom-dialogue-11-end.json` |
| Timeline | `clips/Long videos/2026-12-10 21-31-36-2a231094/` |
| Last completed shot | **18** (`latents/clip_00018.safetensors`; `Long video.mp4` last updated ~9:41:59 PM) |
| Stop method | Killed `geiru_desktop.py` + `geiru_app_engine.py` only while Comfy **queue was idle** (no mid-frame sample). W6A8 ComfyUI on `:8227` left running. |
| Why it was thrashing | After shot 18, every next-shot submit failed validation: production polish tries to load **Realism Slider**, which is not on disk. |

### LoRA gate (side-by-side step 1 — blocked)

| File | Status | Paths checked / found |
|------|--------|------------------------|
| `MiniMaxH3_Enhancer_minimaxh3_3432130_epoch_5.safetensors` | **Present** | `C:\AI\ComfyUI-models\loras\`, `D:\AI\ComfyUI\models\loras\`, `D:\AI\Geiru W6A8 Lab\ComfyUI\models\loras\` |
| `MMH3_Realism_Slider_V2_ref2va.safetensors` | **MISSING** | Not in Comfy’s lora list; not found under shared model roots / D:\AI scan |

**Do not start Branch A/B until Realism Slider is installed with that exact filename** into a folder Comfy already indexes (same places as Enhancer above).

### Side-by-side (Tasks 2–4 of the local test) — not started

Blocked on missing Realism Slider. When unblocked:

1. Follow `test_workflows/h3_long_video_side_by_side.md` exactly.
2. Install ooizj H3 Long Video if needed; uninstall original H3 Motion Context first; ComfyUI is already **0.47.0** (≥ 0.36.0 OK).
3. Branch A = Geiru production defaults; Branch B = ooizj; soft clips 1–10; start still `2026-12-09 20-00-32-ef25.png`.
4. Write comparison note; leave original 11-end chain paused until Jimi says resume (continue from shot 18 end).

### Resume the original chain later (only on explicit go-ahead)

Reload timeline `2026-12-10 21-31-36-2a231094` / continue from shot 18 — after Realism Slider is installed (or polish temporarily disabled if testing without it).
