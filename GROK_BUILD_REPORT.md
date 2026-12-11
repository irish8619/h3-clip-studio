# GROK_BUILD_REPORT — H3 Clip Studio upgrade pass

**Date:** 2026-12-10  
**Repo:** irish8619/h3-clip-studio  
**Handoff:** `GROK_BUILD_HANDOFF.md` Tasks 1–5  

## What changed

| Path | Change |
|------|--------|
| `config/production_defaults.json` | **New.** Production defaults + `presets.production_polish`. |
| `geiru_production.py` | **New.** `load_production_defaults`, `apply_engine_env_defaults`, `default_frame_count`, `production_polish_preset`. |
| `geiru_app_engine.py` | Applies production env at import; dual LoRA chain (`GEIRU_EXTRA_LORAS` / legacy single); Sage→Kitchen attention probe via `ModelAttentionBackend` object_info; turbo steps from `GEIRU_TURBO_STEPS`; `engine-settings.json` records sparse start, attention, LoRAs, production env snapshot. |
| `geiru_desktop.py` | Default frame length from config (**192**); calls `apply_engine_env_defaults()` so GEIRU_* match the engine when unset. |
| `Make a Long Video.cmd` | Comment documenting which env vars override production defaults. |
| `models/loras/README.md` | **New.** Expected Realism Slider + Epoch5 filenames, strengths, model-path slot. |
| `Start here.txt` | Production defaults, Production polish, text-encoder note, Test in progress. |
| `test_workflows/h3_long_video_side_by_side.md` | **New.** Branch A (Geiru) vs Branch B (ooizj H3 Long Video) runbook + success criteria. |
| `GROK_BUILD_REPORT.md` | This file. |

### Config keys (`config/production_defaults.json`)

- `frame_count`: **192**
- `sparse_start_percent`: **0.25**
- `enhancer_lora` / `enhancer_strength`: Epoch5 @ **0.5**
- `realism_slider_lora` / `realism_slider_strength`: Realism Slider V2 ref2va @ **0.8**
- `production_polish_enabled`: **true**
- `turbo_steps`: **8**
- `turbo_4step_draft_only`: **true**
- `full_20step`: **false**
- `sage_attention`: **true**
- `attention_backend_preference`: `["sageattention", "comfy kitchen attention"]`
- `text_encoder` + note: Qwen3-VL only (no Qwen4/Heretic)
- `geiru`: keystone / late_lock / context_noise **true** (unchanged behavior)
- `presets.production_polish.loras`: Realism @ 0.8 then Enhancer @ 0.5

### Env applied when unset (`apply_engine_env_defaults`)

- `GEIRU_SPARSE_START`
- `GEIRU_EXTRA_LORAS` (JSON list when polish enabled)
- `GEIRU_ATTENTION_BACKEND` (JSON preference list)
- `GEIRU_TURBO_STEPS`

Explicit env always wins over the JSON file.

## Live ops update (2026-12-10 ~22:26) — also in `GROK_BUILD_HANDOFF.md`

- **11-end long run PAUSED** at completed **shot 18** (`clips/Long videos/2026-12-10 21-31-36-2a231094/`). Desktop/engine stopped with Comfy queue idle. **Do not resume until Jimi says so.** See `session/queue-projects/STATUS-paused-for-side-by-side.md`.
- **Side-by-side LoRA gate cleared (2026-12-10 ~22:35).** `MMH3_Realism_Slider_V2_ref2va.safetensors` installed (HF mirror of CivitAI V2 ref2va; SHA256 match). Epoch5 Enhancer already present. A/B test not auto-started; 11-end chain still paused at shot 18.
- W6A8 ComfyUI version observed: **0.47.0** (meets ≥0.36.0 for ooizj).

## What could not be completed / caveats

1. **Branch B API JSON** — Not authored. Pack must be installed locally (`https://github.com/ooizj/ComfyUI-H3-Long-Video`). Instructions are in `test_workflows/h3_long_video_side_by_side.md`. Requires ComfyUI **≥ 0.36.0**; uninstall original H3 Motion Context first (node id clash).
2. **Realism Slider / Enhancer weights** — Not in git (by design). Jimi must place `.safetensors` in ComfyUI `models/loras`. **As of 2026-12-10:** Enhancer is on disk; **Realism Slider V2 ref2va is still missing** and blocks production polish + the side-by-side gate.
3. **SageAttention detection** — Resolved at **render** time by probing live Comfy `/object_info/ModelAttentionBackend`. This report cannot assert which backend loads on Jimi’s box until a W6A8 shot runs; engine STATUS lines and `engine-settings.json` → `attention_backend` record the choice.
4. **Desktop one-click polish toggle UI** — No existing LoRA preset UI. Toggle is via `production_polish_enabled` / `GEIRU_EXTRA_LORAS`, not a new button.
5. **Out of scope honored** — Geiru continuity unchanged; no Qwen4/Heretic; no Enzino; Prompt IDE / `---` queue / sparse **0.25** / Approve·reroll / `.geiru.json` left alone.
6. **Soft 11–76 / true-beginning redo** — Not part of this handoff pass; still a separate production/render task for Jimi.

