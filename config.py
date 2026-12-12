from __future__ import annotations

import json
import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


CLAUDE_HAIKU_MODEL = "claude-haiku-5-5"


# USD per 1M tokens. Keep this small catalog versioned in code so usage
# events keep cost data even when no pricing override is configured.
DEFAULT_CLAUDE_MODEL_PRICING: dict[str, dict[str, str]] = {
    CLAUDE_HAIKU_MODEL: {"input": "0.10", "output": "0.50"},
    "claude-haiku-4-5-20251001": {"input": "1", "output": "5"},
    "claude-haiku-4-5": {"input": "1", "output": "5"},
    "claude-sonnet-4-6": {"input": "3", "output": "15"},
    "default": {"input": "1", "output": "5"},
}

# USD per processed page. OCR is billed by page, so its provider response has
# no token count from which a truthful cost could be derived. The default is
# the standard OCR 4.1 API price current when V6.20 was introduced; a deployed
# contract may replace it with MISTRAL_OCR_PAGE_PRICING_JSON.
DEFAULT_MISTRAL_OCR_PAGE_PRICING: dict[str, str] = {
    "mistral-ocr-4-1": "0.004",
    "mistral-ocr-latest": "0.004",
    "default": "0.004",
}

AI_COST_CATEGORIES = {"detection", "estimation", "price_source"}


def get_optional_secret(name: str, default: str | None = None) -> str | None:
    """Read runtime config from env first, then Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value

    try:
        import streamlit as st

        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass

    return default


def get_model_token_pricing(model: str, *, prompt_tokens: int = 0) -> dict[str, Decimal] | None:
    """Return USD-per-million-token pricing for a model when configured.

    Pricing changes over time, so we keep it in config/secrets instead of
    hard-coding vendor rates in application logic. Expected JSON shape:
    {"model-name": {"input": 1.0, "output": 5.0}}
    """
    pricing: dict[str, Any] = DEFAULT_CLAUDE_MODEL_PRICING
    raw = get_optional_secret("CLAUDE_MODEL_PRICING_JSON")

    if raw:
        try:
            override: dict[str, Any] = json.loads(raw)
            pricing = {**DEFAULT_CLAUDE_MODEL_PRICING, **override}
        except Exception:
            pricing = DEFAULT_CLAUDE_MODEL_PRICING

    model_pricing = pricing.get(model) or pricing.get("default")
    if model == CLAUDE_HAIKU_MODEL and prompt_tokens > 100_000:
        model_pricing = pricing.get(f"{model}-long-context") or {"input": "0.50", "output": "2.50"}
    if not model_pricing:
        return None

    return {
        "input": Decimal(str(model_pricing["input"])),
        "output": Decimal(str(model_pricing["output"])),
    }


def calculate_llm_cost_usd(
    *,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_input_tokens: int = 0,
    cache_read_input_tokens: int = 0,
    cache_creation_1h_input_tokens: int = 0,
) -> dict[str, str | None]:
    """Calculate token costs from real usage and configured model pricing."""
    prompt_tokens = input_tokens + cache_creation_input_tokens + cache_read_input_tokens
    pricing = get_model_token_pricing(model, prompt_tokens=prompt_tokens)
    if not pricing:
        return {
            "input_cost_usd": None,
            "output_cost_usd": None,
            "total_cost_usd": None,
        }

    million = Decimal("1000000")
    billable_input_tokens = Decimal(input_tokens)
    if model == CLAUDE_HAIKU_MODEL:
        cache_creation_5m = cache_creation_input_tokens - cache_creation_1h_input_tokens
        billable_input_tokens += (
            Decimal(cache_creation_5m) * Decimal("1.25")
            + Decimal(cache_creation_1h_input_tokens) * Decimal("2")
            + Decimal(cache_read_input_tokens) * Decimal("0.10")
        )
    input_cost = billable_input_tokens / million * pricing["input"]
    output_cost = Decimal(output_tokens) / million * pricing["output"]
    total_cost = input_cost + output_cost

    def money(value: Decimal) -> str:
        return str(value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))

    return {
        "input_cost_usd": money(input_cost),
        "output_cost_usd": money(output_cost),
        "total_cost_usd": money(total_cost),
    }


def calculate_ocr_page_cost_usd(
    *,
    model: str,
    pages_processed: int,
    annotated_pages: int = 0,
) -> dict[str, str | None]:
    """Calculate a page-priced OCR request from provider-reported pages."""
    if not 0 <= annotated_pages <= pages_processed:
        return {"input_cost_usd": None, "output_cost_usd": None, "total_cost_usd": None}

    override = {}
    pricing = DEFAULT_MISTRAL_OCR_PAGE_PRICING
    raw = get_optional_secret("MISTRAL_OCR_PAGE_PRICING_JSON")
    if raw:
        try:
            override = json.loads(raw)
            pricing = {**DEFAULT_MISTRAL_OCR_PAGE_PRICING, **override}
        except Exception:
            override = {}
            pricing = DEFAULT_MISTRAL_OCR_PAGE_PRICING

    per_page = pricing.get(model) or pricing.get("default")
    if per_page is None:
        return {"input_cost_usd": None, "output_cost_usd": None, "total_cost_usd": None}
    annotated_rate = override.get(f"{model}:annotated") or override.get(model) or override.get("default") or "0.005"
    total = (Decimal(pages_processed - annotated_pages) * Decimal(str(per_page))
             + Decimal(annotated_pages) * Decimal(str(annotated_rate)))
    money = str(total.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))
    return {"input_cost_usd": None, "output_cost_usd": None, "total_cost_usd": money}


def agent_cost_category(agent_name: str) -> str:
    """Classify every external AI request into an Admin cost column.

    Prefixes deliberately decouple the dashboard from agent/prompt version
    names. Unknown future external agents default to Detection so paid usage is
    never omitted from the total while a dedicated category is being added.
    """
    normalized = str(agent_name or "").strip().casefold()
    if normalized == "price_source" or normalized.startswith("price_source_"):
        return "price_source"
    if normalized == "estimation" or normalized.startswith("estimation_"):
        return "estimation"
    return "detection"
