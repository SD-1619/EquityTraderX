"""Database schema from skeleton/db_schema.sql - Python wrapper"""
SCHEMA_SQL = """
-- Core trading cycles
CREATE TABLE IF NOT EXISTS cycles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    cycle_counter INTEGER NOT NULL,
    ticker TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    status TEXT DEFAULT 'completed',
    UNIQUE(config_name, cycle_id)
);

-- Individual analyst outputs (3 rows per cycle)
CREATE TABLE IF NOT EXISTS analyst_outputs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    analyst_type TEXT NOT NULL,  -- 'news', 'fundamentals', 'technical'
    recommendation TEXT,
    confidence REAL,
    reasoning TEXT,
    key_evidence TEXT,  -- JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cycle_id) REFERENCES cycles (cycle_id)
);

-- Coordinator decisions
CREATE TABLE IF NOT EXISTS coordinator_outputs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    recommendation TEXT,
    confidence REAL,
    reasoning TEXT,
    weights TEXT,  -- JSON
    analyst_consensus TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cycle_id) REFERENCES cycles (cycle_id)
);

-- Risk manager reviews
CREATE TABLE IF NOT EXISTS risk_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    decision TEXT,
    explanation TEXT,
    position_check BOOLEAN,
    sector_check BOOLEAN,
    cash_check BOOLEAN,
    portfolio_value REAL,
    trade_value REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cycle_id) REFERENCES cycles (cycle_id)
);

-- Trade executions
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    action TEXT,  -- BUY/SELL/HOLD
    ticker TEXT,
    quantity INTEGER,
    price REAL,
    total_value REAL,
    portfolio_value_after REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cycle_id) REFERENCES cycles (cycle_id)
);

-- Portfolio snapshots
CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    cash REAL,
    positions TEXT,  -- JSON {ticker: {qty, avg_price}}
    total_value REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cycle_id) REFERENCES cycles (cycle_id)
);

-- Reflection outputs
CREATE TABLE IF NOT EXISTS reflection_outputs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT NOT NULL,
    groundedness_score REAL,
    evidence_coverage REAL,
    unsupported_claims TEXT,  -- JSON
    suggestions TEXT,  -- JSON
    overall_quality TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cycle_id) REFERENCES cycles (cycle_id)
);

-- Portfolio state persistence (per config)
CREATE TABLE IF NOT EXISTS portfolio_state (
    config_name TEXT PRIMARY KEY,
    cash REAL NOT NULL DEFAULT 100000.0,
    positions TEXT NOT NULL DEFAULT '{}',  -- JSON
    total_value REAL NOT NULL DEFAULT 100000.0,
    cycle_counter INTEGER NOT NULL DEFAULT 0,
    sector_exposures TEXT NOT NULL DEFAULT '{}',  -- JSON
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Real-time agent activity (dashboard feed)
CREATE TABLE IF NOT EXISTS agent_activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    cycle_id TEXT,
    agent TEXT NOT NULL,
    action TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    details TEXT
);

-- System heartbeat
CREATE TABLE IF NOT EXISTS heartbeats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_name TEXT NOT NULL,
    status TEXT NOT NULL,
    last_cycle TEXT,
    timestamp TEXT NOT NULL
);

-- Token usage per LLM call
CREATE TABLE IF NOT EXISTS token_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle_id TEXT NOT NULL,
    config_name TEXT NOT NULL,
    agent_role TEXT NOT NULL,
    model_used TEXT NOT NULL,
    provider TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    success INTEGER NOT NULL DEFAULT 1,
    error_message TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    timestamp TEXT NOT NULL
);

-- Rate limit telemetry (populated by future tooling)
CREATE TABLE IF NOT EXISTS rate_limits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    config_name TEXT NOT NULL,
    tokens_remaining INTEGER,
    requests_remaining INTEGER,
    reset_time TEXT,
    timestamp TEXT NOT NULL
);
"""
