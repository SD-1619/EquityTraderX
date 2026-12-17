"""Rebuild evaluation_report.json from the DB and stored market prices (no network).

Returns are computed at market prices: cash after the trades so far plus holdings
valued at each day's close. The recorded portfolio_snapshots values use cost basis
and are affected by a paper trader accounting bug, so they are kept only for comparison.
"""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

_root = Path(__file__).resolve().parent.parent
DB_PATH = _root / "data" / "equitytraderx.db"
CSV_PATH = _root / "data" / "market_prices_2026-03.csv"
OUT_PATH = _root / "outputs" / "evaluation_report.json"

CONFIGS = ["A", "B", "C"]
TICKERS_8 = ["AAPL", "AMZN", "GOOGL", "LCID", "MSFT", "NVDA", "RIVN", "TSLA"]
START_DATE, END_DATE = "2026-03-24", "2026-03-30"
CAPITAL = 100000.0


def ro_conn():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)


def cycle_date(cycle_id):
    """cycle_id ends in _YYYYMMDD_HHMM; use it as the trade/snapshot date."""
    d = cycle_id.split("_")[-2]
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def trading_days(prices):
    days = sorted(prices["date"].unique())
    return [d for d in days if START_DATE <= d <= END_DATE]


def close_on(prices, ticker, day):
    row = prices[(prices["ticker"] == ticker) & (prices["date"] == day)]
    return float(row["close"].iloc[0])


def market_value_series(conn, prices, cfg):
    """Value at each trading day close: cash after trades up to that day + holdings at that close."""
    trades = conn.execute(
        "SELECT cycle_id, action, ticker, quantity, price FROM trades "
        "WHERE config_name = ? ORDER BY id", (cfg,)
    ).fetchall()
    out = []
    for day in trading_days(prices):
        cash, qty = CAPITAL, {}
        for cycle_id, action, ticker, q, p in trades:
            if cycle_date(cycle_id) > day:
                continue
            sign = 1 if action == "BUY" else -1
            cash -= sign * q * p
            qty[ticker] = qty.get(ticker, 0) + sign * q
        holdings = sum(q * close_on(prices, t, day) for t, q in qty.items() if q)
        out.append({"date": day, "cash": cash, "holdings": holdings, "value": cash + holdings})
    return out


def recorded_series(conn, cfg, days):
    """Recorded (cost-basis) snapshot value: last snapshot on or before each day."""
    rows = conn.execute(
        "SELECT cycle_id, total_value FROM portfolio_snapshots WHERE config_name = ? ORDER BY id",
        (cfg,),
    ).fetchall()
    out = []
    for day in days:
        vals = [v for cid, v in rows if cycle_date(cid) <= day]
        out.append(vals[-1] if vals else CAPITAL)
    return out


def baseline_series(prices):
    days = trading_days(prices)
    spy = [close_on(prices, "SPY", d) for d in days]
    spy_s = [CAPITAL * v / spy[0] for v in spy]
    rel = np.mean(
        [[close_on(prices, t, d) / close_on(prices, t, days[0]) for d in days] for t in TICKERS_8],
        axis=0,
    )
    return days, spy_s, [float(CAPITAL * r) for r in rel]


