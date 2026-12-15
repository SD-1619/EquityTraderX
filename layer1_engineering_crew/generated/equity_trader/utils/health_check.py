"""Startup health check - verifies API keys, LLM reachability, and DB writability."""
import os
import logging
from typing import Dict, List, Any
from .llm_factory import build_llm

logger = logging.getLogger(__name__)

_PROVIDER_KEY_MAP = {
    'anthropic': 'ANTHROPIC_API_KEY',
    'openai': 'OPENAI_API_KEY',
    'gemini': 'GOOGLE_API_KEY',
    'xai': 'XAI_API_KEY',
}

_PROVIDER_TEST_MODEL = {
    'anthropic': 'claude-haiku-4-5-20251001',
    'openai': 'gpt-4o-mini',
    'gemini': 'gemini/gemini-2.5-pro',
    'xai': 'xai/grok-3-mini-fast',
}


def _collect_providers(configs_to_run: List[str], models_config: Dict[str, Any]) -> set:
    """Return the set of unique providers needed by the active configs."""
    providers = set()
    for config_name in configs_to_run:
        key = f'config_{config_name.lower()}'
        cfg = models_config.get(key, {})
        for model_str in cfg.values():
            if not isinstance(model_str, str):
                continue
            if model_str.startswith('xai/'):
                providers.add('xai')
            elif model_str.startswith('gemini/'):
                providers.add('gemini')
            elif model_str.startswith('gpt') or model_str.startswith('openai/'):
                providers.add('openai')
            else:
                providers.add('anthropic')
    return providers


def run_health_check(configs_to_run: List[str], models_config: Dict[str, Any]) -> bool:
    """Run pre-flight checks. Returns True only if everything passes."""
    results: Dict[str, str] = {}
    all_pass = True

    providers = _collect_providers(configs_to_run, models_config)

    # 1. API key presence
    for provider in providers:
        key = _PROVIDER_KEY_MAP.get(provider)
        if key and not os.getenv(key):
            results[f"key:{key}"] = f"FAIL - {key} not set"
            all_pass = False
        elif key:
            results[f"key:{key}"] = "PASS"

    # 2. One minimal LLM call per unique provider.
    # NOTE: These calls go directly through build_llm() - they intentionally bypass
    # all agent classes (NewsAnalyst, TechnicalAnalyst, etc.) and therefore bypass
    # token logging entirely. No rows are written to the token_usage table here.
    for provider in providers:
        test_model = _PROVIDER_TEST_MODEL.get(provider)
        if not test_model:
            results[f"llm:{provider}"] = "SKIP - no test model defined"
            continue
        api_key = _PROVIDER_KEY_MAP.get(provider, '')
        if api_key and not os.getenv(api_key):
            results[f"llm:{provider}"] = f"SKIP - API key missing"
            continue
        try:
            llm = build_llm(test_model, temperature=0.0)
            response = llm.invoke("Reply with OK")
            reply = getattr(response, 'content', str(response)).strip()
            results[f"llm:{provider}"] = f"PASS (reply: {reply[:20]!r})"
        except Exception as e:
            results[f"llm:{provider}"] = f"FAIL - {e}"
            all_pass = False

    # 3. SQLite writable
    try:
        from ..database.db import SQLiteDatabase
        db = SQLiteDatabase()
        db.create_tables()
        results["db:sqlite"] = "PASS"
    except Exception as e:
        results["db:sqlite"] = f"FAIL - {e}"
        all_pass = False

    # 4. Print summary table
    width = max(len(k) for k in results) + 2
    print("\n" + "=" * 60)
    print("  EquityTraderX - Startup Health Check")
    print("=" * 60)
    for check, status in results.items():
        icon = "OK" if status.startswith("PASS") or status.startswith("SKIP") else "!!"
        print(f"  {icon}  {check:<{width}}  {status}")
    print("=" * 60)
    print(f"  Result: {'ALL CHECKS PASSED' if all_pass else 'ONE OR MORE CHECKS FAILED'}")
    print("=" * 60 + "\n")

    return all_pass
