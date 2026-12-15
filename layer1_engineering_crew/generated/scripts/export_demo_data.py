"""Export demo data for the portfolio site."""
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
GEN_DIR = SCRIPT_DIR.parent
DB_PATH = GEN_DIR / "data" / "equitytraderx.db"
CSV_PATH = GEN_DIR / "data" / "market_prices_2026-03.csv"
REPORT_PATH = GEN_DIR / "outputs" / "evaluation_report.json"
OUT_DIR = Path(__file__).resolve().parents[3] / "docs" / "demo-data"

CONFIGS = ["A", "B", "C"]
CONFIG_MODELS = {"A": "Claude 3.5 Sonnet", "B": "xAI Grok-2", "C": "Mixed (Claude + Grok + Gemini)"}
TICKERS_8 = ["AAPL", "AMZN", "GOOGL", "LCID", "MSFT", "NVDA", "RIVN", "TSLA"]


def build_meta():
    return {
        "project": "EquityTraderX",
        "experiment_dates": {"start": "2026-03-24", "end": "2026-03-30"},
        "configs": {c: {"model": CONFIG_MODELS[c]} for c in CONFIGS},
        "starting_capital": 100000,
        "generated_from_tag": "experiment-2026-03",
        "repo_url": "https://github.com/SD-1619/EquityTraderX",
    }


def build_portfolio_series(conn, prices):
    series = {}
    snap_dates = conn.execute(
        "SELECT MIN(SUBSTR(created_at,1,10)), MAX(SUBSTR(created_at,1,10)) FROM portfolio_snapshots"
    ).fetchone()
    for cfg in CONFIGS:
        rows = conn.execute(
            "SELECT created_at, total_value FROM portfolio_snapshots WHERE config_name = ? ORDER BY id ASC",
            (cfg,),
        ).fetchall()
        series[cfg] = [{"t": r[0][:16], "value": round(r[1], 2)} for r in rows]

    spy = prices[prices["ticker"] == "SPY"].sort_values("date")
    spy_w = spy[(spy["date"] >= snap_dates[0]) & (spy["date"] <= snap_dates[1])]
    if len(spy_w) >= 2:
        scaled = (100000 * spy_w["close"].values / spy_w["close"].values[0]).tolist()
        series["SPY"] = [{"t": d, "value": round(v, 2)} for d, v in zip(spy_w["date"].tolist(), scaled)]

    ew_parts = []
    for t in TICKERS_8:
        sub = prices[prices["ticker"] == t].sort_values("date")
        sub = sub[(sub["date"] >= snap_dates[0]) & (sub["date"] <= snap_dates[1])]
        if len(sub) >= 2:
            ew_parts.append(sub["close"].values / sub["close"].values[0])
    if ew_parts:
        min_len = min(len(s) for s in ew_parts)
        ew_avg = (np.mean([s[:min_len] for s in ew_parts], axis=0) * 100000).tolist()
        dates = prices[prices["ticker"] == TICKERS_8[0]].sort_values("date")
        dates = dates[(dates["date"] >= snap_dates[0]) & (dates["date"] <= snap_dates[1])]["date"].tolist()[:min_len]
        series["equal_weight"] = [{"t": d, "value": round(v, 2)} for d, v in zip(dates, ew_avg)]

    return series


def build_funnel(conn):
    funnel = {}
    for cfg in CONFIGS:
        n_cycles = conn.execute("SELECT COUNT(*) FROM cycles WHERE config_name = ?", (cfg,)).fetchone()[0]
        n_buy = conn.execute(
            "SELECT COUNT(*) FROM coordinator_outputs WHERE config_name = ? AND recommendation = 'BUY'", (cfg,)
        ).fetchone()[0]
        n_approved = conn.execute(
            "SELECT COUNT(*) FROM risk_reviews WHERE config_name = ? AND decision = 'APPROVED'", (cfg,)
        ).fetchone()[0]
        n_trades = conn.execute("SELECT COUNT(*) FROM trades WHERE config_name = ?", (cfg,)).fetchone()[0]
        funnel[cfg] = {"cycles": n_cycles, "coordinator_buy": n_buy, "risk_approved": n_approved, "trades": n_trades}
    return funnel


def build_analyst_mix(conn):
    rows = conn.execute(
        "SELECT config_name, analyst_type, recommendation, COUNT(*) "
        "FROM analyst_outputs GROUP BY config_name, analyst_type, recommendation"
    ).fetchall()
    mix = {}
    for cfg, analyst, rec, cnt in rows:
        mix.setdefault(cfg, {}).setdefault(analyst, {})[rec] = cnt
    return mix