## Exact production defaults in config

```json
{
  "frame_count": 192,
  "sparse_start_percent": 0.25,
  "enhancer_lora": "MiniMaxH3_Enhancer_minimaxh3_3432130_epoch_5.safetensors",
  "enhancer_strength": 0.5,
  "realism_slider_lora": "MMH3_Realism_Slider_V2_ref2va.safetensors",
  "realism_slider_strength": 0.8,
  "production_polish_enabled": true,
  "turbo_steps": 8,
  "turbo_4step_draft_only": true,
  "full_20step": false,
  "sage_attention": true,
  "attention_backend_preference": ["sageattention", "comfy kitchen attention"],
  "text_encoder": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"
}
```

Verified with a clean env: `apply_engine_env_defaults()` → sparse `0.25`, steps `8`, dual LoRA JSON, attention preference list, frames `192`.

## Attention speedup — how detection works

1. Preference list from config / `GEIRU_ATTENTION_BACKEND`.
2. `_wire_attention_backend` queries `W6A8_URL` then studio `BASE_URL` for `ModelAttentionBackend` attention choices.
3. Case-insensitive match; if a preferred name contains `sage`, also accepts any available choice containing `sage`.
4. On miss, STATUS logs that Sage was requested but missing, then tries the next preference (typically **comfy kitchen attention**).
5. Chosen name is written to `ATTENTION_LOADED`, STATUS `Attention backend: …`, and `engine-settings.json`.

**Loaded backend on this machine during the handoff:** not exercised (no live W6A8 render in this pass). Expect Sage if installed; else Kitchen.

## Side-by-side test workflow status

- **Created:** `test_workflows/h3_long_video_side_by_side.md` (instructions + ffmpeg compare).
- **Blocked as JSON:** Branch B graph export needs the ooizj pack installed in ComfyUI.
- **Branch B source:** https://github.com/ooizj/ComfyUI-H3-Long-Video · Registry `comfyui-h3-long-video` · CivitAI model 2993319.
- **Success criteria:** B ≥ A on skin, lighting, feet/soles, joins with zero manual latent I/O; else keep Geiru.

## Render-time estimates (192f, turbo 8, dense-first 0.25)

Prior project timing (bedroom W6A8 sample): sparse vs dense ~**468 s vs ~710 s** at then-current length. Scaling is not linear with frame count; **192** is between 141 and 277.

Rough planning numbers for RTX **5060 Ti 16 GB** under new defaults (8-step, sparse start 0.25, dual LoRA — LoRA overhead usually small vs sampling):

| Shot | Frames | Rough wall clock |
|------|--------|------------------|
| First (no airlock trim) | 192 | ~6–9 min |
| Continuation | 192 | ~6–10 min |

10 soft clips ≈ **1–1.5+ hours** GPU time before joins/reviews. Dual LoRA + 192 vs older 141 may push toward the high end. Re-measure on first production shot and update if needed.

## Review checklist for Liora

1. Open `config/production_defaults.json` — confirm 192 / 0.25 / polish on / turbo 8 / Qwen3 note.  
2. Confirm `geiru_app_engine.py` STATUS / `engine-settings.json` after one W6A8 shot: `sparse_start_percent=0.25`, `extra_loras` length 2, `attention_backend` is Sage or Kitchen.  
3. Confirm desktop opens with **192** selected (`Make a Long Video.cmd`).  
4. Confirm Realism Slider file exists locally per `models/loras/README.md` (else polish will error).  
5. Skim `test_workflows/h3_long_video_side_by_side.md` — Branch B install warning (Motion Context uninstall + Comfy 0.36+).

## Side-by-side run (architect GO 2026-12-10 22:41)

- **Branch A STARTED** ~22:46 local: queue session/queue-projects/side-by-side-branch-a-geiru-1-10.json, timeline folder clips/Long videos/2026-12-10 22-46-05-588d1690/, start still 2026-12-09 20-00-32-ef25.png, 192f, production defaults (polish LoRAs + sparse 0.25 + turbo 8 via engine). Soft prompts 1–10 from custom-dialogue-1-10.json.
- **Branch B prep:** ooizj/ComfyUI-H3-Long-Video cloned to D:\AI\Geiru W6A8 Lab\custom_nodes\comfyui-h3-long-video. No separate H3 Motion Context pack was installed (nothing to uninstall). Pack is **not** on the live W6A8 whitelist yet — will whitelist + restart Comfy **after** Branch A finishes so Geiru sampling is not interrupted.
- **11-end chain:** still paused at shot 18; not resumed.

