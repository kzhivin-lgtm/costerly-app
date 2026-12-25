from __future__ import annotations

from pathlib import Path


PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
DETECTION_V5_REVIEW_PROMPT_PATH = PROMPTS_DIR / "detection_v5_review_prompt.md"
PRICE_SOURCE_PROMPT_PATH = PROMPTS_DIR / "price_source_agent_prompt.md"


def load_detection_v5_review_prompt() -> str:
    prompt = DETECTION_V5_REVIEW_PROMPT_PATH.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("Detection V5 review prompt is empty")
    return prompt


def load_price_source_agent_prompt() -> str:
    if not PRICE_SOURCE_PROMPT_PATH.exists():
        raise FileNotFoundError(f"Price source prompt not found: {PRICE_SOURCE_PROMPT_PATH}")
    prompt = PRICE_SOURCE_PROMPT_PATH.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError(f"Price source prompt is empty: {PRICE_SOURCE_PROMPT_PATH}")
    return prompt
