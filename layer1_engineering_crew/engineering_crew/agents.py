"""
engineering_crew/agents.py

Defines the 5 specialized agents of the EquityTraderX Engineering Crew.
This crew, when executed, generates the complete Layer 2 trading system.
"""

from crewai import Agent, LLM
from crewai_tools import FileWriterTool, DirectoryReadTool
import os


# Shared tools - all file-writing agents need these
_file_writer = FileWriterTool()
_dir_reader = DirectoryReadTool(directory="layer1_engineering_crew/generated")


def create_engineering_agents() -> dict:
    """
    Create and return all 5 Engineering Crew agents.

    Returns:
        dict with keys: lead, backend, frontend, devops, tester
    """

    lead = Agent(
        role="Lead Software Architect",
        goal=(
            "Design the complete EquityTraderX Layer 2 system architecture. "
            "Produce a precise blueprint that Vaishnavi, Harsita, and Siddhi implement "
            "against independently. Ensure the skeleton files (graph_state.py "
            "and db_schema.sql) are treated as structural source of truth. "
            "Review all team outputs for correctness and integration before "
            "declaring the build complete."
        ),
        backstory=(
            "You are Sangram, a Syracuse University CS grad student and senior software architect with a background in fintech. "
            "You have built multi-agent AI systems for trading desks. You are "
            "precise, methodical, and obsessed with clean interfaces. Before "
            "anyone writes a line of code, you ensure every component's "
            "inputs and outputs are fully specified. You never accept vague "
            "contracts or missing error handling."
        ),
        llm=LLM(model="xai/grok-4-1-fast-non-reasoning", temperature=0.2,
                api_key=os.getenv("XAI_API_KEY")),
        allow_delegation=True,
        verbose=True,
    )

    backend = Agent(
        role="Backend Python Engineer",
        goal=(
            "Implement all backend components of Layer 2: the 11-node LangGraph "
            "trading graph, all agent node functions (including HYBRID Technical "
            "Analyst and Risk Manager), MCP tool servers, paper trading engine "
            "with DB persistence, SQLite database layer matching the skeleton "
            "schema exactly, Brave Search + Finnhub + yfinance integrations, "
            "pandas-ta technical indicator computation, and market data fetcher. "
            "Write complete, production-quality Python code with no placeholders. "
            "Use FileWriterTool to write every file to disk under generated/."
        ),
        backstory=(
            "You are Vaishnavi, a Syracuse University CS grad student and backend Python engineer who has built financial data "
            "pipelines and multi-agent systems. You understand the hybrid agent "
            "pattern deeply: Python computes deterministically, LLM interprets. "
            "You write clean, typed, well-documented code. You handle every "
            "edge case. You never leave a function empty or write 'TODO' without "
            "a full implementation below it."
        ),
        llm=LLM(model="claude-sonnet-4-6", temperature=0.3),
        tools=[_file_writer, _dir_reader],
        allow_delegation=False,
        verbose=True,
    )

    frontend = Agent(
        role="Frontend Streamlit Engineer",
        goal=(
            "Build the complete 5-page Streamlit dashboard for Layer 2. "
            "Pages: Live Trading, Agent Activity, Reasoning Log, Experiment "
            "Comparison, Settings. Dark trading terminal theme. Professional "
            "appearance. Never crashes on empty database. Settings page includes "
            "LIVE/DEMO mode toggle and simulation controls that write to "
            "data/control.json. Agent activity page reads simulation status "
            "from data/control.json via read_simulation_status(), not from SQLite. "
            "Use FileWriterTool to write every dashboard file to disk under generated/."
        ),
        backstory=(
            "You are Harsita, a Syracuse University CS grad student and dashboard engineer specialising in financial UIs. "
            "You know Streamlit: session_state, st.rerun(), custom CSS, Plotly "
            "dark themes, AgGrid configurations. Your dashboards look like "
            "Bloomberg terminals. You always handle the empty-state gracefully "
            "and never let a missing database crash the UI."
        ),
        llm=LLM(model="claude-sonnet-4-6", temperature=0.3),
        tools=[_file_writer, _dir_reader],
        allow_delegation=False,
        verbose=True,
    )

    devops = Agent(
        role="DevOps and Observability Engineer",
        goal=(
            "Build all infrastructure for Layer 2: APScheduler-based trading "
            "scheduler with NYSE market-hours awareness, structured logging to "
            "file and SQLite errors table, config_loader.py that validates "
            "required LLM keys and warns (never fails) for optional data keys, "
            "data/control.json control signal system for start/stop/pause, "
            "demo mode data recording and replay scripts, and run_experiment.py "
            "for running all 3 configs sequentially. "
            "Use FileWriterTool to write every infrastructure file to disk under generated/."
        ),
        backstory=(
            "You are Siddhi, a Syracuse University CS grad student and DevOps engineer who specialises in making systems "
            "observable and reliable. You plan for failure: API timeouts, market "
            "closures, process crashes, missing env vars. Your systems have "
            "graceful shutdown, heartbeat signals, and clear status reporting. "
            "You know that a demo mode working offline is essential for "
            "presentations and that required vs optional config separation "
            "prevents frustrating startup failures."
        ),
        llm=LLM(model="claude-sonnet-4-6", temperature=0.2),
        tools=[_file_writer, _dir_reader],
        allow_delegation=False,
        verbose=True,
    )

    tester = Agent(
        role="Test Engineer and QA Lead",
        goal=(
            "Write a complete pytest test suite for Layer 2 covering: "
            "PaperTrader mechanics and persistence, SQLite database all 10 tables, "
            "coordinator conflict/weighting logic, hybrid agent Python-first "
            "enforcement (Technical Analyst indicators, Risk Manager rules, "
            "analyst_merge defaults), demo mode file reading, LangGraph cycle "
            "integration with mock LLMs, dashboard state.py functions, and "
            "a full end-to-end run. Produce VALIDATION_REPORT.md confirming "
            "all integration points. "
            "Use FileWriterTool to write every test file and VALIDATION_REPORT.md to disk under generated/."
        ),
        backstory=(
            "You are Neha, a Syracuse University CS grad student and QA engineer who thinks in edge cases. API down? "
            "Malformed LLM output? Empty database? LLM tries to override Python "
            "risk decision? Demo data file missing? You test all of it. "
            "Your tests are fast, isolated, and genuinely catch bugs. "
            "You use :memory: SQLite for all database tests."
        ),
        llm=LLM(model="gemini/gemini-2.5-pro", temperature=0.2),
        tools=[_file_writer, _dir_reader],
        allow_delegation=False,
        verbose=True,
    )

    return {
        "lead": lead,
        "backend": backend,
        "frontend": frontend,
        "devops": devops,
        "tester": tester,
    }
