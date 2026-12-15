"""
tests/test_agents_load.py

Verifies the 5 Engineering Crew agents are configured correctly.
Uses fake_crewai fixture so no real API calls are made.
"""

import pytest


def test_lead_agent_created(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    lead = agents["lead"]
    assert "Architect" in lead.role
    assert lead.allow_delegation is True


def test_backend_agent_created(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    backend = agents["backend"]
    assert "Backend" in backend.role
    assert backend.allow_delegation is False


def test_frontend_agent_created(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    frontend = agents["frontend"]
    assert "Frontend" in frontend.role
    assert frontend.allow_delegation is False


def test_devops_agent_created(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    devops = agents["devops"]
    assert "DevOps" in devops.role
    assert devops.allow_delegation is False


def test_tester_agent_created(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    tester = agents["tester"]
    assert "Test" in tester.role
    assert tester.allow_delegation is False


def test_all_five_agents_present(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    assert set(agents.keys()) == {"lead", "backend", "frontend", "devops", "tester"}


def test_all_agents_have_non_none_llm(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    for name, agent in agents.items():
        assert agent.llm is not None, f"Agent {name!r} has None llm"


def test_lead_uses_grok(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    assert "grok" in agents["lead"].llm.model


def test_backend_uses_claude(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    assert "claude" in agents["backend"].llm.model


def test_tester_uses_gemini(fake_crewai):
    from engineering_crew.agents import create_engineering_agents
    agents = create_engineering_agents()
    assert "gemini" in agents["tester"].llm.model
