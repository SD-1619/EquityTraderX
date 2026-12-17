"""Dashboard state - ALL SQLite queries + control.json integration per blueprint"""
import json
import sqlite3
import logging
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

import os
from typing import Dict, List, Any, Optional
from equity_trader.database.db import SQLiteDatabase

logger = logging.getLogger(__name__)

REPO_URL = "https://github.com/SD-1619/EquityTraderX"
DEMO_PAGE_URL = ""


def is_demo_mode() -> bool:
    if os.environ.get("ETX_DEMO_MODE") == "1":
        return True
    for key in ("XAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
        if os.environ.get(key, ""):
            return False
    return True


def render_demo_banner():
    if not is_demo_mode():
        return
    import streamlit as st
    text = (
        "**Archived run:** this dashboard replays the real data from the "
        "March 24 to 30, 2026 experiment (3 configs, 90 cycles). "
        f"Live trading is off. [Source code]({REPO_URL})"
    )
    if DEMO_PAGE_URL:
        text += f" | [Project page]({DEMO_PAGE_URL})"
    st.info(text)

EVAL_REPORT_PATH = Path(__file__).parent.parent / "outputs" / "evaluation_report.json"

BUG_CAPTION = (
    "Recorded value uses cost basis and is affected by the accounting bug. "
    "See Comparison for market-value results."
)


def load_evaluation_report() -> Dict[str, Any]:
    try:
        return json.loads(EVAL_REPORT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_market_value_series() -> Dict[str, Any]:
    """Daily market-value series: {'labels': [...], 'series': {name: [values]}, 'recorded': {cfg: [values]}}.

    Configs start at $100k before the first cycle; baselines start at the March 24 close.
    """
    extras = load_evaluation_report().get("extras", {})
    daily = extras.get("daily_market_value", {})
    if not daily:
        return {}
    dates = daily["dates"]
    series = {k: v for k, v in daily.items() if k != "dates"}
    series = {k: ([100000.0] + v if k in ("A", "B", "C") else [None] + v) for k, v in series.items()}
    recorded_raw = extras.get("recorded_daily_value", {})
    recorded = {k: [100000.0] + v for k, v in recorded_raw.items() if k != "dates"}
    return {"labels": ["Start"] + dates, "series": series, "recorded": recorded}


def read_simulation_status(config_name: str) -> Dict[str, str]:
    """CRITICAL: Reads data/control.json DIRECTLY per Sangram's blueprint.
    Returns {'status': 'running|paused|stopped', 'last_cycle': str, 'timestamp': str}
    NEVER calls db.py for simulation status.
    """
    control_file = Path(__file__).parent.parent / "data" / "control.json"
    if not control_file.exists():
        return {'status': 'stopped', 'last_cycle': '', 'timestamp': ''}

    try:
        with open(control_file, 'r') as f:
            control_data = json.load(f)
        return control_data.get(config_name, {'status': 'stopped', 'last_cycle': '', 'timestamp': ''})
    except Exception as e:
        logger.error(f"Failed to read control.json: {e}")
        return {'status': 'stopped', 'last_cycle': '', 'timestamp': ''}


def get_recent_portfolio_snapshots(config_name: str, limit: int = 50) -> List[Dict[str, Any]]:
    db = SQLiteDatabase()
    try:
        conn = sqlite3.connect(db.db_path)
        rows = conn.execute(
            "SELECT cycle_id, total_value, cash, created_at FROM portfolio_snapshots WHERE config_name = ? ORDER BY created_at DESC LIMIT ?",
            (config_name, limit)
        ).fetchall()
        return [{'cycle_id': r[0], 'value': r[1], 'cash': r[2], 'date': r[3]} for r in rows]
    except Exception:
        return []


def get_recent_trades(config_name: str, limit: int = 20) -> List[Dict[str, Any]]:
    db = SQLiteDatabase()
    try:
        conn = sqlite3.connect(db.db_path)
        rows = conn.execute(
            "SELECT action, ticker, quantity, price, total_value, created_at FROM trades WHERE config_name = ? ORDER BY created_at DESC LIMIT ?",
            (config_name, limit)
        ).fetchall()
        return [{'action': r[0], 'ticker': r[1], 'qty': r[2], 'price': r[3], 'value': r[4], 'time': r[5]} for r in rows]
    except Exception:
        return []


def get_recent_activity(config_name: str | None = None, limit: int = 100) -> List[Dict[str, Any]]:
    db = SQLiteDatabase()
    try:
        conn = sqlite3.connect(db.db_path)
        if config_name:
            rows = conn.execute(
                "SELECT agent, action, timestamp, details FROM agent_activity_logs WHERE config_name = ? ORDER BY timestamp DESC LIMIT ?",
                (config_name, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT agent, action, timestamp, details FROM agent_activity_logs ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{'agent': r[0], 'action': r[1], 'time': r[2], 'details': r[3]} for r in rows]
    except Exception:
        return []


def get_recent_cycles(config_name: str, limit: int = 50) -> List[Dict[str, Any]]:
    db = SQLiteDatabase()
    return db.get_recent_cycles(config_name, limit)


def get_cycle_details(cycle_id: str) -> Dict[str, Any]:
    db = SQLiteDatabase()
    try:
        conn = sqlite3.connect(db.db_path)

        # Cycle info
        cycle = conn.execute("SELECT * FROM cycles WHERE cycle_id = ?", (cycle_id,)).fetchone()
        if not cycle:
            return {}

        # All related data
        analysts = conn.execute("SELECT * FROM analyst_outputs WHERE cycle_id = ?", (cycle_id,)).fetchall()
        coordinator = conn.execute("SELECT * FROM coordinator_outputs WHERE cycle_id = ?", (cycle_id,)).fetchone()
        risk = conn.execute("SELECT * FROM risk_reviews WHERE cycle_id = ?", (cycle_id,)).fetchone()
        trades = conn.execute("SELECT * FROM trades WHERE cycle_id = ?", (cycle_id,)).fetchall()
        reflection = conn.execute("SELECT * FROM reflection_outputs WHERE cycle_id = ?", (cycle_id,)).fetchone()

        def _cols(table: str):
            return [c[1] for c in conn.execute(f'PRAGMA table_info({table})').fetchall()]

        return {
            'cycle': dict(zip(_cols('cycles'), cycle)),
            'analysts': [dict(zip(_cols('analyst_outputs'), a)) for a in analysts],
            'coordinator': dict(zip(_cols('coordinator_outputs'), coordinator)) if coordinator else None,
            'risk': dict(zip(_cols('risk_reviews'), risk)) if risk else None,
            'trades': [dict(zip(_cols('trades'), t)) for t in trades],
            'reflection': dict(zip(_cols('reflection_outputs'), reflection)) if reflection else None,
        }
    except Exception:
        return {}


def get_system_stats() -> Dict[str, Any]:
    db_path = Path(__file__).parent.parent / "data" / "equitytraderx.db"
    size_mb = db_path.stat().st_size / (1024 * 1024) if db_path.exists() else 0

    db = SQLiteDatabase()
    try:
        conn = sqlite3.connect(db.db_path)
        total_cycles = conn.execute("SELECT COUNT(*) FROM cycles").fetchone()[0]
        last_cycle = conn.execute("SELECT MAX(timestamp) FROM cycles").fetchone()[0] or ''
        return {'db_size_mb': size_mb, 'total_cycles': total_cycles, 'last_cycle': last_cycle}
    except Exception:
        return {'db_size_mb': size_mb, 'total_cycles': 0, 'last_cycle': ''}
