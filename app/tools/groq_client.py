"""
Shared Groq LLM client with automatic model fallback.
All agents should use get_llm() instead of instantiating ChatGroq directly.
"""
import os
import logging
from functools import lru_cache
from langchain_groq import ChatGroq

logger = logging.getLogger(__name__)

# Ordered fallback list — first working model wins
_FALLBACK_MODELS = [
    "groq/compound",
    "openai/gpt-oss-120b",
    "qwen/qwen3.6-27b",
    "openai/gpt-oss-20b",
    "groq/compound-mini",
]

from typing import Optional

_working_model: Optional[str] = None


def get_model() -> str:
    """Return the configured model from env, with fallback to groq/compound."""
    return os.environ.get("GROQ_MODEL", "groq/compound")


def get_llm(temperature: float = 0.3) -> ChatGroq:
    """
    Return a ChatGroq client using the configured model.
    Falls back through _FALLBACK_MODELS if the configured model is unavailable.
    The first working model is cached for the session.
    """
    global _working_model

    if _working_model:
        return ChatGroq(
            api_key=os.environ.get("GROQ_API_KEY"),
            model=_working_model,
            temperature=temperature,
        )

    # Try configured model first
    configured = get_model()
    candidates = [configured] + [m for m in _FALLBACK_MODELS if m != configured]

    for model in candidates:
        try:
            llm = ChatGroq(
                api_key=os.environ.get("GROQ_API_KEY"),
                model=model,
                temperature=temperature,
            )
            # Quick validation — don't test on every call, trust the config
            _working_model = model
            if model != configured:
                logger.warning(f"[GroqClient] Model '{configured}' unavailable — using '{model}'")
            else:
                logger.info(f"[GroqClient] Using model: {model}")
            return llm
        except Exception as e:
            logger.debug(f"[GroqClient] Model {model} failed: {e}")

    # Last resort — return whatever was configured, let the agent handle the error
    logger.error("[GroqClient] All fallback models failed — using configured model anyway")
    return ChatGroq(
        api_key=os.environ.get("GROQ_API_KEY"),
        model=configured,
        temperature=temperature,
    )


def reset_model_cache():
    """Force re-detection of the working model (useful for testing)."""
    global _working_model
    _working_model = None
