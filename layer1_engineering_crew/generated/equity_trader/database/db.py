"""SQLiteDatabase implementation per Sangram's blueprint API contract"""
import sqlite3
import json
import logging
import os
from typing import Dict, List, Any, Optional
from pathlib import Path
from .schema import SCHEMA_SQL

logger = logging.getLogger(__name__)

# Set by test fixtures to redirect all DB operations to a temp file
_test_db_path: Optional[str] = None


class SQLiteDatabase:
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = _test_db_path or os.getenv('EQUITYTRADERX_DB_PATH', str(Path(__file__).parent.parent.parent / 'data' / 'equitytraderx.db'))
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    def create_tables(self):
        """Ensure all schema tables exist - alias for _init_db()"""
        self._init_db()
    
    def log_agent_activity(self, config_name: str, cycle_id: str, agent: str, action: str, timestamp: str, details: str = "") -> None:
        """Real-time dashboard feed"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO agent_activity_logs (config_name, cycle_id, agent, action, timestamp, details) VALUES (?, ?, ?, ?, ?, ?)",
                    (config_name, cycle_id, agent, action, timestamp, details)
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log agent activity: {e}")
    
    def save_cycle(self, cycle_data: Dict[str, Any]) -> int:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO cycles (config_name, cycle_id, cycle_counter, ticker, timestamp, status) VALUES (?, ?, ?, ?, ?, ?)",
                (cycle_data['config_name'], cycle_data['cycle_id'], cycle_data['cycle_counter'],
                 cycle_data['ticker'], cycle_data['timestamp'], 'completed')
            )
            conn.commit()
            return conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    
    def save_analyst_output(self, config_name: str, cycle_id: str, analyst: str, output: Dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO analyst_outputs (config_name, cycle_id, analyst_type, recommendation, confidence, 
                reasoning, key_evidence) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (config_name, cycle_id, analyst, output.get('recommendation'), output.get('confidence'),
                 output.get('reasoning'), json.dumps(output.get('key_evidence', [])))
            )
            conn.commit()
    
    def save_coordinator_output(self, config_name: str, cycle_id: str, output: Dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO coordinator_outputs (config_name, cycle_id, recommendation, confidence, reasoning, 
                weights, analyst_consensus) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (config_name, cycle_id, output.get('recommendation'), output.get('confidence'),
                 output.get('reasoning'), json.dumps(output.get('weights', {})), 
                 output.get('analyst_consensus', ''))
            )
            conn.commit()
    
    def save_risk_review(self, config_name: str, cycle_id: str, review: Dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO risk_reviews (config_name, cycle_id, decision, explanation, position_check, 
                sector_check, cash_check, portfolio_value, trade_value) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (config_name, cycle_id, review.get('decision'), review.get('explanation'),
                 review.get('position_check'), review.get('sector_check'), review.get('cash_check'),
                 review.get('current_portfolio_value'), review.get('proposed_trade_value'))
            )
            conn.commit()
    
    def save_trade(self, config_name: str, cycle_id: str, trade: Dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO trades (config_name, cycle_id, action, ticker, quantity, price, total_value, 
                portfolio_value_after) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (config_name, cycle_id, trade.get('action'), trade.get('ticker'), trade.get('quantity'),
                 trade.get('price'), trade.get('total_value'), trade.get('new_portfolio_value'))
            )
            conn.commit()
    
    def save_portfolio_snapshot(self, config_name: str, cycle_id: str, snapshot: Dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO portfolio_snapshots (config_name, cycle_id, cash, positions, total_value) 
                VALUES (?, ?, ?, ?, ?)""",
                (config_name, cycle_id, snapshot.get('cash'), json.dumps(snapshot.get('positions', {})),
                 snapshot.get('total_value'))
            )
            conn.commit()
    
    def save_reflection(self, config_name: str, cycle_id: str, reflection: Dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO reflection_outputs (config_name, cycle_id, groundedness_score, evidence_coverage, 
                unsupported_claims, suggestions, overall_quality) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (config_name, cycle_id, reflection.get('groundedness_score'), reflection.get('evidence_coverage'),
                 json.dumps(reflection.get('unsupported_claims', [])), 
                 json.dumps(reflection.get('suggestions', [])), reflection.get('overall_quality'))
            )
            conn.commit()
    
    def save_portfolio_state(self, config_name: str, state: Dict[str, Any]) -> None:
        """Called after EVERY trade - critical persistence"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO portfolio_state (config_name, cash, positions, total_value, cycle_counter, 
                sector_exposures, updated_at) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                (config_name, state.get('cash', 100000.0), json.dumps(state.get('positions', {})),
                 state.get('total_value', 100000.0), state.get('cycle_counter', 0),
                 json.dumps(state.get('sector_exposures', {})))
            )
            conn.commit()
    
    def load_portfolio_state(self, config_name: str) -> Optional[Dict[str, Any]]:
        """Restart recovery for PaperTrader"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT cash, positions, total_value, cycle_counter, sector_exposures FROM portfolio_state WHERE config_name = ?",
                    (config_name,)
                ).fetchone()
                if row:
                    return {
                        'cash': row[0],
                        'positions': json.loads(row[1]),
                        'total_value': row[2],
                        'cycle_counter': row[3],
                        'sector_exposures': json.loads(row[4])
                    }
                return None
        except Exception as e:
            logger.error(f"Failed to load portfolio state for {config_name}: {e}")
            return None
    
    def get_cycle_counter(self, config_name: str) -> int:
        state = self.load_portfolio_state(config_name)
        return state.get('cycle_counter', 0) if state else 0
    
    def increment_cycle_counter(self, config_name: str) -> None:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "UPDATE portfolio_state SET cycle_counter = cycle_counter + 1 WHERE config_name = ?",
                    (config_name,)
                )
                if conn.total_changes == 0:
                    # Initialize if not exists
                    conn.execute(
                        "INSERT INTO portfolio_state (config_name, cash, positions, total_value, cycle_counter) VALUES (?, 100000.0, '{}', 100000.0, 1)",
                        (config_name,)
                    )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to increment cycle counter for {config_name}: {e}")
    
    def log_token_usage(
        self,
        cycle_id: str,
        config_name: str,
        agent_role: str,
        model_used: str,
        provider: str,
        input_tokens: int,
        output_tokens: int,
        latency_ms: int,
        success: int = 1,
        error_message: Optional[str] = None,
        retry_count: int = 0,
    ) -> None:
        """Log a single LLM call's token usage and latency."""
        from datetime import datetime
        timestamp = datetime.now().isoformat()
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """INSERT INTO token_usage
                    (cycle_id, config_name, agent_role, model_used, provider,
                     input_tokens, output_tokens, latency_ms, success, error_message,
                     retry_count, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (cycle_id, config_name, agent_role, model_used, provider,
                     input_tokens, output_tokens, latency_ms, success, error_message,
                     retry_count, timestamp),
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log token usage: {e}")

    def get_recent_cycles(self, config_name: str, limit: int = 50) -> List[Dict[str, Any]]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    "SELECT cycle_id, ticker, timestamp FROM cycles WHERE config_name = ? ORDER BY timestamp DESC LIMIT ?",
                    (config_name, limit)
                ).fetchall()
                return [{'cycle_id': row[0], 'ticker': row[1], 'timestamp': row[2]} for row in rows]
        except Exception as e:
            logger.error(f"Failed to get recent cycles: {e}")
            return []
