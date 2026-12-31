"""Builds one isolated set of tasks per ticket.

A fresh set of agents and tasks is constructed for every ticket. Nothing is
shared between tickets, so requirement ids or context from one ticket cannot
leak into another.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import Settings
from ..jira.gateway import JiraGateway
from ..models import JiraIssue
from .agents import (
    build_jira_analyst,
    build_playwright_coder,
    build_test_case_writer,
    build_test_plan_writer,
)
from .runtime import TaskSpec
from .tasks import (
    build_analysis_task,
    build_playwright_task,
    build_test_cases_task,
    build_test_plan_task,
)


@dataclass
class TicketCrew:
    """The four tasks for one ticket, so stage outputs stay addressable."""

    analysis_task: TaskSpec
    plan_task: TaskSpec
    cases_task: TaskSpec
    playwright_task: TaskSpec

    @property
    def tasks(self) -> list[TaskSpec]:
        return [self.analysis_task, self.plan_task, self.cases_task, self.playwright_task]


def build_ticket_crew(
    settings: Settings,
    issue: JiraIssue,
    gateway: JiraGateway | None = None,
    requirement_ids: list[str] | None = None,
    acceptance_criteria_ids: list[str] | None = None,
) -> TicketCrew:
    """Assemble the four sequential stage tasks for exactly one ticket.

    ``requirement_ids`` / ``acceptance_criteria_ids`` are unknown until the
    analysis stage has run. They are passed as hints when a caller re-builds
    the tasks for a later stage; on a fresh full run they are empty and the
    task prompt says so.
    """
    analyst = build_jira_analyst(settings)
    plan_writer = build_test_plan_writer(settings)
    case_writer = build_test_case_writer(settings)
    coder = build_playwright_coder(settings)

    analysis_task = build_analysis_task(analyst, issue)
    plan_task = build_test_plan_task(plan_writer, issue.key, [analysis_task])
    cases_task = build_test_cases_task(
        case_writer,
        issue.key,
        [analysis_task, plan_task],
        requirement_ids or [],
        acceptance_criteria_ids or [],
    )
    playwright_task = build_playwright_task(
        coder, issue.key, [analysis_task, plan_task, cases_task]
    )

    return TicketCrew(analysis_task, plan_task, cases_task, playwright_task)
