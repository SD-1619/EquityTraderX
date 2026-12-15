"""LLM factory - returns the right LangChain client from a model string.

Model string conventions:
  claude-*            → Anthropic  (ANTHROPIC_API_KEY)
  xai/<model>        → xAI Grok   (XAI_API_KEY, OpenAI-compatible)
  gemini/<model>     → Google     (GOOGLE_API_KEY)
  gpt-* / openai/*   → OpenAI     (OPENAI_API_KEY)
"""
import os
import logging

logger = logging.getLogger(__name__)


def get_provider(model: str) -> str:
    """Return canonical provider string for a model identifier."""
    if model.startswith("xai/"):
        return "xai"
    if model.startswith("gemini/"):
        return "gemini"
    if model.startswith("gpt") or model.startswith("openai/"):
        return "openai"
    return "anthropic"


def build_llm(model: str, temperature: float = 0.1):
    """Construct the appropriate LangChain chat model for *model*."""
    from dotenv import load_dotenv
    load_dotenv()

    provider = get_provider(model)

    if provider == "xai":
        from langchain_openai import ChatOpenAI
        model_name = model[len("xai/"):]
        return ChatOpenAI(
            model=model_name,
            base_url="https://api.x.ai/v1",
            api_key=os.getenv("XAI_API_KEY", ""),
            temperature=temperature,
        )

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        model_name = model[len("gemini/"):]
        return ChatGoogleGenerativeAI(model=model_name, temperature=temperature)

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        model_name = model[len("openai/"):] if model.startswith("openai/") else model
        return ChatOpenAI(model=model_name, temperature=temperature)

    # Default: Anthropic
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=model, temperature=temperature)
