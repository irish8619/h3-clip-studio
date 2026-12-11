# Production polish LoRAs (local files — not in git)

Place these `.safetensors` files in your **ComfyUI `models/loras`** folder (the W6A8 Lab / studio loras path the Geiru graph already loads from). They are **not** tracked in this repo.

## Expected filenames

| Role | Filename | Default strength |
|------|----------|------------------|
| Realism Slider V2 (ref2va) | `MMH3_Realism_Slider_V2_ref2va.safetensors` | **0.8** |
| Epoch5 Enhancer | `MiniMaxH3_Enhancer_minimaxh3_3432130_epoch_5.safetensors` | **0.5** |

## Where they plug in

On TriPRISM W6A8, the desktop engine inserts `LoraLoaderModelOnly` node(s) on the **model path between** `UNETLoader` (`92:84`) and `ModelAttentionBackend` (`92:79`), before Keystone / sparse attention. Order for the `production_polish` preset:

1. Realism Slider V2 @ 0.8  
2. Epoch5 Enhancer @ 0.5  

Config source: `config/production_defaults.json` → `presets.production_polish`.  
Env override: `GEIRU_EXTRA_LORAS` (JSON list of `{name, strength}`). Legacy single LoRA: `GEIRU_EXTRA_LORA` + `GEIRU_EXTRA_LORA_STRENGTH`.

## Toggle

- **On (default):** `"production_polish_enabled": true` in `config/production_defaults.json`  
- **Off:** set that flag to `false`, or clear `GEIRU_EXTRA_LORAS` / set empty list before launch  

Jimi installs the Realism Slider file locally; the enhancer may already be present from prior runs.
