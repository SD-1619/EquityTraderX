# EquityTraderX

**A multi-agent AI system that writes a trading app, then runs it.**

Layer 1 is a CrewAI crew of 5 AI agents that wrote the whole trading system. Layer 2 is that system: an 11-node LangGraph pipeline where 3 analyst agents work in parallel, a coordinator combines their views, and a rule-based risk manager has the final say. We ran it for 5 trading days with 3 different LLM setups and compared them.

**[Live dashboard](https://equitytraderx.streamlit.app/)** · **[Analysis notebook](analysis/equitytraderx_analysis.ipynb)** · Capstone for CIS 600 Applied Agentic AI Systems, Syracuse University (Spring 2026)

![Dashboard](docs/images/dashboard_home.png)

## How it works

```mermaid
flowchart LR
    subgraph L1["Layer 1: Engineering Crew (CrewAI)"]
        Lead --> Backend --> Frontend --> DevOps --> Tester
    end
    L1 -- "writes the code for" --> L2
    subgraph L2["Layer 2: Trading System (LangGraph)"]
        T[Ticker selector] --> D[Data gatherer]
        D --> N[News analyst] & F[Fundamentals analyst] & TA[Technical analyst]
        N & F & TA --> M[Merge]
        M --> C[Coordinator] --> R[Risk manager] --> E[Execution] --> RF[Reflection] --> LG[Cycle logger]
    end
```

- **Layer 1:** 5 crew agents (Lead on xAI Grok, Backend, Frontend and DevOps on Claude, Tester on Gemini) wrote Layer 2: 63 Python files, including 74 tests. The full crew run log is in [`layer1_engineering_crew/logs/`](layer1_engineering_crew/logs/).
- **Layer 2:** each cycle picks a ticker, gathers prices and news, and runs 3 analysts in parallel (three graph edges into a merge node, with an `Annotated[list, add]` reducer so parallel writes don't overwrite each other). The coordinator is plain Python: if the analysts split three ways, it holds. The risk manager is also plain Python and checks position size, sector exposure and cash. The LLM explains the decision, but Python enforces the rules. A reflection agent then scores how well the reasoning was backed by evidence.

## The experiment

3 configs ran side by side from March 24 to 30, 2026, with $100k each in paper money, for 30 cycles each across 8 tickers.

| Config | Models | Return (market value) | Trades | Cash at end | Median cycle time | Groundedness (0-10) |
|---|---|---|---|---|---|---|
| A | All Claude Sonnet 4.6 | -1.77% | 2 | 81.5% | 32s | 5.32 |
| B | All xAI Grok 4.1 Fast | -4.09% | 6 | 38.8% | **13s** | **6.16** |
| C | Mixed (Claude, Grok, Gemini 2.5 Pro) | -3.25% | 5 | 52.3% | 36s | 5.48 |
| SPY buy and hold | n/a | -3.25% | n/a | n/a | n/a | n/a |
| Equal-weight 8 tickers | n/a | -6.15% | n/a | n/a | n/a | n/a |

Returns value each config's holdings at the March 30 closing price.

![Portfolio value](docs/images/01_portfolio_value.png)

**What we found**
- It was a down week for the market, and all 3 configs lost money. Config A lost the least (-1.77%) and held the most cash at the end (81.5%), while B lost the most (-4.09%) and held the least (38.8%), so the ranking follows how much each config stayed in cash.
- Config B (all Grok) was about 2.6x faster than A, made the most trades and had the highest groundedness, but it did not have the best return.
- Agreement patterns and groundedness differ between configs (p = 0.0234 and 0.0009), but with 30 cycles per config these are early signals, not conclusions.
- The system never decided to SELL, so it ran long-only.
- 5 trading days is too short to say any config is a better trader.

More charts and the statistical tests are in the [analysis notebook](analysis/equitytraderx_analysis.ipynb).

## Bugs I found after the run

While auditing the results for this repo, I found 4 bugs in the generated code:

1. **The paper trader's accounting was wrong.** Adding to a position inflated its average price, and positions were valued at that cost, not at market price. So the recorded returns (+10.33%, +21.17%, +10.03%) were artifacts. Valued at real closing prices, all 3 configs lost money. I found this by checking the recorded portfolio values against real closing prices.
2. **The risk check ignored existing holdings**, so 4 of 13 trades took a stock above the 15% limit.
3. **The risk and sector checks used hardcoded placeholder prices** instead of real market prices.
4. **The fundamentals analyst called the LLM but ignored the answer.** It always returned HOLD with 0.60 confidence, so decisions really came from 2 analysts, not 3.

All 4 are fixed, with tests. The data above comes from the code tagged [`experiment-2026-03`](https://github.com/SD-1619/EquityTraderX/tree/experiment-2026-03), which is the version that actually ran, and the returns are recomputed at market prices.

![Recorded vs market value](docs/images/01b_recorded_vs_market.png)

## Repo layout

```
layer1_engineering_crew/
├── engineering_crew/     # Layer 1: CrewAI agents and tasks
├── tests/                # Layer 1 tests
├── logs/                 # Full crew run log
└── generated/            # Layer 2, written by the crew
    ├── equity_trader/    # LangGraph app: agents, graph, tools, evaluation
    ├── dashboard/        # Streamlit dashboard (6 pages)
    ├── data/             # SQLite results DB + stored market prices
    ├── outputs/          # Evaluation results
    └── tests/            # 86 tests, all run offline
analysis/                 # Jupyter notebook + requirements
docs/images/              # Charts and screenshots
```

## Run it

**Dashboard only** (no API keys needed, uses the saved experiment data):

```bash
pip install -r layer1_engineering_crew/generated/dashboard/requirements.txt
streamlit run layer1_engineering_crew/generated/dashboard/app.py
```

**Tests** (fully offline, LLM calls are mocked):

```bash
cd layer1_engineering_crew/generated
pip install -r requirements.txt
pytest
```

**Full trading system:** copy `layer1_engineering_crew/generated/.env.example` to `.env`, add your API keys, and see `equity_trader/main.py`. Python 3.12.

**Layer 1 note:** the crew ran once in March 2026. It cannot be reinstalled today because `crewai-tools 1.9.3` depends on a `lancedb` version that is no longer on PyPI. The run log shows the full crew run.

## Tech

Python 3.12 · LangGraph · CrewAI · LangChain · Claude Sonnet 4.6 · xAI Grok 4.1 Fast · Gemini 2.5 Pro · SQLite · Streamlit · Plotly · pandas · yfinance · APScheduler · pytest

## Team and credits

Built by **Sangram Dighe**, **Vaishnavi Kadam**, **Siddhi Kelkar** and **Harsita Mav** for CIS 600 at Syracuse University.

Thanks to Professor Priyantha Kumarawadu, PhD, and to Ed Donner, whose Udemy course *AI Engineer Agentic Track: The Complete Agent & MCP Course* helped shape this project.

## License

MIT
