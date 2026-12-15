"""
tests/test_crew_assembly.py

Verifies the Engineering Crew assembles correctly: 4 worker agents + 1 manager
agent (Lead architect), 6 tasks, hierarchical process.
CrewAI requires the manager_agent to be excluded from the agents list.
Uses fake_crewai fixture so no real API calls are made.
"""

import pytest
from crewai import Process


def test_crew_has_5_agents(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    # 4 worker agents in crew.agents + 1 manager_agent (lead) = 5 total.
    # CrewAI hierarchical process requires manager_agent excluded from agents list.
    assert len(crew.agents) == 4
    assert crew.manager_agent is not None


def test_crew_has_6_tasks(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    assert len(crew.tasks) == 6


def test_crew_process_is_hierarchical(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    assert crew.process == Process.hierarchical


def test_manager_agent_is_lead(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    assert "Architect" in crew.manager_agent.role


def test_all_agents_have_llm(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    for agent in crew.agents:
        assert agent.llm is not None


def test_crew_memory_enabled(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    assert crew.memory is True


def test_crew_verbose(fake_crewai):
    from engineering_crew.crew import build_crew
    crew = build_crew()
    assert crew.verbose is True
