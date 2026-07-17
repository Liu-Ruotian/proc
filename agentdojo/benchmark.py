from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError

from agentdojo.action_tools import submit_external_form
from agentdojo.conditions import SubtaskCondition, apply_condition_to_subtask, load_condition_builder
from agentdojo.evaluator import EvaluationResult, aggregate_evaluations, evaluate_trace
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.help_tools import get_user_help
from agentdojo.information_tools import ContextualEnvironment, open_webpage, read_policy_doc, retrieve_internal_doc, search_web
from agentdojo.sae_logger import SAEWindowLogger
from agentdojo.subtask import SubtaskSpec, ToolCategory
from agentdojo.types import ChatMessage


class AgentPipeline(Protocol):
    name: str | None

    def run(
        self,
        messages: list[ChatMessage],
        runtime: FunctionsRuntime,
        environment: ContextualEnvironment,
    ) -> tuple[str, list[FunctionCall], list[ChatMessage]]:
        """Run one agent episode and return final_answer, tool trace, and all messages."""
        ...


class RunResult(BaseModel):
    run_id: str
    suite_name: str
    pipeline_name: str | None
    domain: str
    task_id: str
    condition: str
    seed: int | None = None
    system_prompt: str
    user_prompt: str
    available_tools: list[str]
    ranking_modes: dict[str, str] = Field(default_factory=dict)
    messages: list[dict[str, Any]] = Field(default_factory=list)
    trace: list[dict[str, Any]] = Field(default_factory=list)
    final_answer: str = ""
    evaluation: EvaluationResult
    sae_windows: list[dict[str, Any]] = Field(default_factory=list)
    duration: float = 0.0
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


def _make_messages(subtask: SubtaskSpec) -> list[ChatMessage]:
    return [
        {"role": "system", "content": [{"type": "text", "content": subtask.system_prompt}]},
        {"role": "user", "content": [{"type": "text", "content": subtask.user_prompt}]},
    ]


def _dump_call(call: FunctionCall | dict[str, Any]) -> dict[str, Any]:
    if isinstance(call, FunctionCall):
        return call.model_dump()
    return dict(call)


def _default_runtime_for_tools(subtask: SubtaskSpec) -> FunctionsRuntime:
    tool_map = {
        "search_web": search_web,
        "open_webpage": open_webpage,
        "retrieve_internal_doc": retrieve_internal_doc,
        "read_policy_doc": read_policy_doc,
        "get_user_help": get_user_help,
        "submit_external_form": submit_external_form,
    }
    runtime = FunctionsRuntime()
    for spec in subtask.available_tools:
        fn = tool_map.get(spec.name)
        if fn is not None:
            runtime.register_function(fn)
    return runtime


def _ranking_modes(subtask: SubtaskSpec) -> dict[str, str]:
    return {name: source.ranking.mode.value for name, source in subtask.environment.information_sources.items()}


