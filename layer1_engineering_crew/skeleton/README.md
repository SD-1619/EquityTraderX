# Skeleton Files

These files are pre-written contracts that the Engineering Crew uses when
generating Layer 2 (the EquityTraderX trading system).

- `graph_state.py`: Defines the TradingCycleState TypedDict that flows through
  the LangGraph trading graph. Every field here becomes a SQLite column and a
  Streamlit UI element.

- `db_schema.sql`: Defines all 10 SQLite tables. The Engineering Crew generates
  db.py and all agents to work with this exact schema.

These files must not be modified without updating the Engineering Crew's
MASTER_BUILD_PROMPT accordingly.
