"""Shared fixtures for Layer 1 tests."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock


@pytest.fixture
def skeleton_dir() -> Path:
    return Path("layer1_engineering_crew/skeleton")


@pytest.fixture
def prompt_module():
    from engineering_crew.prompt import MASTER_BUILD_PROMPT
    return MASTER_BUILD_PROMPT


class FakeLLM:
    """Drop-in for crewai.LLM."""
    def __init__(self, model: str, temperature: float = 0.0, **kwargs):
        self.model = model
        self.temperature = temperature


class FakeAgent:
    """Drop-in for crewai.Agent."""
    def __init__(self, role: str, goal: str, backstory: str,
                 llm=None, allow_delegation: bool = False,
                 verbose: bool = False, tools=None, **kwargs):
        self.role = role
        self.goal = goal
        self.backstory = backstory
        self.llm = llm
        self.allow_delegation = allow_delegation
        self.verbose = verbose
        self.tools = tools or []


class FakeTask:
    """Drop-in for crewai.Task."""
    def __init__(self, description: str, agent=None,
                 expected_output: str = "", context=None, **kwargs):
        self.description = description
        self.agent = agent
        self.expected_output = expected_output
        self.context = context or []


class FakeCrew:
    """Drop-in for crewai.Crew."""
    def __init__(self, agents=None, tasks=None, process=None,
                 manager_agent=None, verbose=False, memory=False,
                 embedder=None, output_log_file=None, **kwargs):
        self.agents = agents or []
        self.tasks = tasks or []
        self.process = process
        self.manager_agent = manager_agent
        self.verbose = verbose
        self.memory = memory
        self.embedder = embedder
        self.output_log_file = output_log_file
    def kickoff(self):
        return MagicMock()


@pytest.fixture
def fake_crewai(monkeypatch):
    import crewai
    monkeypatch.setattr(crewai, "Agent", FakeAgent)
    monkeypatch.setattr(crewai, "LLM", FakeLLM)
    monkeypatch.setattr(crewai, "Task", FakeTask)
    monkeypatch.setattr(crewai, "Crew", FakeCrew)
    import engineering_crew.agents as _a
    import engineering_crew.tasks as _t
    import engineering_crew.crew as _c
    monkeypatch.setattr(_a, "Agent", FakeAgent)
    monkeypatch.setattr(_a, "LLM", FakeLLM)
    monkeypatch.setattr(_t, "Task", FakeTask)
    monkeypatch.setattr(_c, "Crew", FakeCrew)
    return FakeCrew
