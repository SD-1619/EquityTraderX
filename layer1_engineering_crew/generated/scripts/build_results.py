"""Rebuild evaluation_report.json from the DB and stored market prices (no network)."""
import sys
from pathlib import Path

_root = Path(__file__).parent.parent
sys.path.insert(0, str(_root))

import json
import sqlite3
import numpy as np
import pandas as pd
from collections import defaultdict
from equity_trader.evaluation.metrics import calculate_sharpe_ratio, calculate_alpha

DB_PATH = _root / "data" / "equitytraderx.db"
CSV_PATH = _root / "data" / "market_prices_2026-03.csv"
OUT_PATH = _root / "outputs" / "evaluation_report.json"
MD_PATH = _root / "outputs" / "comparison_report.md"

CONFIGS = ["A", "B", "C"]


def ro_conn():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)


def compute_config_metrics(conn, config_name, spy_daily_returns):
    # 1. Total return and Sharpe from portfolio_snapshots
    rows = conn.execute(
        "SELECT cycle_id, total_value, created_at FROM portfolio_snapshots "
        "WHERE config_name = ? ORDER BY id ASC",
        (config_name,),
    ).fetchall()

    seen = {}
    for cycle_id, total_value, created_at in rows:
        seen[cycle_id] = (total_value, created_at)

    values = [v for v, _ in seen.values()]
    timestamps = [ts for _, ts in seen.values()]

    total_return = 0.0
    sharpe = 0.0
    n_cycle_returns = 0
    per_cycle_returns = []
    if len(values) >= 2:
        total_return = (values[-1] - values[0]) / values[0]
        for i in range(1, len(values)):
            if values[i - 1] != 0:
                per_cycle_returns.append((values[i] - values[i - 1]) / values[i - 1])
        n_cycle_returns = len(per_cycle_returns)
        sharpe = calculate_sharpe_ratio(per_cycle_returns)

    # 2. Alpha vs SPY using stored CSV prices
    alpha = 0.0
    n_alpha_days = 0
    if len(timestamps) >= 2:
        daily_vals = defaultdict(list)
        for ts, v in zip(timestamps, values):
            daily_vals[ts[:10]].append(v)
        trading_days = sorted(daily_vals.keys())
        port_daily = []
        for i in range(1, len(trading_days)):
            prev_v = daily_vals[trading_days[i - 1]][-1]
            curr_v = daily_vals[trading_days[i]][-1]
            if prev_v != 0:
                port_daily.append((curr_v - prev_v) / prev_v)

        n = min(len(spy_daily_returns), len(port_daily))
        if n >= 2:
            alpha = calculate_alpha(spy_daily_returns[:n], port_daily[:n])
            n_alpha_days = n

    # 3. Avg groundedness
    g_rows = conn.execute(
        "SELECT groundedness_score FROM reflection_outputs "
        "WHERE config_name = ? AND groundedness_score IS NOT NULL",
        (config_name,),
    ).fetchall()
    scores = [r[0] for r in g_rows]
    avg_groundedness = float(np.mean(scores)) if scores else 0.0

    # 4. Veto rate
    total_reviews = conn.execute(
        "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ?", (config_name,)
    ).fetchone()[0]
    vetoed = conn.execute(
        "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ? AND decision = 'VETOED'",
        (config_name,),
    ).fetchone()[0]
    veto_rate = vetoed / total_reviews if total_reviews > 0 else 0.0

    # 5. Trades and cycles count
    n_trades = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE config_name = ?", (config_name,)
    ).fetchone()[0]
    n_cycles = conn.execute(
        "SELECT COUNT(*) FROM cycles WHERE config_name = ?", (config_name,)
    ).fetchone()[0]

    return {
        "total_return": round(total_return, 4),
        "sharpe_ratio": round(sharpe, 4),
        "alpha": round(alpha, 6),
        "avg_groundedness": round(avg_groundedness, 4),
        "veto_rate": round(veto_rate, 4),
        "n_trades": n_trades,
        "n_cycles": n_cycles,
        "n_cycle_returns": n_cycle_returns,
        "n_alpha_days": n_alpha_days,
    }


