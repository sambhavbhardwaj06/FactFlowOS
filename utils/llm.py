from __future__ import annotations
import os
from functools import lru_cache
from langchain_core.language_models.chat_models import BaseChatModel

@lru_cache(maxsize=8)
def get_llm(temperature: float = 0) -> BaseChatModel:
    # Normalize the provider name from .env
    provider = os.environ.get("LLM_PROVIDER", "google").lower().strip()

    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        api_key = os.environ.get("GOOGLE_API_KEY", "")
        if not api_key:
            raise EnvironmentError("GOOGLE_API_KEY is not set in .env")
        
        # Switched to gemini-2.5-flash for 2026 stability and free-tier access
        return ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            temperature=temperature,
            google_api_key=api_key,
        )

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise EnvironmentError("ANTHROPIC_API_KEY is not set in .env")
        return ChatAnthropic(
            model="claude-3-5-sonnet-20241022",
            temperature=temperature,
            anthropic_api_key=api_key,
        )

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}. Use 'google' or 'anthropic'.")