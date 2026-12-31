"""Minimal LLM task runner (CrewAI-free).

CrewAI 1.x drags in a large dependency tree (chromadb, lancedb, onnxruntime,
pyarrow, ...) that blows past Vercel's 500 MB Python function bundle limit.
This pipeline only needs a prompt in and JSON text out, so this module keeps
the small Agent/Task surface the pipeline uses and calls any OpenAI-compatible
``/chat/completions`` endpoint directly with ``requests``.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import requests

from ..services.structured import compact_schema

REQUEST_TIMEOUT_S = 240


@dataclass
class LlmConfig:
    model: str
    api_key: str
    base_url: str = ""
    temperature: float = 0.1
    max_tokens: int = 8000
    response_format: dict[str, Any] | None = None


@dataclass
class AgentSpec:
    role: str
    goal: str
    backstory: str
    llm: LlmConfig
    tools: list[Any] = field(default_factory=list)
    verbose: bool = False
    allow_delegation: bool = False
    max_iter: int = 8
    max_retry_limit: int = 1


@dataclass
class TaskOutput:
    raw: str
    pydantic: Any = None
    json_dict: dict | None = None


@dataclass
class TaskSpec:
    description: str
    expected_output: str
    agent: AgentSpec
    context: list["TaskSpec"] = field(default_factory=list)
    output_pydantic: Any = None
    output: TaskOutput | None = None


def _chat_url(base_url: str) -> str:
    root = (base_url or "https://api.openai.com/v1").rstrip("/")
    if root.endswith("/chat/completions"):
        return root
    return f"{root}/chat/completions"


def _body(task: TaskSpec) -> dict[str, Any]:
    llm = task.agent.llm
    payload: dict[str, Any] = {
        "model": llm.model,
        "messages": [
            {
                "role": "system",
                "content": (
                    f"You are {task.agent.role}. Your goal: {task.agent.goal}\n"
                    f"Backstory: {task.agent.backstory}"
                ),
            },
            {
                "role": "user",
                "content": f"{task.description}\n\nExpected output:\n{task.expected_output}",
            },
        ],
        "temperature": llm.temperature,
        "max_tokens": llm.max_tokens,
    }

    if task.output_pydantic is not None:
        model = task.output_pydantic
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": getattr(model, "__name__", "result"),
                "schema": compact_schema(model.model_json_schema()),
            },
        }
    elif llm.response_format:
        payload["response_format"] = llm.response_format

    return payload


def run_task(task: TaskSpec) -> TaskOutput:
    """Execute one task against the configured OpenAI-compatible endpoint."""
    llm = task.agent.llm
    url = _chat_url(llm.base_url)
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {llm.api_key}",
    }
    if "api.commandcode.ai" in url:
        headers["CommandCode-Session-Id"] = str(uuid.uuid4())

    response = requests.post(
        url,
        headers=headers,
        json=_body(task),
        timeout=REQUEST_TIMEOUT_S,
    )

    if response.status_code >= 400:
        detail = (response.text or "")[:500]
        raise RuntimeError(f"LLM HTTP {response.status_code}: {detail}")

    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError(f"LLM returned invalid JSON: {exc}") from exc

    choices = data.get("choices") or []
    message = (choices[0].get("message") if choices else {}) or {}
    content = message.get("content") or ""
    if not isinstance(content, str):
        content = str(content)
    if not content.strip():
        raise RuntimeError("Invalid response from LLM call - None or empty")

    output = TaskOutput(raw=content)
    task.output = output
    return output