def build_agreement(conn):
    from scipy import stats as sp_stats

    rows = conn.execute(
        "SELECT config_name, cycle_id, recommendation FROM analyst_outputs"
    ).fetchall()
    by_cycle = {}
    for cfg, cid, rec in rows:
        by_cycle.setdefault((cfg, cid), []).append(rec)

    patterns = {}
    for (cfg, cid), recs in by_cycle.items():
        n_unique = len(set(recs))
        pat = "unanimous" if n_unique == 1 else ("three-way" if n_unique == 3 else "2-vs-1")
        patterns.setdefault(cfg, {}).setdefault(pat, 0)
        patterns[cfg][pat] += 1

    contingency = []
    for cfg in CONFIGS:
        contingency.append([patterns.get(cfg, {}).get(p, 0) for p in ["unanimous", "2-vs-1", "three-way"]])
    chi2, p_val, dof, _ = sp_stats.chi2_contingency(contingency)

    return {"counts": patterns, "chi2": round(chi2, 3), "p_value": round(p_val, 4), "dof": dof}


def build_speed(conn):
    rows = conn.execute(
        "SELECT config_name, cycle_id, timestamp FROM agent_activity_logs "
        "WHERE action IN ('selected_ticker', 'complete') ORDER BY config_name, cycle_id, timestamp"
    ).fetchall()
    durations = {}
    grouped = {}
    for cfg, cid, ts in rows:
        grouped.setdefault((cfg, cid), []).append(ts)
    for (cfg, cid), times in grouped.items():
        times_pd = pd.to_datetime(times)
        if len(times_pd) >= 2:
            dur = (times_pd.max() - times_pd.min()).total_seconds()
            durations.setdefault(cfg, []).append(round(dur, 1))
    return durations


def build_tokens(conn):
    rows = conn.execute(
        "SELECT config_name, agent_role, SUM(input_tokens), SUM(output_tokens) "
        "FROM token_usage GROUP BY config_name, agent_role"
    ).fetchall()
    result = {}
    for cfg, role, inp, out in rows:
        result.setdefault(cfg, {})[role] = {"input": inp, "output": out, "total": inp + out}
    return result


def build_groundedness(conn):
    rows = conn.execute(
        "SELECT config_name, cycle_id, groundedness_score FROM reflection_outputs "
        "WHERE groundedness_score IS NOT NULL"
    ).fetchall()
    result = {}
    for cfg, cid, score in rows:
        result.setdefault(cfg, []).append({"cycle_id": cid, "score": score})
    return result


def build_risk_audit(conn):
    trades = conn.execute(
        "SELECT config_name, cycle_id, ticker, quantity, price, total_value, portfolio_value_after FROM trades ORDER BY id"
    ).fetchall()
    audit = []
    for cfg, cid, ticker, qty, price, tv, pva in trades:
        rv = conn.execute(
            "SELECT portfolio_value, trade_value FROM risk_reviews WHERE cycle_id = ?", (cid,)
        ).fetchone()
        pv = rv[0] if rv else 100000
        snap = conn.execute(
            "SELECT positions FROM portfolio_snapshots "
            "WHERE config_name = ? AND created_at < (SELECT timestamp FROM cycles WHERE cycle_id = ?) "
            "ORDER BY id DESC LIMIT 1",
            (cfg, cid),
        ).fetchone()
        existing_value = 0
        if snap:
            positions = json.loads(snap[0])
            if ticker in positions:
                existing_value = positions[ticker]["quantity"] * price
        existing_pct = existing_value / pv if pv > 0 else 0
        new_pct = tv / pv if pv > 0 else 0
        projected_pct = existing_pct + new_pct
        audit.append({
            "config": cfg, "cycle_id": cid, "ticker": ticker,
            "existing_pct": round(existing_pct, 4), "new_pct": round(new_pct, 4),
            "projected_pct": round(projected_pct, 4), "over_limit": projected_pct > 0.15,
        })
    return audit


