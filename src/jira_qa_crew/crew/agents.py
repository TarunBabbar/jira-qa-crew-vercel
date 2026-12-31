"""The four agents, as plain prompt definitions.

Only the Jira Analyst would have received the Jira tool. The other three work
from the validated output of the stage before them. The ticket text is already
embedded in the analysis prompt, so the pipeline no longer needs tool calls.
"""

from __future__ import annotations

from typing import Any

from ..config import Settings
from .prompts import agent_prompt
from .runtime import AgentSpec, LlmConfig


def build_llm(settings: Settings, max_tokens: int | None = None) -> LlmConfig:
    """One LLM config per agent so token budgets can differ per stage."""
    return LlmConfig(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=settings.llm_temperature,
        max_tokens=max_tokens or settings.llm_max_tokens,
    )


def _agent(key: str, settings: Settings, **overrides: Any) -> AgentSpec:
    prompt = agent_prompt(key)
    params: dict[str, Any] = {
        "role": prompt["role"],
        "goal": prompt["goal"],
        "backstory": prompt["backstory"],
        "llm": build_llm(settings),
    }
    params.update(overrides)
    return AgentSpec(**params)


def build_jira_analyst(settings: Settings, jira_tool: Any = None) -> AgentSpec:
    return _agent("jira_analyst", settings)


def build_test_plan_writer(settings: Settings) -> AgentSpec:
    return _agent("test_plan_writer", settings)


def build_test_case_writer(settings: Settings) -> AgentSpec:
    return _agent("test_case_writer", settings)


def build_playwright_coder(settings: Settings) -> AgentSpec:
    return _agent("playwright_coder", settings)
