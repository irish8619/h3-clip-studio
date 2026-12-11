"""Stable model identifiers shared by the engine and its front ends."""

DEFAULT_MODEL = "triprism"
W6A8_MODEL = "triprism_w6a8"
W6A8_CHECKPOINT = "Sulphur3_10ErosMax_SingularityV2_TriPRISM_TurboFusion_realism_pruned_w6a8_g32.safetensors"
HER_MODEL = "triprism_her"
HER_LORA = "Her H3 Ref2VA 100 102602dd.safetensors"
HER_LORA_STRENGTH = 0.8
HER_TRIGGER = "ohwx woman"
MODEL_LABELS = {DEFAULT_MODEL: "TriPRISM TurboFusion", W6A8_MODEL: "TriPRISM TurboFusion W6A8",
                HER_MODEL: "TriPRISM + her trained likeness",
                "fast_h3_omni": "FastH3 Omni"}
FAST_H3_OMNI_CHECKPOINT = "fasth3_omniref_qad_nvfp4_comfy.safetensors"


def resolve_model(model=None):
    if model is None:
        return DEFAULT_MODEL
    if not isinstance(model, str) or model not in MODEL_LABELS:
        raise ValueError("Model must be one of: " + ", ".join(MODEL_LABELS))
    return model