def build_example(conn, cycle_id, title, why):
    analysts = conn.execute(
        "SELECT analyst_type, recommendation, confidence, reasoning, key_evidence "
        "FROM analyst_outputs WHERE cycle_id = ?", (cycle_id,)
    ).fetchall()
    coord = conn.execute(
        "SELECT recommendation, confidence, reasoning, weights, analyst_consensus "
        "FROM coordinator_outputs WHERE cycle_id = ?", (cycle_id,)
    ).fetchone()
    risk = conn.execute(
        "SELECT decision, explanation, position_check, sector_check, cash_check, trade_value, portfolio_value "
        "FROM risk_reviews WHERE cycle_id = ?", (cycle_id,)
    ).fetchone()
    refl = conn.execute(
        "SELECT groundedness_score, evidence_coverage, unsupported_claims, suggestions, overall_quality "
        "FROM reflection_outputs WHERE cycle_id = ?", (cycle_id,)
    ).fetchone()
    trade = conn.execute(
        "SELECT action, ticker, quantity, price, total_value, portfolio_value_after "
        "FROM trades WHERE cycle_id = ?", (cycle_id,)
    ).fetchone()
    tokens = conn.execute(
        "SELECT SUM(input_tokens), SUM(output_tokens), SUM(latency_ms) "
        "FROM token_usage WHERE cycle_id = ?", (cycle_id,)
    ).fetchone()

    example = {"cycle_id": cycle_id, "title": title, "why_it_matters": why}
    example["analysts"] = [
        {"type": a[0], "recommendation": a[1], "confidence": a[2], "reasoning": a[3], "key_evidence": a[4]}
        for a in analysts
    ]
    if coord:
        example["coordinator"] = {
            "recommendation": coord[0], "confidence": coord[1], "reasoning": coord[2],
            "weights": coord[3], "consensus": coord[4],
        }
    if risk:
        example["risk"] = {
            "decision": risk[0], "explanation": risk[1],
            "checks": {"position": risk[2], "sector": risk[3], "cash": risk[4]},
            "trade_value": risk[5], "portfolio_value": risk[6],
        }
    if refl:
        example["reflection"] = {
            "groundedness_score": refl[0], "evidence_coverage": refl[1],
            "unsupported_claims": refl[2], "suggestions": refl[3], "overall_quality": refl[4],
        }
    if trade:
        example["trade"] = {
            "action": trade[0], "ticker": trade[1], "quantity": trade[2],
            "price": trade[3], "total_value": trade[4], "portfolio_value_after": trade[5],
        }
    if tokens and tokens[0]:
        example["token_totals"] = {"input": tokens[0], "output": tokens[1], "latency_ms": tokens[2]}
    return example


def build_examples(conn):
    examples = []

    examples.append(build_example(
        conn, "cycle_B_0003_AMZN_20260324_1320",
        "2 BUY votes lead to a BUY execution",
        "Shows the normal happy path: analysts agree, coordinator follows, risk approves, trade executes.",
    ))
    examples.append(build_example(
        conn, "cycle_A_0000_AAPL_20260324_1000",
        "Three-way conflict results in HOLD",
        "Each analyst gave a different recommendation. The coordinator defaulted to HOLD when no consensus emerged.",
    ))
    examples.append(build_example(
        conn, "cycle_A_0022_RIVN_20260327_1400",
        "Risk veto due to position limit",
        "Earlier buys pushed RIVN past the 15% single-position limit. The risk manager blocked this trade.",
    ))

    pair1_a = build_example(
        conn, "cycle_B_0009_MSFT_20260325_1320",
        "Config B buys MSFT",
        "Same ticker and day as Config C, but a different decision. Shows how LLM choice changes the outcome.",
    )
    pair1_b = build_example(
        conn, "cycle_C_0009_MSFT_20260325_1340",
        "Config C on the same MSFT opportunity",
        "Same ticker and day as Config B, but a different decision. Shows how LLM choice changes the outcome.",
    )
    examples.append({"pair": [pair1_a, pair1_b]})

    pair2_a = build_example(
        conn, "cycle_B_0000_AAPL_20260324_1020",
        "Highest groundedness score (7.5)",
        "Well-grounded reasoning with strong evidence coverage.",
    )
    pair2_b = build_example(
        conn, "cycle_A_0026_GOOGL_20260330_1200",
        "Lowest groundedness score (3.5)",
        "Weak evidence coverage with unsupported claims.",
    )
    examples.append({"pair": [pair2_a, pair2_b]})

    return examples


def main():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    prices = pd.read_csv(CSV_PATH)
    report = json.loads(REPORT_PATH.read_text())

    data = {
        "meta": build_meta(),
        "metrics": report,
        "portfolio_series": build_portfolio_series(conn, prices),
        "funnel": build_funnel(conn),
        "analyst_mix": build_analyst_mix(conn),
        "agreement": build_agreement(conn),
        "speed": build_speed(conn),
        "tokens": build_tokens(conn),
        "groundedness": build_groundedness(conn),
        "risk_audit": build_risk_audit(conn),
        "examples": build_examples(conn),
    }

    conn.close()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "equitytraderx.json"
    out_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    size_kb = out_path.stat().st_size / 1024
    reloaded = json.loads(out_path.read_text(encoding="utf-8"))
    print(f"Wrote {out_path} ({size_kb:.1f} KB)")
    print(f"Top-level keys: {list(reloaded.keys())}")
    if size_kb > 400:
        print(f"WARNING: File is {size_kb:.0f} KB, target was under 400 KB")


if __name__ == "__main__":
    main()
