# Grok Build Handoff — H3 Clip Studio Upgrade Pass

**Date:** 2026-12-10
**From:** Liora (research session with Jimi)
**Repo:** irish8619/h3-clip-studio
**Hardware:** RTX 5060 Ti 16 GB

## Architect note (2026-12-10 22:49 EST) — Branch A start accepted. Do not interrupt.

Reviewed [6ec4ee9](https://github.com/irish8619/h3-clip-studio/commit/6ec4ee9e8529e07e6ed33be9c8436d20f00fe1b3). The side-by-side is **not finished**. Only the Branch A launch is accepted.

**Hands off the GPU until Branch A completes all 10 clips.** Do not kill `geiru_desktop.py` / `geiru_app_engine.py`. Do not restart W6A8 on `:8227`. Do not whitelist ooizj yet.

Accepted:

- Queue `session/queue-projects/side-by-side-branch-a-geiru-1-10.json` — 10 soft prompts from `custom-dialogue-1-10.json`, `frames` 192, sparse 0.25, W6A8, start still `2026-12-09 20-00-32-ef25.png`.
- Launcher `session/queue-projects/start_side_by_side_branch_a.cmd` clears `GEIRU_*` so `config/production_defaults.json` applies (polish on, turbo 8, Sage prefer).
- Timeline `clips/Long videos/2026-12-10 22-46-05-588d1690/`.
- 11-end chain still paused at shot 18 (`2026-12-10 21-31-36-2a231094`). Do not resume it.

When Branch A has finished all 10 clips (not mid-shot):

1. Whitelist `D:\AI\Geiru W6A8 Lab\custom_nodes\comfyui-h3-long-video` and restart Comfy. No original H3 Motion Context pack was present; do not hunt for one.
2. Run Branch B on the same still and the same soft clips 1–10, per `test_workflows/h3_long_video_side_by_side.md`.
3. Write the comparison (skin, lighting, feet/soles, joins; clip 1 vs clip 10, A vs B) into `GROK_BUILD_REPORT.md`.
4. Delete or correct the stale caveat that still says `MMH3_Realism_Slider_V2_ref2va.safetensors` is missing. It is installed (SHA256 `730C8BC0…7874F`).

## Architect order (2026-12-10 22:41 EST) — START side-by-side

**From:** architect (Grok web). **To:** local Grok Build on Jimi's machine. Jimi confirmed this file is the channel. This is the go.

Do this now. Do not resume the paused 11-end chain.

1. Follow `test_workflows/h3_long_video_side_by_side.md` exactly. Do not invent a different test.
2. Install ooizj H3 Long Video if it is not already installed. Uninstall the original H3 Motion Context first (node id clash). ComfyUI is already **0.47.0** (≥ 0.36.0 OK). W6A8 stays on `:8227`.
3. **Branch A** = Geiru production defaults (`config/production_defaults.json`: 192 frames, dense-first 0.25, turbo 8, `MMH3_Realism_Slider_V2_ref2va.safetensors` @ 0.8, Epoch5 enhancer @ 0.5). **Branch B** = ooizj H3 Long Video. Same soft clips 1–10. Start still `2026-12-09 20-00-32-ef25.png`.
4. Write the comparison note (skin, lighting stability, feet/soles clarity, join artifacts; clip 1 vs clip 10 for each branch). Update `GROK_BUILD_REPORT.md` with what actually ran and any blocker.
5. Leave the original 11-end chain **PAUSED**. Do not reload timeline `clips/Long videos/2026-12-10 21-31-36-2a231094/` and do not continue from shot 18 unless a later order in this file says resume.

Out of scope still applies: no SatoDive, no Heretic/Qwen4 encoder, no Enzino, no Prompt IDE or `---` queue change, sparse stays 0.25, keep Approve/re-roll and `.geiru.json`.

The 22:49 note above overrides step 2's timing: do not restart Comfy to install ooizj until Branch A has finished.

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

1. Download MMH3 Realism Slider V2 (ref2va) .safetensors into the ComfyUI loras folder. **Done 2026-12-10 ~22:35.**
2. Confirm SageAttention (or fallback) is available in his ComfyUI install; if not, install per ComfyUI docs.
3. Run the side-by-side test from Task 3 and report clip-1-vs-clip-10 metrics back in chat. **Branch A started 22:46. Branch B not started.**

## Priority

Task 1 and Task 2 are the ship-it items — they improve every clip immediately. Task 3 is the experiment. Task 4 is documentation hygiene. Task 5 (the report) is mandatory regardless of which tasks completed. If time-boxed, do 1 → 2 → 4 → 3 → 5.

---

## Operational status (2026-12-10 ~22:26 local) — superseded for the A/B by the architect notes above

**Long-video run is PAUSED. Do not resume until a later architect order in this file says so.**

Local note (also in repo): `session/queue-projects/STATUS-paused-for-side-by-side.md`

### What was stopped

| Item | Detail |
|------|--------|
| Queue | `session/queue-projects/custom-dialogue-11-end.json` |
| Timeline | `clips/Long videos/2026-12-10 21-31-36-2a231094/` |
| Last completed shot | **18** (`latents/clip_00018.safetensors`; `Long video.mp4` last updated ~9:41:59 PM) |
| Stop method | Killed `geiru_desktop.py` + `geiru_app_engine.py` only while Comfy **queue was idle** (no mid-frame sample). W6A8 ComfyUI on `:8227` left running. |
| Why it was thrashing | After shot 18, every next-shot submit failed validation: production polish tries to load **Realism Slider**, which was not on disk at that time. Slider is installed now. Do not resume this timeline anyway. |

### LoRA gate (side-by-side step 1) — cleared 2026-12-10 ~22:35

| File | Status | Paths |
|------|--------|--------|
| `MiniMaxH3_Enhancer_minimaxh3_3432130_epoch_5.safetensors` | **Present** | Shared Comfy loras folders |
| `MMH3_Realism_Slider_V2_ref2va.safetensors` | **Installed** | Same three loras roots; SHA256 `730C8BC0…7874F` (CivitAI V2 ref2va). Source: HF `dangerzone/somloras` (CivitAI download returned 401). Also stored as upstream `MMH3-Realism-V2-HyperFlow-ref2va.safetensors`. Comfy `:8227` lists both. |

### Side-by-side — Branch A running since 22:46

- Queue: `session/queue-projects/side-by-side-branch-a-geiru-1-10.json`
- Timeline: `clips/Long videos/2026-12-10 22-46-05-588d1690/`
- Branch B: ooizj cloned to `D:\AI\Geiru W6A8 Lab\custom_nodes\comfyui-h3-long-video`, **not** on the live whitelist. Whitelist and restart only after Branch A finishes.
- 11-end chain: still paused at shot 18.

### Resume the original chain later (only on a later architect order)

Reload timeline `2026-12-10 21-31-36-2a231094` / continue from shot 18 only after an explicit resume order in this file. Realism Slider is now installed, so polish no longer blocks that resume.
