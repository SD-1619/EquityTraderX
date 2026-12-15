"""Config A/B/C comparator"""
from typing import Dict, Any, List
from .metrics import MetricsCalculator
from ..database.db import SQLiteDatabase


class ConfigComparator:
    def __init__(self, db: SQLiteDatabase):
        self.db = db
        self.metrics = MetricsCalculator(db)

    def compare_configs(self) -> Dict[str, Any]:
        """Side-by-side comparison of all three configs (A, B, C)."""
        return self.run_comparison(['A', 'B', 'C'])

    def run_comparison(self, configs: List[str]) -> Dict[str, Any]:
        """Side-by-side comparison of the given configs."""
        results = {}
        for config in configs:
            results[config] = self.metrics.get_config_metrics(config)

        # Determine winner by Sharpe ratio
        winner = max(configs, key=lambda c: results[c]['sharpe_ratio'])

        return {
            'configs': results,
            'winner': winner,
            'winner_reasoning': f"Best Sharpe ratio: {results[winner]['sharpe_ratio']:.3f}",
        }


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

    from equity_trader.database.db import SQLiteDatabase as _DB
    _db = _DB()
    _comp = ConfigComparator(_db)
    import json as _json
    print(_json.dumps(_comp.compare_configs(), indent=2))