def compute_baselines(prices_df, conn):
    """SPY buy-and-hold and equal-weight buy-and-hold over the snapshot date range."""
    # Get the experiment date range from portfolio_snapshots
    row = conn.execute(
        "SELECT MIN(SUBSTR(created_at, 1, 10)), MAX(SUBSTR(created_at, 1, 10)) "
        "FROM portfolio_snapshots"
    ).fetchone()
    start_date, end_date = row

    tickers_8 = ["AAPL", "AMZN", "GOOGL", "LCID", "MSFT", "NVDA", "RIVN", "TSLA"]

    spy = prices_df[prices_df["ticker"] == "SPY"].sort_values("date")
    spy = spy[(spy["date"] >= start_date) & (spy["date"] <= end_date)]
    spy_return = 0.0
    if len(spy) >= 2:
        spy_return = (spy["close"].iloc[-1] - spy["close"].iloc[0]) / spy["close"].iloc[0]

    # Equal-weight buy-and-hold
    ew_returns = []
    for t in tickers_8:
        sub = prices_df[prices_df["ticker"] == t].sort_values("date")
        sub = sub[(sub["date"] >= start_date) & (sub["date"] <= end_date)]
        if len(sub) >= 2:
            ew_returns.append((sub["close"].iloc[-1] - sub["close"].iloc[0]) / sub["close"].iloc[0])
    ew_return = float(np.mean(ew_returns)) if ew_returns else 0.0

    return {
        "spy_buy_hold_return": round(spy_return, 6),
        "equal_weight_buy_hold_return": round(ew_return, 6),
        "start_date": start_date,
        "end_date": end_date,
    }


def main():
    prices_df = pd.read_csv(CSV_PATH)

    # SPY daily returns for alpha calculation
    spy = prices_df[prices_df["ticker"] == "SPY"].sort_values("date")
    spy_daily_returns = spy["close"].pct_change().dropna().tolist()

    conn = ro_conn()

    configs_data = {}
    extras_data = {}
    for cfg in CONFIGS:
        m = compute_config_metrics(conn, cfg, spy_daily_returns)
        configs_data[cfg] = {
            "total_return": m["total_return"],
            "sharpe_ratio": m["sharpe_ratio"],
            "alpha": m["alpha"],
            "avg_groundedness": m["avg_groundedness"],
            "veto_rate": m["veto_rate"],
        }
        extras_data[cfg] = {
            "n_trades": m["n_trades"],
            "n_cycles": m["n_cycles"],
            "n_cycle_returns": m["n_cycle_returns"],
            "n_alpha_days": m["n_alpha_days"],
        }

    # Determine winner by Sharpe
    winner = max(configs_data, key=lambda c: configs_data[c]["sharpe_ratio"])
    winner_reasoning = f"Best Sharpe ratio: {configs_data[winner]['sharpe_ratio']:.3f}"

    baselines = compute_baselines(prices_df, conn)
    conn.close()

    report = {
        "comparison": {
            "configs": configs_data,
            "winner": winner,
            "winner_reasoning": winner_reasoning,
        },
        "extras": {
            "per_config": extras_data,
            "baselines": baselines,
            "generated_from_tag": "experiment-2026-03",
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH}")

    # Comparison table: computed vs comparison_report.md
    md_values = {
        "A": {"total_return": 0.1033, "sharpe_ratio": 13.476, "alpha": 0.0046, "avg_groundedness": 5.32, "veto_rate": 0.033},
        "B": {"total_return": 0.2117, "sharpe_ratio": 19.418, "alpha": 0.0573, "avg_groundedness": 6.16, "veto_rate": 0.033},
        "C": {"total_return": 0.1003, "sharpe_ratio": 13.232, "alpha": 0.0354, "avg_groundedness": 5.48, "veto_rate": 0.0},
    }

    print("\n--- Comparison: computed vs comparison_report.md ---")
    print(f"{'Config':<8} {'Metric':<20} {'Computed':>12} {'Report':>12} {'Rel Diff':>10}")
    for cfg in CONFIGS:
        for metric in ["total_return", "sharpe_ratio", "alpha", "avg_groundedness", "veto_rate"]:
            computed = configs_data[cfg][metric]
            reported = md_values[cfg][metric]
            if reported != 0:
                rel_diff = abs(computed - reported) / abs(reported)
            elif computed != 0:
                rel_diff = 1.0
            else:
                rel_diff = 0.0
            flag = " ***" if rel_diff > 0.005 else ""
            print(f"{cfg:<8} {metric:<20} {computed:>12.6f} {reported:>12.6f} {rel_diff:>9.4%}{flag}")


if __name__ == "__main__":
    main()
