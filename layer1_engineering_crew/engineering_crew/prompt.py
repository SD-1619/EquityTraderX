"""
engineering_crew/prompt.py

The master natural language prompt that the Engineering Crew receives when
python -m engineering_crew.main is executed.

This prompt describes exactly what Layer 2 (EquityTraderX) must be.
The Engineering Crew generates all Layer 2 code into generated/ based solely
on this prompt plus the pre-written skeleton files.
"""

MASTER_BUILD_PROMPT = """
You are an AI engineering team. Your mission is to build EquityTraderX - a
professional multi-agent AI equity trading simulation platform.

You have been given two pre-written skeleton files as structural contracts:
- skeleton/graph_state.py: the TradingCycleState TypedDict (do not modify)
- skeleton/db_schema.sql: all 10 SQLite tables (do not modify)

Build all Layer 2 code to match these contracts exactly.
All output goes into the generated/ folder.


=== WHAT YOU ARE BUILDING ===

A complete Python application where multiple AI agents collaborate to research
public market information and make simulated trading decisions on a paper
trading account. The system runs automatically every 60 minutes during US
market hours (9:30 AM - 4:00 PM ET, Monday-Friday) for 4-5 trading days.


=== LAYER 2 ARCHITECTURE ===

Framework: LangGraph for the trading graph. All agents are LangGraph nodes.

LLM vs deterministic split - follow this exactly:
- News Analyst: fully LLM-powered
- Fundamentals Analyst: fully LLM-powered
- Technical Analyst: HYBRID - pandas-ta computes all indicators in Python,
  LLM only interprets the pre-computed numbers
- Decision Coordinator: fully LLM-powered
- Risk Manager: HYBRID - Python enforces hard rules, LLM writes explanation only.
  The LLM's decision field must always be overwritten by the Python decision.
- Execution: fully deterministic Python, NO LLM
- Reflection Agent: fully LLM-powered
- analyst_merge: fully deterministic Python, NO LLM
- cycle_logger: fully deterministic Python, NO LLM
- ticker_selector: fully deterministic Python, NO LLM
- data_gatherer: two parts - Researcher (LLM) + MarketDataFetcher (Python)


=== TRADING GRAPH (11 NODES) ===

Exact node sequence:

  ticker_selector
      → data_gatherer
          → [Send API fan-out - all 3 run concurrently]
              → news_analyst        ─┐
              → fundamentals_analyst ├→ analyst_merge → coordinator
              → technical_analyst   ─┘
                  → risk_manager
                      → [conditional]
                          APPROVED → execution → reflection → cycle_logger → END
                          VETOED   → reflection → cycle_logger → END

CRITICAL: Vetoed cycles ALWAYS run reflection before cycle_logger.
CRITICAL: analyst_merge is a barrier node. It waits for all 3 analyst outputs,
fills in defaults (HOLD, confidence=0.0) for any that failed, then releases
to coordinator. Coordinator always receives exactly 3 inputs.
CRITICAL: Each analyst node returns a PARTIAL state patch containing only its
own output field (e.g., {'news_analyst_output': ..., 'errors': ...}).
Do NOT return a full copied state from parallel branches - that causes
stale-state overwrites.


=== ONE CYCLE STEP BY STEP ===

Step 1 - ticker_selector (deterministic):
- Reads per-config cycle counter from portfolio_state table
  (NOT a global counter - each config A/B/C has its own counter)
- Selects next ticker: cycle_counter % 8 → index into
  [AAPL, MSFT, GOOGL, AMZN, NVDA, TSLA, RIVN, LCID]
- Generates cycle_id: f"cycle_{config_name}_{cycle_counter:04d}_{ticker}_{date}_{time}"
  Example: "cycle_A_0007_AAPL_20250317_1030"
- Logs to agent_activity_logs

Step 2 - data_gatherer (two parts):

  Part A - Researcher Agent (LLM-based):
  - Calls Brave Search for "{ticker} stock news today"
  - Calls Brave Search for "stock market overview today macro"
  - Fetches top 2 URLs per search using WebFetcher
  - Calls is_earnings_day() to detect earnings context
  - Returns ResearchContext stored in state.research_context
  - If BRAVE_SEARCH_API_KEY not set: log WARNING, return empty research context
  - Logs each search and fetch to agent_activity_logs

  Part B - MarketDataFetcher (deterministic Python):
  - Fetches OHLCV from yfinance
  - Computes all indicators using pandas-ta (never LLM):
    RSI(14), MACD+Signal+Histogram, MA(20), MA(50),
    Bollinger Bands upper/lower, ATR(14)
  - In DEMO mode (state.demo_mode=True): reads from demo_data/ JSON files
    instead of calling any external APIs
  - Returns MarketData stored in state.market_data

  Earnings detection - is_earnings_day(ticker, headlines) helper:
  Priority order:
  1. Finnhub /calendar/earnings API (primary - if FINNHUB_API_KEY set)
  2. yfinance Ticker.calendar (fallback if Finnhub unavailable)
  3. Headline keyword scan (tertiary - always run)
  Sets earnings_context = "calendar" | "headlines" | "both" | "none"
  If FINNHUB_API_KEY not set: log WARNING, skip to step 2 and 3

Step 3 - news_analyst, fundamentals_analyst, technical_analyst (parallel):
  All three run concurrently via Send API.
  Each receives the Vaishnavie state (including research_context and market_data).
  Each may use its own additional tools for deeper research.
  Each returns a PARTIAL state patch with its own output field only.
  Technical Analyst: Python already computed all indicators. LLM only interprets.

Step 4 - analyst_merge (deterministic barrier):
  Validates all 3 outputs are present.
  Fills defaults for any missing (failed) analyst output.
  Logs merged status to agent_activity_logs.

Step 5 - coordinator (LLM):
  Dynamic weighting based on market context:
  - Earnings day detected → News: 0.50, Fundamentals: 0.30, Technical: 0.20
  - High volatility (|price_change| > 3%) → Technical: 0.50, News: 0.30, Fund: 0.20
  - Normal day → Equal weights: 0.33 / 0.33 / 0.33
  Conflict rule: if all 3 analysts disagree (no two share Vaishnavie recommendation),
  output HOLD immediately - this is the conservative default.

Step 6 - risk_manager (HYBRID):
  Python first:
  - position_check: (current_ticker_value + trade_value) / portfolio_value <= 0.15
  - sector_check: (current_sector_value + trade_value) / portfolio_value <= 0.40
  - cash_check: (cash - trade_value) / portfolio_value >= 0.05
  - python_decision = "VETOED" if any fail, "APPROVED" if all pass
  LLM second: receives Python results, writes professional explanation only
  After LLM response: overwrite decision field with python_decision regardless
  of what LLM returned. Log a warning if LLM disagreed.

Step 7 - execution (deterministic, APPROVED path only):
  Quantity: floor((portfolio_value * 0.10) / current_price), minimum 1
  For BUY/SELL: calls PaperTrader.buy() or PaperTrader.sell()
  For HOLD: records ExecutionResult with action="HOLD", quantity=0
  Calls db.save_portfolio_state() after every trade

Step 8 - reflection (LLM, BOTH paths - approved AND vetoed):
  Reviews full cycle reasoning quality
  Scores groundedness and evidence coverage
  Flags unsupported claims
  Suggestions logged but NOT fed forward into next cycle

Step 9 - cycle_logger (deterministic):
  Writes everything to SQLite: cycles, analyst_outputs (3 rows),
  coordinator_outputs, risk_reviews, trades, portfolio_snapshots,
  reflection_outputs, agent_activity_logs
  Saves portfolio state to portfolio_state table
  Increments cycle_counter in portfolio_state


=== PAPER TRADING ACCOUNT ===

Starting capital: $100,000 per config
PaperTrader class must:
- On __init__: load portfolio state from portfolio_state table if row exists
  (restart recovery). If no row exists, initialize with starting_capital.
- After every trade: call db.save_portfolio_state() immediately
- Never enforce position/sector limits itself - that is the Risk Manager's job


=== SIMULATION CONTROL ===

Scheduler: APScheduler BackgroundScheduler
- 60-minute interval during market hours (9:30–16:00 ET, Mon–Fri)
- Skip NYSE holidays (use pandas_market_calendars)
- Read data/control.json for start/stop/pause signals each cycle
- Write heartbeat {status, last_cycle, config_name, timestamp} to control.json

Simulation status (for dashboard):
- Read from data/control.json - NOT from SQLite
- dashboard/state.py must implement read_simulation_status(config_name) that
  reads control.json and returns current status
- db.py must NOT contain an is_simulation_running() method
  (that would be a separation-of-concerns violation)

LIVE vs DEMO mode:
- Controlled by state.demo_mode flag (set from --mode cli arg or SIMULATION_MODE env)
- In DEMO mode: ALL external API calls are bypassed. Data is read from
  demo_data/{ticker}_{YYYYMMDD}.json files instead.
- record_demo_session.py script: records a live session for later replay


=== MODEL CONFIGURATION ===

Three experiment configurations:
Config A: All agents use claude-sonnet-4-6 (default, simplest to debug)
Config B: All agents use xai/grok-4-1
Config C: Mixed - Coordinator+Technical: grok-4-1,
                   News+Risk+Reflection+Researcher: claude-sonnet-4-6,
                   Fundamentals: gemini/gemini-2.5-pro

Models are stored in config/models.yaml and loaded at runtime.
Model IDs change over time - validate at startup and warn if any appear
malformed or unavailable.

config_loader.py must:
- Raise ConfigurationError for missing REQUIRED keys:
  OPENAI_API_KEY, ANTHROPIC_API_KEY, GOOGLE_API_KEY
- Log WARNING (never fail) for missing OPTIONAL keys:
  BRAVE_SEARCH_API_KEY, FINNHUB_API_KEY


=== DATA SOURCES ===

Market data: yfinance (OHLCV, fundamentals)
Technical indicators: pandas-ta (RSI, MACD, BB, ATR, SMA)
News: Brave Search API + Finnhub company-news endpoint + web page fetching
Earnings calendar: Finnhub (primary) → yfinance (fallback) → headline scan (third)
All external calls: wrapped in try/except, return empty/None on failure, never raise


=== WATCHLIST ===

Big Tech sector: AAPL, MSFT, GOOGL, AMZN, NVDA
EV sector: TSLA, RIVN, LCID
Rotation order: [AAPL, MSFT, GOOGL, AMZN, NVDA, TSLA, RIVN, LCID]
One ticker per cycle. Cycles rotate sequentially through the list.


=== SQLITE DATABASE ===

Single file: data/equitytraderx.db
10 tables as defined in skeleton/db_schema.sql
All configs share one DB - config_name column distinguishes them
All JSON arrays/dicts stored as json.dumps() strings

Key rule: agent_activity_logs is written by each node as it runs (not at end).
This powers the real-time activity feed in the Streamlit dashboard.


=== STREAMLIT DASHBOARD (5 PAGES) ===

Dark trading terminal theme. Never crash on empty database.
Auto-refresh every 30 seconds by default. Disable toggle in Settings.

Page 1 - Live Trading:
  Portfolio value chart (Plotly dark), positions table (AgGrid, green/red P&L),
  recent trades feed, sector allocation pie, current cycle status

Page 2 - Agent Activity:
  Real-time feed from agent_activity_logs table. 5 agent status cards showing
  last action and last active timestamp. Color-coded by agent. Filter by agent/ticker.
  Simulation status read from data/control.json via read_simulation_status().

Page 3 - Reasoning Log:
  Cycle selector → full expandable decision audit trail. Every analyst output,
  coordinator synthesis, risk review result, reflection notes. Source citations.

Page 4 - Experiment Comparison:
  Side-by-side portfolio charts (all configs + SPY benchmark). Metrics table
  (AgGrid, gold-highlight best per row). Radar chart. Winner card.
  Download comparison report button.

Page 5 - Settings:
  Start/Stop/Pause buttons (write to data/control.json).
  Config selector. LIVE/DEMO mode toggle. Auto-refresh toggle.
  Watchlist display. Model assignment table. System status.
  DB file size, total cycles run, last cycle timestamp.
  Reset button with confirmation.


=== EVALUATION ===

After all 3 configs complete (run_experiment.py), generate a comparison report:
- Total return vs SPY benchmark
- Alpha, Sharpe ratio
- Average groundedness score (from reflection_outputs)
- Veto rate (risk compliance)
- Conflict → HOLD rate (coordinator conservatism)
- Average confidence per config
- Token efficiency
- Winner with reasoning


=== OUTPUT STRUCTURE ===

All generated files go into the generated/ folder:

generated/
├── requirements.txt             ← Layer 2 dependencies
├── config/
│   ├── models.yaml              ← 3 configs (A, B, C)
│   ├── watchlist.yaml           ← 8 stocks
│   └── simulation.yaml         ← timing, capital, risk limits
├── equity_trader/               ← all trading system Python code
│   ├── graph/
│   │   ├── state.py             ← copy of skeleton/graph_state.py
│   │   ├── trading_graph.py     ← LangGraph 11-node graph
│   │   └── nodes.py             ← all 11 node functions
│   ├── agents/                  ← 6 agent modules
│   ├── researcher/              ← Brave Search, Finnhub, web fetcher
│   ├── tools/                   ← PaperTrader, MarketDataFetcher, MCP servers
│   ├── database/
│   │   ├── schema.py            ← CREATE TABLE statements from skeleton
│   │   └── db.py                ← SQLiteDatabase class
│   ├── scheduler/
│   ├── evaluation/
│   ├── main.py                  ← CLI: --config A --mode live|demo
│   └── run_experiment.py        ← runs A, B, C sequentially
├── dashboard/                   ← Streamlit UI (5 pages)
├── demo_data/                   ← pre-recorded data for DEMO mode
├── tests/                       ← Layer 2 pytest test suite
├── config_loader.py
└── README.md                    ← Layer 2 run instructions


=== QUALITY REQUIREMENTS ===

- Every file complete and runnable - no pseudocode, no TODO without implementation
- Every external call in try/except with graceful fallback
- type hints on all functions, docstrings on all modules and classes
- logging.getLogger(__name__) in every module
- Dashboard never crashes on empty database - show "No data yet" states
- PaperTrader persistence: restore from portfolio_state on init, save after every trade
- cycle_id always includes config_name to prevent DB collisions
- Per-config cycle counter from portfolio_state, not a global counter
"""
