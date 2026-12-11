"""Shared local writer selection; these names never authorize a model download."""

DEFAULT_WRITER_MODEL = "qwen3.5:9b"
WRITER_MODELS = ("gemma3:4b", "qwen3.5:9b", "gemma4:12b")


def validate_writer_model(model):
    """Require an explicit, exact local candidate name on model-bearing requests."""
    if not isinstance(model, str) or model not in WRITER_MODELS:
        raise ValueError("A supported local writer model must be specified.")
    return model


def writer_gpu_required_mib(model, context=2048):
    """Conservative admission estimates, not a guarantee of GPU residency.

    Budgets cover installed Q4 model weights, working space and a 2048-token
    context. Additional context reserves KV/workspace headroom, rounded up.
    Residency is still verified by the private runtime after inference.
    """
    validate_writer_model(model)
    if isinstance(context, bool) or not isinstance(context, int) or context <= 0:
        raise ValueError("The writer context size must be a positive integer.")
    base_mib, tokens_per_mib = {
        "gemma3:4b": (5500, 4),
        "qwen3.5:9b": (9000, 8),
        "gemma4:12b": (10500, 4),
    }[model]
    extra_tokens = max(0, context - 2048)
    return base_mib + (extra_tokens + tokens_per_mib - 1) // tokens_per_mib