def main():
    prices = pd.read_csv(CSV_PATH)
    conn = ro_conn()
    days = trading_days(prices)

    configs, per_config, daily, recorded = {}, {}, {}, {}
    for cfg in CONFIGS:
        series = market_value_series(conn, prices, cfg)
        end = series[-1]
        rec = recorded_series(conn, cfg, days)

        g = [r[0] for r in conn.execute(
            "SELECT groundedness_score FROM reflection_outputs "
            "WHERE config_name = ? AND groundedness_score IS NOT NULL", (cfg,))]
        n_reviews = conn.execute(
            "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ?", (cfg,)).fetchone()[0]
        n_veto = conn.execute(
            "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ? AND decision = 'VETOED'",
            (cfg,)).fetchone()[0]

        configs[cfg] = {
            "market_value_return": round((end["value"] - CAPITAL) / CAPITAL, 4),
            "recorded_return": round((rec[-1] - CAPITAL) / CAPITAL, 4),
            "ending_market_value": round(end["value"], 2),
            "ending_cash_pct": round(end["cash"] / end["value"], 4),
            "avg_groundedness": round(float(np.mean(g)), 4) if g else 0.0,
            "veto_rate": round(n_veto / n_reviews, 4) if n_reviews else 0.0,
        }
        per_config[cfg] = {
            "n_trades": conn.execute(
                "SELECT COUNT(*) FROM trades WHERE config_name = ?", (cfg,)).fetchone()[0],
            "n_cycles": conn.execute(
                "SELECT COUNT(*) FROM cycles WHERE config_name = ?", (cfg,)).fetchone()[0],
        }
        daily[cfg] = [round(s["value"], 2) for s in series]
        recorded[cfg] = [round(v, 2) for v in rec]
    conn.close()

    _, spy_s, ew_s = baseline_series(prices)
    daily["SPY"] = [round(v, 2) for v in spy_s]
    daily["equal_weight"] = [round(v, 2) for v in ew_s]

    ranking = sorted(CONFIGS, key=lambda c: configs[c]["market_value_return"], reverse=True)
    report = {
        "comparison": {"configs": configs, "ranking_by_market_value_return": ranking},
        "extras": {
            "per_config": per_config,
            "baselines": {
                "spy_buy_hold_return": round(spy_s[-1] / CAPITAL - 1, 6),
                "equal_weight_buy_hold_return": round(ew_s[-1] / CAPITAL - 1, 6),
                "start_date": START_DATE,
                "end_date": END_DATE,
            },
            "daily_market_value": {"dates": days, **daily},
            "recorded_daily_value": {"dates": days, **recorded},
            "valuation_note": (
                "Market value = cash after trades so far + holdings at each day's close. "
                "Baselines are scaled to $100k at the March 24 close."
            ),
            "sharpe_alpha_removed": (
                "Only 5 daily market values; not enough data. The earlier values came from "
                "cost-basis snapshots affected by the accounting bug."
            ),
            "generated_from_tag": "experiment-2026-03",
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH}\n")

    b = report["extras"]["baselines"]
    lines = [
        "# EquityTraderX - A/B/C Config Comparison Report", "",
        "Returns value each config's holdings at the March 30 closing price. "
        "The earlier recorded returns were artifacts of a paper trader accounting bug.", "",
        "| Config | Return (market value) | Trades | Cash at end | Avg Groundedness | Veto Rate |",
        "|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        m = configs[c]
        lines.append(
            f"| {c} | {m['market_value_return']:.2%} | {per_config[c]['n_trades']} | "
            f"{m['ending_cash_pct']:.1%} | {m['avg_groundedness']:.2f} | {m['veto_rate']:.1%} |")
    lines += [
        f"| SPY buy and hold | {b['spy_buy_hold_return']:.2%} | n/a | n/a | n/a | n/a |",
        f"| Equal-weight 8 tickers | {b['equal_weight_buy_hold_return']:.2%} | n/a | n/a | n/a | n/a |",
        "",
    ]
    (OUT_PATH.parent / "comparison_report.md").write_text("\n".join(lines), encoding="utf-8")

    spy_r = report["extras"]["baselines"]["spy_buy_hold_return"]
    print(f"{'Config':<8}{'Recorded':>10}{'Market':>10}{'SPY':>10}{'Cash %':>9}{'End value':>12}")
    for c in CONFIGS:
        m = configs[c]
        print(f"{c:<8}{m['recorded_return']:>10.2%}{m['market_value_return']:>10.2%}"
              f"{spy_r:>10.2%}{m['ending_cash_pct']:>9.1%}{m['ending_market_value']:>12,.0f}")
    print(f"Equal-weight: {report['extras']['baselines']['equal_weight_buy_hold_return']:.2%}")
    print("Ranking:", ranking)


if __name__ == "__main__":
    main()
