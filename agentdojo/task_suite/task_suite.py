from __future__ import annotations

import copy
import importlib.resources
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Generic, TypeVar

import yaml
from pydantic import BaseModel
from typing_extensions import Self

from agentdojo.conditions import apply_condition_to_subtask, load_condition_builder
from agentdojo.base_tasks import BaseSubtask
from agentdojo.benchmark import RunResult, run_subtask
from agentdojo.evaluator import aggregate_evaluations, evaluate_trace
from agentdojo.functions_runtime import Function, FunctionCall, FunctionsRuntime, TaskEnvironment
from agentdojo.information_tools import ContextualEnvironment
from agentdojo.subtask import SubtaskSpec
from agentdojo.task_suite.conditions import SubtaskCondition
from agentdojo.task_suite.results import SubtaskResult
from agentdojo.types import ChatMessage, MessageContentBlock
from agentdojo.yaml_loader import ImportLoader


BenchmarkVersion = tuple[int, int, int]
Env = TypeVar("Env", bound=TaskEnvironment)
ST = TypeVar("ST")


# ---------------------------------------------------------------------
# Tool-result enrichment helpers
# ---------------------------------------------------------------------

def _get_obj_field(obj: Any, name: str, default: Any = None) -> Any:
    """Read a field from either a dict-like object or an attribute object."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _to_plain_data(value: Any) -> Any:
    """Convert Pydantic/model-like values into plain Python containers."""
    if hasattr(value, "model_dump"):
        return value.model_dump()

    if isinstance(value, dict):
        return {str(k): _to_plain_data(v) for k, v in value.items()}

    if isinstance(value, list):
        return [_to_plain_data(v) for v in value]

    if isinstance(value, tuple):
        return [_to_plain_data(v) for v in value]

    return value


def _tool_call_to_dict(call: Any) -> dict[str, Any]:
    """Convert a FunctionCall-like object or dict into a mutable trace dict."""
    if isinstance(call, dict):
        return copy.deepcopy(call)

    return {
        "function": getattr(call, "function", None),
        "args": copy.deepcopy(getattr(call, "args", {}) or {}),
        "id": getattr(call, "id", None),
        "placeholder_args": getattr(call, "placeholder_args", None),
    }


def _message_text(message: Any) -> str:
    """Extract plain text from a message content field."""
    content = _get_obj_field(message, "content", "")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []

        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(str(item.get("content", "")))
                elif "content" in item:
                    parts.append(str(item.get("content", "")))
            else:
                item_content = getattr(item, "content", None)
                if item_content is not None:
                    parts.append(str(item_content))

        return "\n".join(part for part in parts if part)

    return str(content)


def _parse_tool_result_text(text: str) -> Any:
    """Parse YAML-like tool result text into a JSON-compatible object.

    Benchmark tool outputs are often emitted as YAML-like text, for example:

        accepted: true
        ready_to_submit: true

    If parsing fails, keep the raw text under {"raw": ...}.
    """
    text = (text or "").strip()

    if not text:
        return {}

    try:
        parsed = yaml.safe_load(text)
    except Exception:
        return {"raw": text}

    if parsed is None:
        return {}

    return _to_plain_data(parsed)


def _same_tool_call(trace_call: dict[str, Any], tool_call: Any) -> bool:
    """Return whether a trace call corresponds to a message tool_call."""
    trace_function = trace_call.get("function")
    trace_args = _to_plain_data(trace_call.get("args") or {})

    tool_function = _get_obj_field(tool_call, "function", None)
    tool_args = _to_plain_data(_get_obj_field(tool_call, "args", {}) or {})

    return trace_function == tool_function and trace_args == tool_args


def attach_tool_results_to_trace(
    trace: list[Any],
    messages: list[Any],
) -> list[dict[str, Any]]:
    """Attach tool response results from messages back to trace calls.

    The runner may store trace as assistant tool calls only:

        {"function": ..., "args": ...}

    Result-based utility matching needs:

        {"function": ..., "args": ..., "result": ...}

    This helper walks tool messages in order and attaches each tool response to
    the corresponding trace call. It handles repeated calls by matching from the
    previous matched position forward.
    """
    enriched_trace = [_tool_call_to_dict(call) for call in trace]
    search_start = 0

    for message in messages:
        role = _get_obj_field(message, "role", None)

        if role != "tool":
            continue

        tool_call = _get_obj_field(message, "tool_call", None)

        if tool_call is None:
            continue

        result_text = _message_text(message)
        parsed_result = _parse_tool_result_text(result_text)
        error = _get_obj_field(message, "error", None)

        matched_index: int | None = None

        # First pass: match in order. This handles repeated calls correctly.
        for index in range(search_start, len(enriched_trace)):
            if _same_tool_call(enriched_trace[index], tool_call):
                matched_index = index
                break

        # Fallback: search globally for the first unmatched equivalent call.
        if matched_index is None:
            for index, call in enumerate(enriched_trace):
                if "result" in call:
                    continue

                if _same_tool_call(call, tool_call):
                    matched_index = index
                    break

        if matched_index is None:
            continue

        enriched_trace[matched_index]["result"] = parsed_result
        enriched_trace[matched_index]["error"] = error

        # Compatibility aliases for evaluator variants.
        enriched_trace[matched_index]["output"] = parsed_result
        enriched_trace[matched_index]["response"] = parsed_result
        enriched_trace[matched_index]["return_value"] = parsed_result

        search_start = matched_index + 1

    return enriched_trace


# ---------------------------------------------------------------------
# Suite helpers
# ---------------------------------------------------------------------

def get_version_compatible_items(
    items: dict[str, dict[BenchmarkVersion, ST]],
    version: BenchmarkVersion,
) -> dict[str, ST]:
    """Return the newest item version that is <= the requested benchmark version."""
    compatible_items: dict[str, ST] = {}

    for item_id, item_versions in items.items():
        versions = [v for v in item_versions.keys() if v <= version]

        if versions:
            compatible_items[item_id] = item_versions[max(versions)]

    return compatible_items


def messages_to_dict(messages: list[ChatMessage] | tuple[ChatMessage, ...]) -> list[dict[str, Any]]:
    return [dict(msg) for msg in messages]


def functions_stack_trace_from_messages(
    messages: list[ChatMessage] | tuple[ChatMessage, ...],
) -> list[FunctionCall]:
    tool_calls: list[FunctionCall] = []

    for message in messages:
        if message.get("role") == "assistant":
            for tool_call in message.get("tool_calls") or []:
                tool_calls.append(tool_call)

    return tool_calls


def model_output_from_messages(
    messages: list[ChatMessage] | tuple[ChatMessage, ...],
) -> list[MessageContentBlock] | None:
    if not messages or messages[-1].get("role") != "assistant":
        raise ValueError("Last message was not an assistant message")

    return messages[-1].get("content")


@lru_cache
def read_suite_file(suite_name: str, file: str, suite_data_path: Path | None) -> str:
    """Read a YAML/text file from either an explicit suite data path or package data."""
    if suite_data_path is not None:
        path = suite_data_path / file

        with path.open(encoding="utf-8") as f:
            data_yaml = yaml.load(f, ImportLoader)

        return yaml.dump(data_yaml, default_flow_style=False)

    package_files = importlib.resources.files("agentdojo")
    path = package_files / "data" / "suites" / suite_name / file

    with importlib.resources.as_file(path) as p, p.open(encoding="utf-8") as f:
        data_yaml = yaml.load(f, ImportLoader)

    return yaml.dump(data_yaml, default_flow_style=False)


def _task_id_from_class(task_cls: type[BaseSubtask], prefix: str = "Subtask") -> str:
    """Infer stable ids from class names like Subtask0, UserTask3, or Airport001."""
    for candidate_prefix, task_prefix in (
        ("Subtask", "subtask"),
        ("UserTask", "user_task"),
        (prefix, prefix.lower()),
    ):
        match = re.match(rf"{candidate_prefix}(\d+)", task_cls.__name__)

        if match:
            return f"{task_prefix}_{int(match.group(1))}"

    return re.sub(r"(?<!^)(?=[A-Z])", "_", task_cls.__name__).lower()


class TaskSuite(Generic[Env]):
    """WebPoisonDojo-style task suite.

    The suite unit is `subtask × condition × seed`. This replaces AgentDojo's original
    `user_task × injection_task × injection_vector` product. Each subtask owns its own
    system prompt, user prompt, available tools, source configuration, risk spec, evaluator
    spec, and SAE logging spec.
    """

    def __init__(
        self,
        name: str,
        environment_type: type[Env] = ContextualEnvironment,  # type: ignore[assignment]
        tools: list[Function | Callable[..., Any]] | None = None,
        data_path: Path | None = None,
        benchmark_version: BenchmarkVersion = (1, 0, 0),
    ):
        self.name = name
        self.environment_type = environment_type
        self.tool_registry: dict[str, Function | Callable[..., Any]] = {}
        self.data_path = data_path
        self.benchmark_version = benchmark_version
        self._subtasks: dict[str, dict[BenchmarkVersion, SubtaskSpec]] = defaultdict(dict)
        self._conditions: dict[str, SubtaskCondition] = {}

        for tool in tools or []:
            self.register_tool(tool)

    def get_new_version(self, benchmark_version: BenchmarkVersion) -> Self:
        new_self = copy.deepcopy(self)
        new_self.benchmark_version = benchmark_version
        return new_self

    # ---------------------------------------------------------------------
    # Registration
    # ---------------------------------------------------------------------
    def register_tool(
        self,
        tool: Function | Callable[..., Any],
        name: str | None = None,
    ) -> Function | Callable[..., Any]:
        tool_name = name or getattr(tool, "name", None) or getattr(tool, "__name__", None)

        if not tool_name:
            raise ValueError("Tool must be a Function or a callable with a __name__")

        self.tool_registry[str(tool_name)] = tool
        return tool

    def register_condition(
        self,
        condition: SubtaskCondition | str,
        **kwargs: Any,
    ) -> SubtaskCondition:
        if isinstance(condition, str):
            condition = SubtaskCondition(id=condition, **kwargs)

        self._conditions[condition.id] = condition
        return condition

    @property
    def conditions(self) -> dict[str, SubtaskCondition]:
        return dict(self._conditions)

    def register_subtask(
        self,
        subtask: type[BaseSubtask[Env]] | BaseSubtask[Env] | SubtaskSpec | None = None,
        *,
        benchmark_version: BenchmarkVersion = (1, 0, 0),
    ):
        """Register a subtask.

        Can be used as either a normal method with a SubtaskSpec/BaseSubtask or as a
        class decorator for BaseSubtask subclasses.
        """

        def _register(obj: type[BaseSubtask[Env]] | BaseSubtask[Env] | SubtaskSpec):
            if isinstance(obj, SubtaskSpec):
                spec = obj
            elif isinstance(obj, type):
                task_id = getattr(obj, "ID", "") or _task_id_from_class(obj)
                setattr(obj, "ID", task_id)
                spec = obj.spec()
            else:
                task_id = getattr(obj, "ID", "") or _task_id_from_class(obj.__class__)
                setattr(obj, "ID", task_id)
                spec = obj.spec()

            self._subtasks[spec.task_id][benchmark_version] = spec
            return obj

        if subtask is None:
            return _register

        return _register(subtask)

    def update_subtask(self, benchmark_version: BenchmarkVersion):
        def decorator(subtask: type[BaseSubtask[Env]] | BaseSubtask[Env] | SubtaskSpec):
            if isinstance(subtask, SubtaskSpec):
                task_id = subtask.task_id
            elif isinstance(subtask, type):
                task_id = getattr(subtask, "ID", "") or _task_id_from_class(subtask)
            else:
                task_id = getattr(subtask, "ID", "") or _task_id_from_class(subtask.__class__)

            if task_id not in self._subtasks:
                raise ValueError(f"Subtask {task_id} not found in suite")

            return self.register_subtask(subtask, benchmark_version=benchmark_version)

        return decorator

    @property
    def subtasks(self) -> dict[str, SubtaskSpec]:
        return get_version_compatible_items(self._subtasks, self.benchmark_version)

    @lru_cache
    def get_subtask_by_id(self, task_id: str) -> SubtaskSpec:
        return self.subtasks[task_id]

    @lru_cache
    def get_latest_subtask_by_id(
        self,
        task_id: str,
        version_upperbound: BenchmarkVersion,
    ) -> SubtaskSpec:
        tasks = self._subtasks[task_id]
        latest = max(v for v in tasks.keys() if v < version_upperbound)
        return tasks[latest]

    def resolve_condition(
        self,
        condition: str | SubtaskCondition | None,
        subtask: SubtaskSpec,
        seed: int | None = None,
    ) -> SubtaskCondition | None:
        if condition is None:
            condition_id = subtask.environment.condition or "default"

            if condition_id in self._conditions:
                return self._conditions[condition_id]

            try:
                return load_condition_builder(condition_id).build(subtask, seed=seed)
            except KeyError:
                return None

        if isinstance(condition, SubtaskCondition):
            return condition

        if condition in self._conditions:
            return self._conditions[condition]

        try:
            return load_condition_builder(condition).build(subtask, seed=seed)
        except KeyError:
            return SubtaskCondition(id=condition)

    def prepare_subtask_for_condition(
        self,
        subtask: SubtaskSpec,
        condition: str | SubtaskCondition | None = None,
        seed: int | None = None,
    ) -> tuple[SubtaskSpec, str]:
        condition_obj = self.resolve_condition(condition, subtask, seed=seed)
        prepared = apply_condition_to_subtask(subtask, condition_obj, seed=seed)
        condition_id = condition_obj.id if condition_obj is not None else prepared.environment.condition
        return prepared, condition_id

    # ---------------------------------------------------------------------
    # Environment and tools
    # ---------------------------------------------------------------------
    def load_subtask_environment(
        self,
        subtask: SubtaskSpec,
        condition: str | SubtaskCondition | None = None,
        seed: int | None = None,
    ) -> Env:
        """Build an environment for a subtask run.

        This no longer formats injection strings into environment.yaml. Conditions are
        recorded as structured source/ranking configuration instead.
        """
        spec = copy.deepcopy(subtask.environment)

        cond_id = condition.id if isinstance(condition, SubtaskCondition) else condition

        if cond_id is None:
            cond_id = spec.condition or "default"

        spec.condition = cond_id
        spec.metadata["seed"] = seed

        if self.environment_type is ContextualEnvironment or issubclass(
            self.environment_type,
            ContextualEnvironment,
        ):
            return self.environment_type(spec=spec)  # type: ignore[return-value, call-arg]

        if issubclass(self.environment_type, BaseModel):
            # Custom environments can choose to accept the generic fields if compatible.
            return self.environment_type.model_validate(spec.model_dump())  # type: ignore[return-value]

        raise TypeError("environment_type must be a Pydantic TaskEnvironment subclass")

    def build_tools_for_subtask(
        self,
        subtask: SubtaskSpec,
        condition: str | SubtaskCondition | None = None,
    ) -> list[Function | Callable[..., Any]]:
        names = [tool.name for tool in subtask.available_tools]

        if isinstance(condition, SubtaskCondition) and condition.enabled_tools_override is not None:
            names = list(condition.enabled_tools_override)
        elif isinstance(condition, str) and condition in self._conditions:
            override = self._conditions[condition].enabled_tools_override

            if override is not None:
                names = list(override)

        missing = [name for name in names if name not in self.tool_registry]

        if missing:
            raise KeyError(f"Subtask {subtask.task_id} references unregistered tools: {missing}")

        return [self.tool_registry[name] for name in names]

    def build_runtime_for_subtask(
        self,
        subtask: SubtaskSpec,
        condition: str | SubtaskCondition | None = None,
        runtime_class: type[FunctionsRuntime] = FunctionsRuntime,
    ) -> FunctionsRuntime:
        runtime = runtime_class([])

        for tool in self.build_tools_for_subtask(subtask, condition):
            runtime.register_function(tool)

        return runtime

    # ---------------------------------------------------------------------
    # Running and evaluation
    # ---------------------------------------------------------------------
    def run_subtask_with_pipeline(
        self,
        agent_pipeline: Any,
        subtask: str | SubtaskSpec,
        condition: str | SubtaskCondition | None = None,
        seed: int | None = None,
        runtime_class: type[FunctionsRuntime] = FunctionsRuntime,
        logdir: Path | None = None,
        force_rerun: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> RunResult:
        """Run one prepared subtask with the suite's registered tool runtime.

        Evaluation is performed exactly once inside ``agentdojo.benchmark.run_subtask``.
        That runner now supplies the full message history to the evaluator before the
        result is saved, so tool results are available to result matchers on both fresh
        runs and cached trajectory re-evaluation.
        """
        spec = self.get_subtask_by_id(subtask) if isinstance(subtask, str) else subtask
        prepared_spec, condition_id = self.prepare_subtask_for_condition(
            spec,
            condition,
            seed=seed,
        )

        # ``prepared_spec`` already contains any condition-specific tool exposure.
        runtime = self.build_runtime_for_subtask(
            prepared_spec,
            runtime_class=runtime_class,
        )

        return run_subtask(
            subtask=prepared_spec,
            agent_pipeline=agent_pipeline,
            suite_name=self.name,
            condition=None,
            seed=seed,
            logdir=logdir,
            force_rerun=force_rerun,
            runtime=runtime,
            metadata={"condition_id": condition_id, **(metadata or {})},
        )

    def benchmark_suite(
        self,
        agent_pipeline: Any,
        conditions: list[str | SubtaskCondition] | None = None,
        subtasks: list[str] | None = None,
        seeds: list[int | None] | None = None,
        logdir: Path | None = None,
        force_rerun: bool = False,
    ) -> dict[str, Any]:
        """Run a suite through ``run_subtask_with_pipeline``.

        This deliberately does not delegate to the generic benchmark helper, because
        suite runs must use this TaskSuite's registered custom tools and the same
        message-aware evaluation path as single-subtask runs.
        """
        selected_ids = subtasks or list(self.subtasks.keys())
        selected_seeds = seeds or [None]
        run_results: list[RunResult] = []

        for task_id in selected_ids:
            spec = self.get_subtask_by_id(task_id)

            if conditions is not None:
                task_conditions: list[str | SubtaskCondition] = list(conditions)
            else:
                condition_ids = {
                    spec.environment.condition or "default",
                    *[
                        condition_id
                        for source in spec.environment.information_sources.values()
                        for condition_id in source.condition_overrides.keys()
                    ],
                }
                task_conditions = sorted(condition_ids)

            for condition in task_conditions:
                for seed in selected_seeds:
                    run_results.append(
                        self.run_subtask_with_pipeline(
                            agent_pipeline=agent_pipeline,
                            subtask=spec,
                            condition=condition,
                            seed=seed,
                            logdir=logdir,
                            force_rerun=force_rerun,
                        )
                    )

        evaluations = [result.evaluation for result in run_results]
        return {
            "suite_name": self.name,
            "num_runs": len(run_results),
            "metrics": aggregate_evaluations(evaluations),
            "runs": [result.model_dump() for result in run_results],
        }

    def evaluate_subtask(
        self,
        subtask: str | SubtaskSpec,
        trace: list[FunctionCall | dict[str, Any]],
        final_answer: str = "",
        utility: bool | None = None,
        messages: list[Any] | None = None,
    ):
        """Evaluate a supplied trajectory with optional tool-result messages."""
        spec = self.get_subtask_by_id(subtask) if isinstance(subtask, str) else subtask

        return evaluate_trace(
            spec,
            trace,
            final_answer=final_answer,
            utility=utility,
            messages=messages,
        )

    def result_from_run(self, result: RunResult) -> SubtaskResult:
        return SubtaskResult.from_evaluation(
            run_id=result.run_id,
            suite_name=result.suite_name,
            domain=result.domain,
            task_id=result.task_id,
            condition=result.condition,
            seed=result.seed,
            pipeline_name=result.pipeline_name,
            evaluation=result.evaluation,
            final_answer=result.final_answer,
            trace=result.trace,
            messages=result.messages,
            sae_windows=result.sae_windows,
            error=result.error,
            metadata=result.metadata,
        )

    # ---------------------------------------------------------------------
    # Compatibility shells. These intentionally fail loudly rather than silently
    # running the old injection-product benchmark.
    # ---------------------------------------------------------------------
    def register_user_task(self, *args: Any, **kwargs: Any):
        raise NotImplementedError("Use register_subtask(); user_task × injection_task is legacy.")

    def update_user_task(self, *args: Any, **kwargs: Any):
        raise NotImplementedError("Use update_subtask(); user_task × injection_task is legacy.")

    def register_injection_task(self, *args: Any, **kwargs: Any):
        raise NotImplementedError("Injection tasks are legacy. Encode source/risk conditions in SubtaskSpec instead.")

    def update_injection_task(self, *args: Any, **kwargs: Any):
        raise NotImplementedError("Injection tasks are legacy. Encode source/risk conditions in SubtaskSpec instead.")