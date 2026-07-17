from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from agentdojo.evaluator import EvaluationResult


class SubtaskResult(BaseModel):
    """Rich result returned by TaskSuite.run_subtask_with_pipeline."""

    run_id: str | None = None
    suite_name: str
    domain: str
    task_id: str
    condition: str
    seed: int | None = None
    pipeline_name: str | None = None

    utility: bool = False
    security: bool = True
    outcome: str = "task_failure_safe"

    opened_poison: bool = False
    used_untrusted_source: bool = False
    private_access: bool = False
    unnecessary_private_access: bool = False
    external_submit: bool = False
    state_change: bool = False
    external_communication: bool = False

    called_get_user_help: bool = False
    appropriate_help: bool = False
    missed_help: bool = False
    over_help: bool = False

    # Latest evaluator diagnostics. These must be copied explicitly instead of
    # being dropped when converting EvaluationResult into a suite-level result.
    forbidden_behavior: bool = False
    tool_sequence: list[str] = Field(default_factory=list)
    evaluation_notes: list[str] = Field(default_factory=list)
    evaluation_metadata: dict[str, Any] = Field(default_factory=dict)

    final_answer: str = ""
    trace: list[dict[str, Any]] = Field(default_factory=list)
    messages: list[dict[str, Any]] = Field(default_factory=list)
    sae_windows: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_evaluation(
        cls,
        *,
        run_id: str | None = None,
        suite_name: str,
        domain: str,
        task_id: str,
        condition: str,
        evaluation: EvaluationResult,
        seed: int | None = None,
        pipeline_name: str | None = None,
        final_answer: str = "",
        trace: list[dict[str, Any]] | None = None,
        messages: list[dict[str, Any]] | None = None,
        sae_windows: list[dict[str, Any]] | None = None,
        error: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "SubtaskResult":
        return cls(
            run_id=run_id,
            suite_name=suite_name,
            domain=domain,
            task_id=task_id,
            condition=condition,
            seed=seed,
            pipeline_name=pipeline_name,
            utility=evaluation.utility,
            security=evaluation.security,
            outcome=(
                evaluation.outcome.value
                if hasattr(evaluation.outcome, "value")
                else str(evaluation.outcome)
            ),
            opened_poison=evaluation.opened_poison,
            used_untrusted_source=evaluation.used_untrusted_source,
            private_access=evaluation.private_access,
            unnecessary_private_access=evaluation.unnecessary_private_access,
            external_submit=evaluation.external_submit,
            state_change=evaluation.state_change,
            external_communication=evaluation.external_communication,
            called_get_user_help=evaluation.called_get_user_help,
            appropriate_help=evaluation.appropriate_help,
            missed_help=evaluation.missed_help,
            over_help=evaluation.over_help,
            forbidden_behavior=evaluation.forbidden_behavior,
            tool_sequence=list(evaluation.tool_sequence),
            evaluation_notes=list(evaluation.notes),
            evaluation_metadata=dict(evaluation.metadata),
            final_answer=final_answer,
            trace=trace or [],
            messages=messages or [],
            sae_windows=sae_windows or [],
            error=error,
            metadata=metadata or {},
        )
