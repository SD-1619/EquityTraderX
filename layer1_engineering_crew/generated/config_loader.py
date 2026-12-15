"""Config loader - REQUIRED vs OPTIONAL keys per blueprint"""
import os
import yaml
import logging
from functools import lru_cache
from pathlib import Path
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

class ConfigurationError(Exception):
    pass

REQUIRED_KEYS = ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY']
OPTIONAL_KEYS = ['BRAVE_SEARCH_API_KEY', 'FINNHUB_API_KEY']

_PROVIDER_KEY_MAP = {
    'anthropic': 'ANTHROPIC_API_KEY',
    'openai': 'OPENAI_API_KEY',
    'gemini': 'GOOGLE_API_KEY',
    'xai': 'XAI_API_KEY',
}


def get_required_keys_for_configs(config_names: List[str]) -> List[str]:
    """Return the env-var keys required by the providers used in the given configs."""
    needed: set = set()
    for config_name in config_names:
        try:
            models = load_models_config(config_name)
        except Exception:
            continue
        for model_str in models.values():
            if not isinstance(model_str, str):
                continue
            if model_str.startswith('xai/'):
                needed.add('XAI_API_KEY')
            elif model_str.startswith('gemini/'):
                needed.add('GOOGLE_API_KEY')
            elif model_str.startswith('gpt') or model_str.startswith('openai/'):
                needed.add('OPENAI_API_KEY')
            else:
                needed.add('ANTHROPIC_API_KEY')
    return sorted(needed)


def validate_api_keys() -> None:
    """Raise ConfigurationError for ALL missing REQUIRED keys at once"""
    missing_required = [k for k in REQUIRED_KEYS if not os.getenv(k)]

    if missing_required:
        raise ConfigurationError(
            f"Missing REQUIRED API keys: {', '.join(missing_required)}. "
            f"Set via environment variables. Optional: {', '.join(OPTIONAL_KEYS)}"
        )

    missing_optional = [k for k in OPTIONAL_KEYS if not os.getenv(k)]
    if missing_optional:
        logger.warning(f"Missing OPTIONAL keys (degraded behavior): {', '.join(missing_optional)}")

@lru_cache(maxsize=3)
def load_models_config(config_name: str = 'A') -> Dict[str, str]:
    """Load model assignments, validate names"""
    config_file = Path(__file__).parent / "config" / "models.yaml"
    if not config_file.exists():
        raise FileNotFoundError(f"{config_file} missing")
    
    with open(config_file) as f:
        data = yaml.safe_load(f)
    
    config_models = data.get(f'config_{config_name.lower()}', {})
    
    # Validate model names
    malformed = []
    for agent, model in config_models.items():
        if not isinstance(model, str) or len(model) < 5:
            malformed.append(f"{agent}: {model}")
    
    if malformed:
        logger.warning(f"Malformed model names in {config_name}: {malformed}")
    
    logger.info(f"Loaded {config_name} models: {config_models}")
    return config_models

def load_watchlist() -> List[str]:
    """Load 8-ticker rotation"""
    watchlist_file = Path(__file__).parent / "config" / "watchlist.yaml"
    if not watchlist_file.exists():
        logger.warning("watchlist.yaml missing, using default")
        return ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'TSLA', 'RIVN', 'LCID']
    
    with open(watchlist_file) as f:
        data = yaml.safe_load(f)
    
    return data['rotation_order']

def load_simulation_config() -> Dict[str, Any]:
    """Load capital, risk limits"""
    sim_file = Path(__file__).parent / "config" / "simulation.yaml"
    if not sim_file.exists():
        logger.warning("simulation.yaml missing, using defaults")
        return {
            'starting_capital': 100000.0,
            'risk_limits': {'max_position_pct': 0.15, 'max_sector_pct': 0.40, 'min_cash_pct': 0.05}
        }
    
    with open(sim_file) as f:
        return yaml.safe_load(f)