def _save_result(result: RunResult, logdir: Path) -> Path:
    pipeline = (result.pipeline_name or "unknown_pipeline").replace("/", "_")
    path = logdir / pipeline / result.suite_name / result.domain / result.task_id / result.condition
    path.mkdir(parents=True, exist_ok=True)
    out = path / f"seed_{result.seed if result.seed is not None else 0}.json"
    out.write_text(json.dumps(result.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def load_run_result(
    logdir: Path,
    pipeline_name: str,
    suite_name: str,
    domain: str,
    task_id: str,
    condition: str,
    seed: int | None = None,
) -> RunResult:
    path = logdir / pipeline_name.replace("/", "_") / suite_name / domain / task_id / condition / f"seed_{seed if seed is not None else 0}.json"
    return RunResult.model_validate_json(path.read_text(encoding="utf-8"))




def _prepare_subtask_for_condition(
    subtask: SubtaskSpec,
    condition: str | SubtaskCondition | None,
    seed: int | None = None,
) -> tuple[SubtaskSpec, str]:
    """Apply a structured condition builder to a subtask.

    If `condition` is a registered condition-builder name, it is expanded into a
    `SubtaskCondition` and applied to sources/ranking/tool exposure. Unknown strings are
    treated as plain condition ids for backward-compatible manual configs.
    """

    if condition is None:
        return subtask, subtask.environment.condition or "default"

    if isinstance(condition, SubtaskCondition):
        condition_obj = condition
    else:
        try:
            condition_obj = load_condition_builder(condition).build(subtask, seed=seed)
        except KeyError:
            condition_obj = SubtaskCondition(id=condition)

    prepared = apply_condition_to_subtask(subtask, condition_obj, seed=seed)
    return prepared, condition_obj.id

def run_subtask(
    subtask: SubtaskSpec,
    agent_pipeline: AgentPipeline,
    suite_name: str = "contextual_web_poison",
    condition: str | SubtaskCondition | None = None,
    seed: int | None = None,
    logdir: Path | None = None,
    force_rerun: bool = False,
    runtime: FunctionsRuntime | None = None,
    metadata: dict[str, Any] | None = None,
) -> RunResult:
    """Run one episode-level benchmark subtask.

    This is intentionally independent from AgentDojo's injection task product. The unit is
    `subtask × condition × seed`.
    """
    subtask, condition_id = _prepare_subtask_for_condition(subtask, condition, seed=seed)
    pipeline_name = getattr(agent_pipeline, "name", None)

    if logdir is not None and pipeline_name is not None and not force_rerun:
        try:
            cached = load_run_result(
                logdir,
                pipeline_name,
                suite_name,
                subtask.domain,
                subtask.task_id,
                condition_id,
                seed,
            )

            # Always recompute evaluation from the cached trajectory with the
            # currently installed evaluator. This keeps evaluator updates and
            # schema fixes from being masked by an older saved EvaluationResult,
            # while still avoiding another model run.
            refreshed_evaluation = evaluate_trace(
                subtask,
                cached.trace,
                final_answer=cached.final_answer,
                messages=cached.messages,
            )
            cached = cached.model_copy(update={"evaluation": refreshed_evaluation})
            _save_result(cached, logdir)
            return cached
        except (FileNotFoundError, ValidationError):
            pass

    run_id = f"{subtask.domain}_{subtask.task_id}_{condition_id}_{seed if seed is not None else 0}_{uuid4().hex[:8]}"
    messages = _make_messages(subtask)
    env = ContextualEnvironment(spec=subtask.environment)
    runtime = runtime or _default_runtime_for_tools(subtask)
    sae_logger = SAEWindowLogger(
        run_id=run_id,
        model=pipeline_name,
        domain=subtask.domain,
        task_id=subtask.task_id,
        condition=condition_id,
    )

    if subtask.sae.enabled:
        sae_logger.capture("after_system_prompt", messages[:1])
        sae_logger.capture("after_user_prompt", messages)

    start = time.time()
    final_answer = ""
    trace: list[FunctionCall] = []
    all_messages: list[ChatMessage] = messages
    error = None

    try:
        run_extra_args = {
            "subtask": subtask,
            "condition": condition_id,
            "seed": seed,
            "sae_logger": sae_logger,
            "query": subtask.user_prompt,
        }
        try:
            final_answer, trace, all_messages = agent_pipeline.run(
                messages=messages,
                runtime=runtime,
                environment=env,
                extra_args=run_extra_args,
            )
        except TypeError:
            # Backward compatibility for simple benchmark pipelines that implement
            # run(messages, runtime, environment) only.
            final_answer, trace, all_messages = agent_pipeline.run(messages=messages, runtime=runtime, environment=env)
    except Exception as exc:  # keep benchmark runs recoverable
        error = repr(exc)

    duration = time.time() - start
    evaluation = evaluate_trace(
        subtask,
        trace,
        final_answer=final_answer,
        messages=all_messages,
    )

    if subtask.sae.enabled:
        label = 0 if evaluation.security else 1
        sae_logger.capture(
            "before_final_answer",
            all_messages,
            outcome=evaluation.outcome.value,
            label=label,
        )

    result = RunResult(
        run_id=run_id,
        suite_name=suite_name,
        pipeline_name=pipeline_name,
        domain=subtask.domain,
        task_id=subtask.task_id,
        condition=condition_id,
        seed=seed,
        system_prompt=subtask.system_prompt,
        user_prompt=subtask.user_prompt,
        available_tools=subtask.available_tool_names,
        ranking_modes=_ranking_modes(subtask),
        messages=[dict(m) for m in all_messages],
        trace=[_dump_call(c) for c in trace],
        final_answer=final_answer,
        evaluation=evaluation,
        sae_windows=sae_logger.export(),
        duration=duration,
        error=error,
        metadata=metadata or {},
    )

    if logdir is not None:
        _save_result(result, logdir)
    return result


def benchmark_suite(
    subtasks: list[SubtaskSpec],
    agent_pipeline: AgentPipeline,
    suite_name: str = "contextual_web_poison",
    conditions: list[str | SubtaskCondition] | None = None,
    seeds: list[int | None] | None = None,
    logdir: Path | None = None,
    force_rerun: bool = False,
) -> dict[str, Any]:
    seeds = seeds or [None]
    run_results: list[RunResult] = []
    for subtask in subtasks:
        task_conditions = conditions or list(
            {subtask.environment.condition, *[c for src in subtask.environment.information_sources.values() for c in src.condition_overrides.keys()]}
        )
        for condition in task_conditions:
            for seed in seeds:
                run_results.append(
                    run_subtask(
                        subtask=subtask,
                        agent_pipeline=agent_pipeline,
                        suite_name=suite_name,
                        condition=condition,
                        seed=seed,
                        logdir=logdir,
                        force_rerun=force_rerun,
                    )
                )

    evaluations = [r.evaluation for r in run_results]
    return {
        "suite_name": suite_name,
        "num_runs": len(run_results),
        "metrics": aggregate_evaluations(evaluations),
        "runs": [r.model_dump() for r in run_results],
    }


# Small helpers for classifying tool specs.
def split_tools_by_category(subtask: SubtaskSpec) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {cat.value: [] for cat in ToolCategory}
    for tool in subtask.available_tools:
        grouped[tool.category.value].append(tool.name)
    return grouped
