from typing import Dict, Optional
from pydantic import BaseModel


class ModelPricing(BaseModel):
    pricing_version: str = "2026-12-gemini-est"
    pricing_source: str = "Configured reference rates (estimated API cost, not billed invoice)"
    pricing_date: str = "2026-12-17"
    model_id: str
    currency: str = "USD"
    input_rate_per_1m: float
    output_rate_per_1m: float
    cached_input_rate_per_1m: float


# Versioned reference pricing table (USD per 1M tokens)
MODEL_PRICING_REGISTRY: Dict[str, ModelPricing] = {
    "gemini-3.5-flash-lite": ModelPricing(
        model_id="gemini-3.5-flash-lite",
        input_rate_per_1m=0.10,
        output_rate_per_1m=0.40,
        cached_input_rate_per_1m=0.025,
    ),
    "gemini-2.5-flash": ModelPricing(
        model_id="gemini-2.5-flash",
        input_rate_per_1m=0.15,
        output_rate_per_1m=0.60,
        cached_input_rate_per_1m=0.0375,
    ),
}


def get_model_pricing(model_id: str) -> ModelPricing:
    if model_id in MODEL_PRICING_REGISTRY:
        return MODEL_PRICING_REGISTRY[model_id]
    return MODEL_PRICING_REGISTRY["gemini-3.5-flash-lite"]


def estimate_cost_usd(
    model_id: str,
    input_tokens: Optional[int],
    output_tokens: Optional[int],
    cached_tokens: Optional[int] = None,
) -> Optional[float]:
    """
    Estimate API cost in USD from provider-reported token counts.
    Returns None when token counts are unavailable rather than fabricating $0.00.
    """
    if input_tokens is None and output_tokens is None:
        return None
    pricing = get_model_pricing(model_id)
    in_tok = max(0, input_tokens or 0)
    cached_tok = max(0, min(cached_tokens or 0, in_tok))
    billable_in = in_tok - cached_tok
    out_tok = max(0, output_tokens or 0)

    cost = (
        (billable_in / 1_000_000.0) * pricing.input_rate_per_1m
        + (cached_tok / 1_000_000.0) * pricing.cached_input_rate_per_1m
        + (out_tok / 1_000_000.0) * pricing.output_rate_per_1m
    )
    return round(cost, 8)
