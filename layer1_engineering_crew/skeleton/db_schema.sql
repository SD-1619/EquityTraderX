-- EquityTraderX SQLite Schema
-- All 3 experiment configs (A, B, C) share this single database.
-- config_name column on every table provides clean separation.
-- cycle_id includes config_name to prevent collisions.

-- Master cycle record. One row per trading cycle.
CREATE TABLE IF NOT EXISTS cycles (
    cycle_id                TEXT PRIMARY KEY,
    cycle_number            INTEGER NOT NULL,
    config_name             TEXT NOT NULL,
    ticker                  TEXT NOT NULL,
    timestamp_start         TEXT NOT NULL,
    timestamp_end           TEXT,
    status                  TEXT NOT NULL,
    final_action            TEXT,
    agreement_level         TEXT,
    conflict_detected       INTEGER,
    earnings_context        TEXT
);

-- One row per analyst per cycle. Three rows per cycle total.
CREATE TABLE IF NOT EXISTS analyst_outputs (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id                TEXT NOT NULL,
    ticker                  TEXT NOT NULL,
    config_name             TEXT NOT NULL,
    agent_name              TEXT NOT NULL,
    recommendation          TEXT NOT NULL,
    confidence              REAL NOT NULL,
    summary                 TEXT NOT NULL,
    evidence                TEXT NOT NULL,
    sources                 TEXT NOT NULL,
    uncertainties           TEXT NOT NULL,
    model_used              TEXT NOT NULL,
    timestamp               TEXT NOT NULL,
    FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id)
);

-- One row per cycle.
CREATE TABLE IF NOT EXISTS coordinator_outputs (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id                TEXT NOT NULL,
    ticker                  TEXT NOT NULL,
    config_name             TEXT NOT NULL,
    final_recommendation    TEXT NOT NULL,
    confidence              REAL NOT NULL,
    weights_used            TEXT NOT NULL,
    weight_rationale        TEXT NOT NULL,
    agreement_level         TEXT NOT NULL,
    conflict_detected       INTEGER NOT NULL,
    conflict_description    TEXT,
    synthesis               TEXT NOT NULL,
    evidence_citations      TEXT NOT NULL,
    model_used              TEXT NOT NULL,
    timestamp               TEXT NOT NULL,
    FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id)
);

-- One row per cycle.
CREATE TABLE IF NOT EXISTS risk_reviews (
    id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id                    TEXT NOT NULL,
    ticker                      TEXT NOT NULL,
    config_name                 TEXT NOT NULL,
    decision                    TEXT NOT NULL,
    veto_reason                 TEXT,
    rule_violated               TEXT,
    position_size_pct           REAL NOT NULL,
    sector_concentration_pct    REAL NOT NULL,
    cash_reserve_after_pct      REAL NOT NULL,
    notes                       TEXT NOT NULL,
    model_used                  TEXT NOT NULL,
    timestamp                   TEXT NOT NULL,
    FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id)
);

-- One row per cycle execution outcome. BUY, SELL, and HOLD are all recorded.
-- For HOLD: quantity=0, total_value=0, cash unchanged.
CREATE TABLE IF NOT EXISTS trades (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id                TEXT NOT NULL,
    ticker                  TEXT NOT NULL,
    config_name             TEXT NOT NULL,
    action                  TEXT NOT NULL,
    executed                INTEGER NOT NULL,
    quantity                INTEGER NOT NULL,
    price                   REAL NOT NULL,
    total_value             REAL NOT NULL,
    cash_before             REAL NOT NULL,
    cash_after              REAL NOT NULL,
    portfolio_value_before  REAL NOT NULL,
    portfolio_value_after   REAL NOT NULL,
    timestamp               TEXT NOT NULL,
    FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id)
);

-- One row per cycle end. Source for all portfolio performance charts.
CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id            TEXT NOT NULL,
    config_name         TEXT NOT NULL,
    timestamp           TEXT NOT NULL,
    cash_balance        REAL NOT NULL,
    portfolio_value     REAL NOT NULL,
    total_pnl           REAL NOT NULL,
    total_pnl_pct       REAL NOT NULL,
    positions           TEXT NOT NULL,
    FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id)
);

-- One row per cycle.
CREATE TABLE IF NOT EXISTS reflection_outputs (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id                TEXT NOT NULL,
    ticker                  TEXT NOT NULL,
    config_name             TEXT NOT NULL,
    quality_score           TEXT NOT NULL,
    groundedness_score      REAL NOT NULL,
    evidence_coverage       REAL NOT NULL,
    unsupported_claims      TEXT NOT NULL,
    strengths               TEXT NOT NULL,
    weaknesses              TEXT NOT NULL,
    suggestions             TEXT NOT NULL,
    model_used              TEXT NOT NULL,
    timestamp               TEXT NOT NULL,
    FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id)
);

-- Error log. Any phase, any cycle.
CREATE TABLE IF NOT EXISTS errors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id        TEXT,
    config_name     TEXT,
    phase           TEXT NOT NULL,
    error_msg       TEXT NOT NULL,
    timestamp       TEXT NOT NULL
);

-- Agent activity event stream. Powers the real-time agent activity feed in
-- the Streamlit dashboard. Written by each node as it runs, not at cycle end.
CREATE TABLE IF NOT EXISTS agent_activity_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id        TEXT NOT NULL,
    config_name     TEXT NOT NULL,
    ticker          TEXT NOT NULL,
    agent_name      TEXT NOT NULL,
    action          TEXT NOT NULL,
    detail          TEXT NOT NULL,
    timestamp       TEXT NOT NULL
);

-- Portfolio state per config. One row per config.
-- Used to restore PaperTrader state after process restart.
-- Also stores the per-config cycle counter (not a global counter).
CREATE TABLE IF NOT EXISTS portfolio_state (
    config_name     TEXT PRIMARY KEY,
    cash_balance    REAL NOT NULL,
    positions       TEXT NOT NULL,
    last_updated    TEXT NOT NULL,
    cycle_counter   INTEGER NOT NULL DEFAULT 0
);

-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_cycles_config ON cycles(config_name);
CREATE INDEX IF NOT EXISTS idx_analyst_outputs_cycle ON analyst_outputs(cycle_id);
CREATE INDEX IF NOT EXISTS idx_trades_config ON trades(config_name);
CREATE INDEX IF NOT EXISTS idx_snapshots_config ON portfolio_snapshots(config_name, timestamp);
CREATE INDEX IF NOT EXISTS idx_activity_config_ts ON agent_activity_logs(config_name, timestamp);
CREATE INDEX IF NOT EXISTS idx_activity_cycle ON agent_activity_logs(cycle_id);
