"""Retry decorator with exponential backoff for LLM rate-limit errors."""
import time
import random
import logging
from functools import wraps

logger = logging.getLogger(__name__)


class RateLimitError(Exception):
    """Raised when all retries are exhausted on a rate-limit error."""


def _is_rate_limit_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    if "rate limit" in msg or "429" in msg:
        return True
    # Check well-known SDK types without hard imports
    try:
        import anthropic
        if isinstance(exc, anthropic.RateLimitError):
            return True
    except Exception:
        pass
    try:
        import openai
        if isinstance(exc, openai.RateLimitError):
            return True
    except Exception:
        pass
    try:
        from google.api_core.exceptions import ResourceExhausted
        if isinstance(exc, ResourceExhausted):
            return True
    except Exception:
        pass
    # HTTP response attribute check
    if getattr(exc, 'status_code', None) == 429:
        return True
    resp = getattr(exc, 'response', None)
    if resp is not None and getattr(resp, 'status_code', None) == 429:
        return True
    return False


def retry_on_rate_limit(max_retries: int = 3, base_delay: float = 2.0, max_delay: float = 60.0):
    """Decorator: retry *only* rate-limit errors with exponential backoff + jitter.

    Schedule: wait = min(base_delay * 2**attempt + uniform(0, base_delay), max_delay)
    On final failure raises RateLimitError.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    if not _is_rate_limit_error(exc):
                        raise
                    if attempt == max_retries:
                        raise RateLimitError(
                            f"Rate limit persisted after {max_retries} retries: {exc}"
                        ) from exc
                    delay = min(
                        base_delay * (2 ** attempt) + random.uniform(0, base_delay),
                        max_delay,
                    )
                    logger.warning(
                        f"Rate limit hit (attempt {attempt + 1}/{max_retries}), "
                        f"retrying in {delay:.1f}s - {exc}"
                    )
                    time.sleep(delay)
        return wrapper
    return decorator
