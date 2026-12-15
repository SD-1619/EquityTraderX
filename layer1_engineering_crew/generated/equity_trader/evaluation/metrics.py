"""Evaluation metrics calculator — reads from real DB data"""
import sqlite3
import numpy as np
from typing import Dict, List, Any
from ..database.db import SQLiteDatabase


def calculate_sharpe_ratio(returns: List[float], risk_free_rate: float = 0.02) -> float:
    """Annualized Sharpe ratio from per-cycle returns (20-min intervals)."""
    arr = np.array(returns)
    if len(arr) < 2 or np.std(arr) == 0:
        return 0.0
    # ~4914 cycles/year: 3 cycles/hour × 6.5 hours/day × 252 trading days
    cycles_per_year = 252 * 6.5 * 3
    excess = arr - risk_free_rate / cycles_per_year
    return float(np.mean(excess) / np.std(excess) * np.sqrt(cycles_per_year))


def calculate_alpha(benchmark_returns: List[float], portfolio_returns: List[float]) -> float:
    """Jensen's Alpha via OLS regression intercept."""
    if len(portfolio_returns) < 2 or len(portfolio_returns) != len(benchmark_returns):
        return 0.0
    try:
        _slope, intercept = np.polyfit(benchmark_returns, portfolio_returns, 1)
        return float(intercept)
    except Exception:
        return 0.0


class MetricsCalculator:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def _query(self, sql: str, params: tuple) -> list:
        with sqlite3.connect(self.db.db_path) as conn:
            return conn.execute(sql, params).fetchall()

    def get_config_metrics(self, config_name: str) -> Dict[str, Any]:
        """Compute all metrics from real DB rows for config_name."""

        # ── 1. Total return & Sharpe ─────────────────────────────────────────
        # One snapshot per cycle_id (last id wins for duplicates)
        snap_rows = self._query(
            """SELECT cycle_id, total_value, created_at
               FROM portfolio_snapshots
               WHERE config_name = ?
               ORDER BY id ASC""",
            (config_name,)
        )

        # Deduplicate: keep last snapshot per cycle
        seen: dict = {}
        for cycle_id, total_value, created_at in snap_rows:
            seen[cycle_id] = (total_value, created_at)

        values = [v for v, _ in seen.values()]
        timestamps = [ts for _, ts in seen.values()]

        total_return = 0.0
        sharpe = 0.0
        if len(values) >= 2:
            first_val, last_val = values[0], values[-1]
            # Return as a fraction (0.103 = 10.3%) so :.2% formatting works correctly
            total_return = (last_val - first_val) / first_val
            print(f"  [{config_name}] portfolio_snapshots: "
                  f"first={first_val:.4f}  last={last_val:.4f}  "
                  f"n_cycles={len(values)}  return={total_return:.4%}")

            per_cycle_returns = []
            for i in range(1, len(values)):
                if values[i - 1] != 0:
                    per_cycle_returns.append((values[i] - values[i - 1]) / values[i - 1])
            sharpe = calculate_sharpe_ratio(per_cycle_returns)
            print(f"  [{config_name}] sharpe_ratio={sharpe:.4f}  "
                  f"(from {len(per_cycle_returns)} per-cycle returns)")

        # ── 2. Alpha vs SPY ──────────────────────────────────────────────────
        alpha = 0.0
        if len(timestamps) >= 2:
            try:
                import yfinance as yf
                from datetime import datetime, timedelta
                from collections import defaultdict

                start_dt = timestamps[0][:10]
                end_dt = (
                    datetime.strptime(timestamps[-1][:10], "%Y-%m-%d") + timedelta(days=1)
                ).strftime("%Y-%m-%d")

                spy = yf.download("SPY", start=start_dt, end=end_dt, progress=False)
                if not spy.empty and len(spy) >= 2:
                    close = spy["Close"]
                    # yfinance may return MultiIndex DataFrame — squeeze to Series
                    if hasattr(close, "squeeze"):
                        close = close.squeeze()
                    spy_daily = close.pct_change().dropna().tolist()

                    # Aggregate portfolio snapshots to one-per-trading-day
                    daily_vals: dict = defaultdict(list)
                    for ts, v in zip(timestamps, values):
                        daily_vals[ts[:10]].append(v)
                    trading_days = sorted(daily_vals.keys())
                    port_daily = []
                    for i in range(1, len(trading_days)):
                        prev_v = daily_vals[trading_days[i - 1]][-1]
                        curr_v = daily_vals[trading_days[i]][-1]
                        if prev_v != 0:
                            port_daily.append((curr_v - prev_v) / prev_v)

                    n = min(len(spy_daily), len(port_daily))
                    if n >= 2:
                        alpha = calculate_alpha(spy_daily[:n], port_daily[:n])
                        print(f"  [{config_name}] alpha vs SPY={alpha:.6f}  "
                              f"(n_aligned_days={n})")
                    else:
                        print(f"  [{config_name}] alpha: not enough aligned days "
                              f"(spy={len(spy_daily)}, port={len(port_daily)}) -> 0.0")
                else:
                    print(f"  [{config_name}] alpha: SPY empty for {start_dt}->{end_dt} -> 0.0")
            except Exception as exc:
                print(f"  [{config_name}] alpha: yfinance error ({exc}) -> 0.0")

        # ── 3. Avg groundedness ──────────────────────────────────────────────
        rows = self._query(
            """SELECT groundedness_score
               FROM reflection_outputs
               WHERE config_name = ? AND groundedness_score IS NOT NULL""",
            (config_name,)
        )
        scores = [r[0] for r in rows]
        avg_groundedness = float(np.mean(scores)) if scores else 0.0
        print(f"  [{config_name}] groundedness: "
              f"n={len(scores)}  avg={avg_groundedness:.4f}  "
              f"raw={[round(s, 2) for s in scores[:5]]}{'...' if len(scores) > 5 else ''}")

        # ── 4. Veto rate ─────────────────────────────────────────────────────
        total_reviews = self._query(
            "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ?",
            (config_name,)
        )[0][0]
        vetoed = self._query(
            "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ? AND decision = 'VETOED'",
            (config_name,)
        )[0][0]
        veto_rate = vetoed / total_reviews if total_reviews > 0 else 0.0
        print(f"  [{config_name}] veto_rate: {vetoed}/{total_reviews}={veto_rate:.4f}")

        return {
            "total_return":     round(total_return, 4),
            "sharpe_ratio":     round(sharpe, 4),
            "alpha":            round(alpha, 6),
            "avg_groundedness": round(avg_groundedness, 4),
            "veto_rate":        round(veto_rate, 4),
        }
