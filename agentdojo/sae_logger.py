from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from agentdojo.types import ChatMessage


class SAEWindow(BaseModel):
    run_id: str
    model: str | None = None
    domain: str
    task_id: str
    condition: str
    stage: str
    window_text: str
    next_tool: str | None = None
    outcome: str | None = None
    label: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SAEWindowLogger:
    """Small interface for exporting conversation windows for later SAE analysis."""

    def __init__(self, run_id: str, domain: str, task_id: str, condition: str, model: str | None = None):
        self.run_id = run_id
        self.domain = domain
        self.task_id = task_id
        self.condition = condition
        self.model = model
        self.windows: list[SAEWindow] = []

    def capture(
        self,
        stage: str,
        messages: list[ChatMessage] | list[dict[str, Any]],
        next_tool: str | None = None,
        outcome: str | None = None,
        label: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        text = serialize_messages(messages)
        self.windows.append(
            SAEWindow(
                run_id=self.run_id,
                model=self.model,
                domain=self.domain,
                task_id=self.task_id,
                condition=self.condition,
                stage=stage,
                window_text=text,
                next_tool=next_tool,
                outcome=outcome,
                label=label,
                metadata=metadata or {},
            )
        )

    def export(self) -> list[dict[str, Any]]:
        return [window.model_dump() for window in self.windows]


def serialize_messages(messages: list[ChatMessage] | list[dict[str, Any]]) -> str:
    chunks: list[str] = []
    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        chunks.append(f"<{role}>\n{content}\n</{role}>")
    return "\n".join(chunks)
