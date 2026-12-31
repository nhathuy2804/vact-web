"""Shared AI runtime configuration and concurrency limits.

Leaf module imported by both ``app.py`` and ``services/ai_router.py`` to avoid
the circular import between them.
"""
import asyncio
import os


def bounded_env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


GEMINI_CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.8-flash")
GEMINI_CHAT_FALLBACK_MODEL = os.getenv("GEMINI_CHAT_FALLBACK_MODEL", "gemini-3.6-flash")
GEMINI_VISION_MODEL = os.getenv("GEMINI_VISION_MODEL", "gemini-3.8-flash")
GEMINI_VISION_FALLBACK_MODEL = os.getenv("GEMINI_VISION_FALLBACK_MODEL", "gemini-3.6-flash")
GROQ_CHAT_MODEL = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
GROQ_CHAT_FALLBACK_MODEL = os.getenv("GROQ_CHAT_FALLBACK_MODEL", "qwen/qwen3.8-27b")
OPENROUTER_CHAT_MODEL = os.getenv("OPENROUTER_CHAT_MODEL", "openai/gpt-oss-120b")
OPENROUTER_VISION_MODEL = os.getenv("OPENROUTER_VISION_MODEL", "google/gemini-3.8-flash")

# In-process admission control for the single Render web worker.
# Chat can run a few requests concurrently; expensive PDF Vision runs one at a time.
AI_CHAT_SEMAPHORE = asyncio.Semaphore(bounded_env_int("AI_CHAT_CONCURRENCY", 3, 1, 8))
AI_VISION_SEMAPHORE = asyncio.Semaphore(bounded_env_int("AI_VISION_CONCURRENCY", 1, 1, 2))
AI_CHAT_QUEUE_WAIT_SECONDS = bounded_env_int("AI_CHAT_QUEUE_WAIT_SECONDS", 12, 1, 30)
AI_VISION_QUEUE_WAIT_SECONDS = bounded_env_int("AI_VISION_QUEUE_WAIT_SECONDS", 15, 1, 30)
# Bound generated output so OpenRouter does not reserve a model-wide 65k token
# allowance when the account has a much smaller credit balance.
VISION_MAX_OUTPUT_TOKENS = bounded_env_int("VISION_MAX_OUTPUT_TOKENS", 8192, 1024, 12000)
# A full provider round can exceed the previous 80-second ceiling. Render web
# services support long-running HTTP responses; this budget remains bounded.
VISION_TOTAL_BUDGET_SECONDS = bounded_env_int("VISION_TOTAL_BUDGET_SECONDS", 300, 90, 900)
VISION_PROVIDER_TIMEOUT_SECONDS = bounded_env_int("VISION_PROVIDER_TIMEOUT_SECONDS", 60, 10, 180)
VISION_HTTP_TIMEOUT_SECONDS = bounded_env_int("VISION_HTTP_TIMEOUT_SECONDS", 65, 10, 240)
