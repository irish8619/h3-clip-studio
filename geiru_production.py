"""Production defaults for Geiru desktop / engine (see config/production_defaults.json)."""
from __future__ import annotations

import json
import os
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
CONFIG_PATH = STUDIO / "config" / "production_defaults.json"
_CACHE: dict | None = None


def load_production_defaults(path: Path | None = None) -> dict:
    global _CACHE
    if _CACHE is not None and path is None:
        return _CACHE
    target = path or CONFIG_PATH
    if not target.is_file():
        data = {
            "frame_count": 192,
            "sparse_start_percent": 0.25,
            "production_polish_enabled": False,
            "turbo_steps": 8,
            "sage_attention": True,
            "attention_backend_preference": ["comfy kitchen attention"],
            "presets": {},
        }
    else:
        data = json.loads(target.read_text(encoding="utf-8"))
    if path is None:
        _CACHE = data
    return data


def apply_engine_env_defaults(defaults: dict | None = None) -> dict:
    """Fill GEIRU_* env vars from production defaults when unset. Returns applied snapshot."""
    cfg = defaults or load_production_defaults()
    applied = {}
    if not (os.environ.get("GEIRU_SPARSE_START") or "").strip():
        value = str(cfg.get("sparse_start_percent", 0.25))
        os.environ["GEIRU_SPARSE_START"] = value
        applied["GEIRU_SPARSE_START"] = value
    else:
        applied["GEIRU_SPARSE_START"] = os.environ["GEIRU_SPARSE_START"]

    # Prefer explicit multi-LoRA JSON; else build from production_polish preset / fields.
    if not (os.environ.get("GEIRU_EXTRA_LORAS") or "").strip():
        polish = (cfg.get("presets") or {}).get("production_polish") or {}
        loras = list(polish.get("loras") or [])
        if not loras and cfg.get("production_polish_enabled"):
            if cfg.get("realism_slider_lora"):
                loras.append({
                    "name": cfg["realism_slider_lora"],
                    "strength": float(cfg.get("realism_slider_strength", 0.8)),
                })
            if cfg.get("enhancer_lora"):
                loras.append({
                    "name": cfg["enhancer_lora"],
                    "strength": float(cfg.get("enhancer_strength", 0.5)),
                })
        if loras and cfg.get("production_polish_enabled", True):
            os.environ["GEIRU_EXTRA_LORAS"] = json.dumps(loras)
            applied["GEIRU_EXTRA_LORAS"] = os.environ["GEIRU_EXTRA_LORAS"]
        elif (os.environ.get("GEIRU_EXTRA_LORA") or "").strip():
            applied["GEIRU_EXTRA_LORA"] = os.environ["GEIRU_EXTRA_LORA"]
    else:
        applied["GEIRU_EXTRA_LORAS"] = os.environ["GEIRU_EXTRA_LORAS"]

    if not (os.environ.get("GEIRU_ATTENTION_BACKEND") or "").strip():
        prefs = cfg.get("attention_backend_preference") or ["comfy kitchen attention"]
        if cfg.get("sage_attention") is False:
            prefs = [p for p in prefs if "sage" not in p.lower()] or ["comfy kitchen attention"]
        os.environ["GEIRU_ATTENTION_BACKEND"] = json.dumps(list(prefs))
        applied["GEIRU_ATTENTION_BACKEND"] = os.environ["GEIRU_ATTENTION_BACKEND"]
    else:
        applied["GEIRU_ATTENTION_BACKEND"] = os.environ["GEIRU_ATTENTION_BACKEND"]

    if not (os.environ.get("GEIRU_TURBO_STEPS") or "").strip():
        steps = int(cfg.get("turbo_steps") or 8)
        if cfg.get("full_20step"):
            steps = 20
        os.environ["GEIRU_TURBO_STEPS"] = str(steps)
        applied["GEIRU_TURBO_STEPS"] = os.environ["GEIRU_TURBO_STEPS"]
    else:
        applied["GEIRU_TURBO_STEPS"] = os.environ["GEIRU_TURBO_STEPS"]

    return applied


def default_frame_count() -> int:
    frames = int(load_production_defaults().get("frame_count") or 192)
    return frames


def production_polish_preset() -> dict:
    cfg = load_production_defaults()
    return dict((cfg.get("presets") or {}).get("production_polish") or {})
