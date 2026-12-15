"""
engineering_crew/crew.py

Assembles the Engineering Crew with hierarchical process.
The Lead Developer (Sangram) acts as manager and reviews all outputs.
"""

from crewai import Crew, Process
from .agents import create_engineering_agents
from .tasks import create_tasks
from .prompt import MASTER_BUILD_PROMPT
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def build_crew() -> Crew:
    """
    Build and return the assembled Engineering Crew.

    The crew uses Process.hierarchical so the Lead agent orchestrates
    task delegation and reviews outputs before passing context forward.
    """
    agents = create_engineering_agents()
    tasks = create_tasks(agents, MASTER_BUILD_PROMPT)

    # Pre-create the full generated/ directory tree so FileWriterTool
    # never hits "No such file or directory" on intermediate paths.
    gen = Path("generated")
    for d in [
        gen,
        gen / "config",
        gen / "equity_trader" / "graph",
        gen / "equity_trader" / "agents",
        gen / "equity_trader" / "researcher",
        gen / "equity_trader" / "tools",
        gen / "equity_trader" / "database",
        gen / "equity_trader" / "scheduler",
        gen / "equity_trader" / "evaluation",
        gen / "dashboard" / "pages",
        gen / "demo_data",
        gen / "tests",
    ]:
        d.mkdir(parents=True, exist_ok=True)
    Path("logs").mkdir(exist_ok=True)

    crew = Crew(
        agents=[
            agents["backend"],
            agents["frontend"],
            agents["devops"],
            agents["tester"],
        ],
        tasks=tasks,
        process=Process.hierarchical,
        manager_agent=agents["lead"],
        verbose=True,
        memory=True,
        embedder={
            "provider": "openai",
            "config": {"model": "text-embedding-3-small"},
        },
        output_log_file="logs/engineering_crew_run.log",
    )

    return crew
