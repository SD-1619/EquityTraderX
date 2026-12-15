"""
engineering_crew/tasks.py

Six tasks for the Engineering Crew.
Tasks are chained: each receives the outputs of all previous tasks as context.
All file output goes to the generated/ directory.
"""

from crewai import Task


def create_tasks(agents: dict, build_prompt: str) -> list:
    """
    Create the 6 Engineering Crew tasks.

    Args:
        agents: dict from create_engineering_agents()
        build_prompt: MASTER_BUILD_PROMPT from prompt.py

    Returns:
        list of Task objects in execution order
    """

    # ─────────────────────────────────────────────────────
    # TASK 1: Architecture Blueprint (Lead)
    # ─────────────────────────────────────────────────────
    task_architecture = Task(
        description=f"""
        You are Sangram, the Lead Architect. Read the full build specification below.
        Then produce a complete architectural blueprint that Vaishnavi, Harsita, and Siddhi
        will implement against.

        BUILD SPECIFICATION:
        {build_prompt}

        Your blueprint must include:

        1. ANNOTATED FILE LIST
           Every file in generated/ with a one-line description and which agent owns it.

        2. API CONTRACTS
           For every major class, list all method signatures with type hints:
           - SQLiteDatabase (all read/write methods)
           - PaperTrader (buy, sell, get_portfolio_value, get_current_positions_pct,
             get_sector_exposure_pct, __init__ with persistence logic)
           - MarketDataFetcher (get_technical_indicators, get_demo_data,
             is_earnings_day with Finnhub-first priority)
           - TradingScheduler (start, stop, is_running)
           - BraveSearchClient (search with graceful empty fallback)
           - FinnhubClient (get_company_news, get_basic_financials,
             get_earnings_calendar - all with graceful empty fallback)

        3. INTEGRATION CONTRACTS
           Exact function signatures that dashboard/state.py calls from db.py.
           Specifically: read_simulation_status(config_name) in dashboard/state.py
           reads data/control.json directly - it is NOT a db.py method.

        4. HYBRID AGENT CONTRACTS
           Technical Analyst: list exactly what pandas-ta computes and what
           the LLM receives (just the pre-computed numbers for interpretation).
           Risk Manager: list the 3 Python rule checks and what the LLM receives
           (the Python results for explanation only). State explicitly that
           the LLM's decision field is always overwritten by the Python decision.

        5. LANGGRAPH NODE LIST
           All 11 nodes with their type (LLM / HYBRID / deterministic) and
           what partial state field they return.

        6. DATA FLOW NARRATIVE
           Step-by-step: how one trading cycle moves from ticker_selector through
           to cycle_logger, including both approved and vetoed paths.

        Be precise. This blueprint is the only shared reference Vaishnavi and Harsita have.

        IMPORTANT: Do NOT write any files in this task. Just produce the blueprint as text.
        The blueprint will be passed as context to the implementation tasks.
        """,
        agent=agents["lead"],
        expected_output=(
            "A complete architectural blueprint document covering: annotated file "
            "list, API contracts for all major classes, integration contracts "
            "including read_simulation_status() in dashboard/state.py, hybrid "
            "agent contracts, 11-node list with types and partial return fields, "
            "and full data flow narrative for both approved and vetoed cycle paths."
        ),
    )

    # ─────────────────────────────────────────────────────
    # TASK 2: Backend Implementation (Backend Engineer)
    # ─────────────────────────────────────────────────────
    task_backend = Task(
        description="""
        You are Vaishnavi, the Backend Engineer. Using Sangram's blueprint, implement all
        backend files for Layer 2. Write every file completely. No placeholders.

        Output directory: generated/equity_trader/ and generated/config/

        Files to produce (authoritative complete list):
        - generated/equity_trader/graph/state.py
          (copy of skeleton/graph_state.py - confirm it matches exactly)
        - generated/equity_trader/graph/trading_graph.py
          (11 nodes, Send API fan-out, analyst_merge barrier, BOTH paths through
           reflection - see MASTER_BUILD_PROMPT for exact graph structure)
        - generated/equity_trader/graph/nodes.py
          All 11 node functions. Every node calls db.log_agent_activity().
          Analyst nodes return partial state patches (not full copied state).
          analyst_merge fills defaults for missing/failed analyst outputs.
          Technical Analyst: Python reads state.market_data, LLM interprets.
          Risk Manager: Python checks 3 rules, LLM writes explanation.
          After LLM response: overwrite decision with python_decision regardless.
        - generated/equity_trader/agents/news_analyst.py
        - generated/equity_trader/agents/fundamentals_analyst.py
        - generated/equity_trader/agents/technical_analyst.py (HYBRID)
        - generated/equity_trader/agents/coordinator.py
        - generated/equity_trader/agents/risk_manager.py (HYBRID)
        - generated/equity_trader/agents/reflection_agent.py
        - generated/equity_trader/researcher/researcher_agent.py
        - generated/equity_trader/researcher/brave_search.py
          (graceful empty return - never raises)
        - generated/equity_trader/researcher/finnhub_client.py
          (graceful empty return - never raises)
        - generated/equity_trader/researcher/web_fetcher.py
        - generated/equity_trader/tools/paper_trader.py
          (loads from portfolio_state on __init__, saves after every trade)
        - generated/equity_trader/tools/market_data_fetcher.py
          (pandas-ta for all indicators, demo mode reads JSON files)
        - generated/equity_trader/tools/trading_mcp_server.py
          (5 tools: buy_shares, sell_shares, get_balance, get_holdings,
           get_portfolio_value)
        - generated/equity_trader/tools/market_data_mcp_server.py
        - generated/equity_trader/database/schema.py
          (Python wrapper around skeleton/db_schema.sql - all 10 CREATE TABLE stmts)
        - generated/equity_trader/database/db.py
          (SQLiteDatabase class - all read/write methods from blueprint.
           NO is_simulation_running() method - that belongs in dashboard/state.py)
        - generated/equity_trader/evaluation/metrics.py
        - generated/equity_trader/evaluation/comparator.py
        - generated/equity_trader/evaluation/report_generator.py
        - generated/equity_trader/main.py
          (CLI: python main.py --config A --mode live|demo)
        - generated/config/models.yaml
        - generated/config/watchlist.yaml
        - generated/config/simulation.yaml
        - generated/requirements.txt (Layer 2 dependencies)

        IMPORTANT - FILE WRITING REQUIREMENT:
        For EVERY file listed above, you MUST use the FileWriterTool to write it to disk.
        Call FileWriterTool once per file. Do not skip any file.
        Use the exact paths listed (e.g. "generated/equity_trader/graph/state.py").
        After writing all files, use DirectoryReadTool to verify they exist.
        """,
        agent=agents["backend"],
        context=[task_architecture],
        expected_output=(
            "All backend files written to disk under generated/ using FileWriterTool. "
            "Every file production-quality with full error handling, logging, type hints, "
            "and docstrings. No placeholders. db.py has no is_simulation_running() method. "
            "All analyst nodes return partial state patches. "
            "Risk Manager: Python decision always overwrites LLM decision field."
        ),
    )

    # ─────────────────────────────────────────────────────
    # TASK 3: Frontend Implementation (Frontend Engineer)
    # ─────────────────────────────────────────────────────
    task_frontend = Task(
        description="""
        You are Harsita, the Frontend Engineer. Using Sangram's blueprint and Vaishnavi's
        db.py interface, build the complete Streamlit dashboard.

        Output directory: generated/dashboard/

        Files to produce:
        - generated/dashboard/app.py
          st.set_page_config(layout="wide"), dark theme CSS injection,
          sidebar with config selector and simulation status indicator,
          auto-refresh every 30 seconds (disable toggle in Settings),
          never crash if DB doesn't exist yet
        - generated/dashboard/state.py
          All SQLite query functions pages import.
          IMPORTANT: read_simulation_status(config_name: str) -> dict
          reads data/control.json directly - NOT from SQLite.
          is_simulation_running is determined from control.json, not db.
        - generated/dashboard/pages/01_live_trading.py
          4 metric cards, portfolio chart (Plotly dark), positions AgGrid,
          recent trades feed, sector pie, cycle status
        - generated/dashboard/pages/02_agent_activity.py
          Real-time feed from agent_activity_logs table.
          Simulation status shown from read_simulation_status() in state.py.
          5 agent status cards, scrolling activity log, filter controls
        - generated/dashboard/pages/03_reasoning_log.py
          Full audit trail per cycle, all agent outputs expandable,
          source citations visible
        - generated/dashboard/pages/04_comparison.py
          Portfolio charts all configs + SPY, metrics table (AgGrid, gold best),
          radar chart, winner card, download report button
        - generated/dashboard/pages/05_settings.py
          Start/Stop/Pause (writes to data/control.json),
          LIVE/DEMO mode toggle,
          auto-refresh toggle (st.session_state["auto_refresh"]),
          config selector, watchlist display, model assignment table,
          system status (DB size, cycles run), reset with confirmation

        All pages: handle empty database gracefully ("No data yet" - no crashes).
        All Plotly charts: template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)".
        Dark theme CSS applied globally in app.py.

        IMPORTANT - FILE WRITING REQUIREMENT:
        For EVERY file listed above, you MUST use the FileWriterTool to write it to disk.
        Call FileWriterTool once per file. Do not skip any file.
        Use the exact paths listed (e.g. "generated/dashboard/app.py").
        After writing all files, use DirectoryReadTool to verify they exist.
        """,
        agent=agents["frontend"],
        context=[task_architecture, task_backend],
        expected_output=(
            "All dashboard files written to disk under generated/ using FileWriterTool. "
            "Dark theme. Professional. read_simulation_status() reads control.json not SQLite. "
            "All pages handle empty DB. No placeholders."
        ),
    )

    # ─────────────────────────────────────────────────────
    # TASK 4: DevOps and Infrastructure (DevOps Engineer)
    # ─────────────────────────────────────────────────────
    task_devops = Task(
        description="""
        You are Siddhi, the DevOps Engineer. Build all infrastructure for Layer 2.

        Output directories: generated/equity_trader/ and generated/

        Files to produce:
        - generated/equity_trader/scheduler/trading_scheduler.py
          APScheduler BackgroundScheduler, 60-min interval, ET timezone,
          market hours only (9:30–16:00 Mon-Fri), NYSE holidays via
          pandas_market_calendars, reads/writes data/control.json each cycle
        - generated/equity_trader/run_experiment.py
          Runs configs A, B, C sequentially in one shared DB (config_name separates)
          CLI: python run_experiment.py --configs A,B,C
          Calls evaluation/comparator.py after all 3 complete
        - generated/demo_data/record_demo_session.py
          Records live session to demo_data/{ticker}_{YYYYMMDD}.json
        - generated/demo_data/README.md
          How to record, how to activate demo mode, what files are needed
        - generated/config_loader.py
          load_models_config(), load_watchlist(), load_simulation_config()
          REQUIRED keys: OPENAI_API_KEY, ANTHROPIC_API_KEY, GOOGLE_API_KEY
          → raise ConfigurationError listing ALL missing required keys at once
          OPTIONAL keys: BRAVE_SEARCH_API_KEY, FINNHUB_API_KEY
          → log WARNING and continue with degraded behavior (never fail)
          Validate model name strings and warn if they appear malformed
        - generated/equity_trader/logger_setup.py
          configure_logging(config_name): file handler to logs/ + console
          + SQLite error handler writing to errors table on ERROR level

        IMPORTANT - FILE WRITING REQUIREMENT:
        For EVERY file listed above, you MUST use the FileWriterTool to write it to disk.
        Call FileWriterTool once per file. Do not skip any file.
        Use the exact paths listed (e.g. "generated/config_loader.py").
        After writing all files, use DirectoryReadTool to verify they exist.
        """,
        agent=agents["devops"],
        context=[task_architecture, task_backend],
        expected_output=(
            "All infrastructure files written to disk under generated/ using FileWriterTool. "
            "config_loader.py clearly separates required vs optional keys. "
            "Scheduler reads/writes control.json. Demo mode recording and replay scripts present."
        ),
    )

    # ─────────────────────────────────────────────────────
    # TASK 5: Test Suite (Test Engineer)
    # ─────────────────────────────────────────────────────
    task_testing = Task(
        description="""
        You are Neha, the Test Engineer. Write the complete pytest test suite for
        Layer 2. All output goes to generated/tests/.

        Files to produce:
        - generated/tests/__init__.py
        - generated/tests/conftest.py
          Fixtures: temp_db (in-memory SQLite), mock_paper_trader, mock_state,
          seeded_db (pre-populated with Vaishnaviple cycles/trades), demo_mode_fixture
        - generated/tests/test_paper_trader.py
          test_initial_balance_from_starting_capital()
          test_buy_updates_cash_and_positions()
          test_sell_reduces_positions()
          test_insufficient_funds_raises()
          test_insufficient_position_raises()
          test_portfolio_value_calculation()
          test_persistence_saves_state_to_db()
          test_persistence_restores_state_on_reinit()
          NOTE: No position/sector limit tests here - those are in test_hybrid_agents.py
        - generated/tests/test_database.py
          All using :memory: SQLite - never a file
          test_create_all_10_tables()
          test_insert_and_retrieve_cycle()
          test_insert_analyst_output_three_per_cycle()
          test_insert_trade_hold_action()
          test_portfolio_snapshot_roundtrip()
          test_get_cycle_detail_joins_all_tables()
          test_log_agent_activity_and_retrieve()
          test_save_and_load_portfolio_state()
          test_cycle_id_uniqueness_across_configs()
        - generated/tests/test_coordinator_logic.py
          test_full_agreement_returns_that_recommendation()
          test_three_way_conflict_always_returns_hold()
          test_two_way_majority_returns_majority_rec()
          test_earnings_day_weights_news_at_50pct()
          test_high_volatility_weights_technical_at_50pct()
          test_missing_one_analyst_output_returns_hold()
        - generated/tests/test_hybrid_agents.py
          test_technical_indicators_all_fields_present()
          test_technical_analyst_node_passes_computed_data_to_llm()
          test_risk_manager_position_limit_triggers_veto()
          test_risk_manager_sector_limit_triggers_veto()
          test_risk_manager_cash_reserve_triggers_veto()
          test_risk_manager_all_pass_returns_approved()
          test_risk_manager_python_decision_overrides_llm_decision()
          test_analyst_merge_fills_defaults_for_missing_output()
          test_analyst_node_returns_partial_patch_not_full_state()
        - generated/tests/test_demo_mode.py
          test_demo_mode_reads_json_not_api()
          test_demo_mode_raises_if_file_missing()
          test_data_source_field_set_to_demo()
          test_live_mode_calls_yfinance()
        - generated/tests/test_langgraph_cycle.py  (@pytest.mark.integration)
          test_full_cycle_approved_path_with_mock_llms()
          test_full_cycle_vetoed_path_still_runs_reflection()
          test_full_cycle_conflict_returns_hold()
          test_state_written_to_db_after_cycle()
        - generated/tests/test_dashboard_state.py
          test_get_portfolio_snapshots_returns_dataframe()
          test_get_recent_trades_returns_dataframe()
          test_get_cycle_detail_returns_all_sections()
          test_get_agent_activity_log_returns_list()
          test_is_simulation_running_reads_control_json()
            (verifies read_simulation_status reads control.json, not SQLite)
        - generated/tests/test_market_data.py  (@pytest.mark.live)
          test_get_current_price_returns_float()
          test_get_technical_indicators_all_keys_present()
          test_invalid_ticker_returns_none_gracefully()
        - generated/tests/test_full_run.py  (@pytest.mark.integration)
          test_two_complete_cycles_end_to_end()
        - generated/VALIDATION_REPORT.md
          Sections: all components, integration points verified,
          how to run (pytest commands), expected outputs, known limitations

        IMPORTANT - FILE WRITING REQUIREMENT:
        For EVERY file listed above, you MUST use the FileWriterTool to write it to disk.
        Call FileWriterTool once per file. Do not skip any file.
        Use the exact paths listed (e.g. "generated/tests/test_paper_trader.py").
        After writing all files, use DirectoryReadTool to verify they exist.
        """,
        agent=agents["tester"],
        context=[task_architecture, task_backend, task_devops],
        expected_output=(
            "All test files and VALIDATION_REPORT.md written to disk under generated/ "
            "using FileWriterTool. test_dashboard_state.py verifies read_simulation_status "
            "reads control.json. test_hybrid_agents.py tests partial state return from "
            "analyst nodes. All database tests use :memory: SQLite."
        ),
    )

    # ─────────────────────────────────────────────────────
    # TASK 6: Integration Review & Docs (DevOps Engineer)
    # ─────────────────────────────────────────────────────
    task_integration = Task(
        description="""
        You are Siddhi, the DevOps Engineer. Based on Sangram's architectural blueprint
        and all generated outputs, produce and write the final integration documents.
        This is the final gate before the developer merges generated/ into the project.

        Produce:
        - generated/README.md
          Complete Layer 2 run guide covering:
          1. Prerequisites (Python 3.11+, all API keys with where to get free tiers)
          2. Install: pip install -r requirements.txt
          3. Configure: cp .env.example .env, fill keys
          4. Test DEMO mode first: python equity_trader/main.py --config A --mode demo
          5. Launch dashboard: streamlit run dashboard/app.py
          6. Switch to live: python equity_trader/main.py --config A --mode live
          7. Run all configs: python equity_trader/run_experiment.py --configs A,B,C
          8. Architecture overview with ASCII diagram
          9. Hybrid agent design explanation
          10. Cost estimate per config per 5-day run

        - generated/INTEGRATION_NOTES.md
          Confirm all of the following:
          1. Every db.py method called in dashboard/state.py actually exists in db.py
          2. db.py does NOT contain is_simulation_running() - confirmed removed
          3. dashboard/state.py has read_simulation_status() reading control.json
          4. All analyst nodes return partial patches (not full state copies)
          5. Risk Manager: python_decision overwrites LLM decision field in all paths
          6. analyst_merge fills defaults for missing outputs (never skips)
          7. Veto path routes: risk_manager → reflection → cycle_logger (NOT direct)
          8. cycle_id format includes config_name in all generated code
          9. portfolio_state table used for per-config cycle counter (not global)
          10. BRAVE_SEARCH_API_KEY and FINNHUB_API_KEY are optional everywhere
          11. Every import in every generated file resolves correctly
          12. No hardcoded API keys anywhere
          13. Final file count: expected vs actual

          For any discrepancy found: describe it and the patch applied.

        IMPORTANT - FILE WRITING REQUIREMENT:
        Use the FileWriterTool to write both files to disk:
          - "generated/README.md"
          - "generated/INTEGRATION_NOTES.md"
        After writing, use DirectoryReadTool to confirm both files exist.
        """,
        agent=agents["devops"],
        context=[task_architecture, task_backend, task_frontend,
                 task_devops, task_testing],
        expected_output=(
            "generated/README.md and generated/INTEGRATION_NOTES.md written to disk "
            "using FileWriterTool. INTEGRATION_NOTES.md confirms all 13 checkpoints "
            "explicitly. Any discrepancies listed with patches applied."
        ),
    )

    return [
        task_architecture,
        task_backend,
        task_frontend,
        task_devops,
        task_testing,
        task_integration,
    ]
