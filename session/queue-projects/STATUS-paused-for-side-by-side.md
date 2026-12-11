# STATUS — long-video run paused for side-by-side test

**Time:** 2026-12-10 ~22:26 local  
**Action:** Paused / stopped. **Do not resume** the original long run until Jimi explicitly says so.

## What was running

- Queue: `session/queue-projects/custom-dialogue-11-end.json`
- Timeline: `clips/Long videos/2026-12-10 21-31-36-2a231094/`
- Last **completed** shot: **18** (`last_latent` = `latents/clip_00018.safetensors`, `Long video.mp4` updated 9:41:59 PM)
- Comfy queue was **idle** (no frame in flight) when stopped — engine was **retry-failing** the next shot on LoRA validation, not sampling mid-frame.

## Stop method

Stopped `geiru_desktop.py` + `geiru_app_engine.py` only. W6A8 ComfyUI on `:8227` left running. No interrupt of an in-progress sampler.

## LoRA gate (step 1) — cleared 2026-12-10 ~22:35

| File | Status |
|------|--------|
| `MiniMaxH3_Enhancer_minimaxh3_3432130_epoch_5.safetensors` | **Present** |
| `MMH3_Realism_Slider_V2_ref2va.safetensors` | **Installed** — downloaded from Hugging Face `dangerzone/somloras` (CivitAI 401 without login). SHA256 `730C8BC08184297C70B8225865778828BC935F3E1FF8BD2D7A382C737AB7874F` matches CivitAI V2 ref2va. Placed in `C:\AI\ComfyUI-models\loras\`, `D:\AI\ComfyUI\models\loras\`, and `D:\AI\Geiru W6A8 Lab\ComfyUI\models\loras\` (also kept upstream name `MMH3-Realism-V2-HyperFlow-ref2va.safetensors`). Comfy `:8227` already lists both names. |

Long run remains **paused** until Jimi says resume. Side-by-side can proceed when instructed.

## Resume later

Reload timeline `2026-12-10 21-31-36-2a231094` / continue from shot 18 end only after explicit go-ahead **and** after Realism Slider is in place (or production polish disabled if testing without it).


## Side-by-side STARTED 2026-12-10 22:46

Architect order GO. 11-end chain remains paused at shot 18.

- **Branch A queue:** `side-by-side-branch-a-geiru-1-10.json` — soft clips 1–10, 192f, W6A8, start still `2026-12-09 20-00-32-ef25.png`, production polish via engine defaults.
- **Branch B:** ooizj cloned; run after Branch A finishes (same GPU / `:8227`). No original H3 Motion Context pack was present to disable.
