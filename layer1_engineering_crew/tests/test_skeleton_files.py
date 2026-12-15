"""
tests/test_skeleton_files.py

Verifies skeleton/ files are present, complete, and contain the expected
structural contracts for Layer 2.
"""

import pytest
from pathlib import Path


SKELETON = Path("layer1_engineering_crew/skeleton")
GRAPH_STATE = SKELETON / "graph_state.py"
DB_SCHEMA = SKELETON / "db_schema.sql"


# ── File existence ────────────────────────────────────────────────────────────

def test_graph_state_file_exists():
    assert GRAPH_STATE.exists(), f"Missing: {GRAPH_STATE}"


def test_db_schema_file_exists():
    assert DB_SCHEMA.exists(), f"Missing: {DB_SCHEMA}"


# ── graph_state.py content ────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def graph_state_text() -> str:
    return GRAPH_STATE.read_text(encoding="utf-8")


def test_graph_state_has_trading_cycle_state(graph_state_text):
    assert "TradingCycleState" in graph_state_text


def test_graph_state_has_typed_dict(graph_state_text):
    assert "TypedDict" in graph_state_text


def test_graph_state_has_demo_mode(graph_state_text):
    assert "demo_mode" in graph_state_text


def test_graph_state_cycle_id_comment_has_config_name(graph_state_text):
    """The cycle_id example in the docstring must show config_name."""
    assert "cycle_A_" in graph_state_text


def test_graph_state_has_research_context(graph_state_text):
    assert "ResearchContext" in graph_state_text


def test_graph_state_has_analyst_output(graph_state_text):
    assert "AnalystOutput" in graph_state_text


def test_graph_state_has_risk_review_output(graph_state_text):
    assert "RiskReviewOutput" in graph_state_text


def test_graph_state_has_execution_result(graph_state_text):
    assert "ExecutionResult" in graph_state_text


def test_graph_state_has_reflection_output(graph_state_text):
    assert "ReflectionOutput" in graph_state_text


def test_graph_state_has_coordinator_output(graph_state_text):
    assert "CoordinatorOutput" in graph_state_text


def test_graph_state_has_market_data(graph_state_text):
    assert "MarketData" in graph_state_text


def test_graph_state_has_errors_field(graph_state_text):
    assert "errors" in graph_state_text


def test_graph_state_has_status_field(graph_state_text):
    assert "status" in graph_state_text


def test_graph_state_not_a_stub(graph_state_text):
    """Must be a real implementation, not a placeholder."""
    assert len(graph_state_text) > 1000, (
        f"graph_state.py looks like a stub ({len(graph_state_text)} chars)"
    )


# ── db_schema.sql content ─────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def db_schema_text() -> str:
    return DB_SCHEMA.read_text(encoding="utf-8")


def test_db_schema_has_10_tables(db_schema_text):
    count = db_schema_text.count("CREATE TABLE")
    assert count == 10, f"Expected 10 CREATE TABLE statements, found {count}"


def test_db_schema_has_cycles_table(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS cycles" in db_schema_text


def test_db_schema_has_analyst_outputs(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS analyst_outputs" in db_schema_text


def test_db_schema_has_coordinator_outputs(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS coordinator_outputs" in db_schema_text


def test_db_schema_has_risk_reviews(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS risk_reviews" in db_schema_text


def test_db_schema_has_trades(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS trades" in db_schema_text


def test_db_schema_has_portfolio_snapshots(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS portfolio_snapshots" in db_schema_text


def test_db_schema_has_reflection_outputs(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS reflection_outputs" in db_schema_text


def test_db_schema_has_errors(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS errors" in db_schema_text


def test_db_schema_has_agent_activity_logs(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS agent_activity_logs" in db_schema_text


def test_db_schema_has_portfolio_state(db_schema_text):
    assert "CREATE TABLE IF NOT EXISTS portfolio_state" in db_schema_text


def test_db_schema_no_is_simulation_running(db_schema_text):
    """is_simulation_running must NOT be defined in the schema."""
    assert "is_simulation_running" not in db_schema_text


def test_db_schema_has_config_name_column(db_schema_text):
    """Every table should have config_name for multi-config isolation."""
    assert db_schema_text.count("config_name") >= 9  # most tables have it


def test_db_schema_has_cycle_id_primary_key(db_schema_text):
    assert "cycle_id" in db_schema_text
    assert "PRIMARY KEY" in db_schema_text


def test_db_schema_has_performance_indexes(db_schema_text):
    assert "CREATE INDEX" in db_schema_text


def test_db_schema_not_a_stub(db_schema_text):
    assert len(db_schema_text) > 1000, (
        f"db_schema.sql looks like a stub ({len(db_schema_text)} chars)"
    )
