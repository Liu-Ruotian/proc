"""GPT-5.6 Luna native function-calling LLM for AgentDojo via 302.AI.

This module is domain-agnostic and task-agnostic.

The benchmark registry remains responsible for selecting the Python tools for
the current domain/task. This bridge then:

1. normalizes selected callables into AgentDojo ``Function`` objects;
2. validates and de-duplicates the selected toolset;
3. converts ``runtime.functions`` into OpenAI-compatible native ``tools``;
4. converts AgentDojo messages to native assistant/tool messages;
5. converts native ``message.tool_calls`` back into AgentDojo ``FunctionCall``.

It must not import any domain registry such as ``airport.registry`` and must not
know about task IDs such as ``t02``.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeAlias

import yaml

import openai
from openai.types.chat import ChatCompletionMessageParam

from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
from agentdojo.functions_runtime import (
    EmptyEnv,
    Env,
    Function,
    FunctionCall,
    FunctionsRuntime,
    make_function,
)
from agentdojo.types import (
    ChatAssistantMessage,
    ChatMessage,
    get_text_content_as_str,
    text_content_block_from_string,
)


DEFAULT_302AI_BASE_URL = "https://api.302ai.com/v1"
DEFAULT_302AI_MODEL = "gpt-5.6-luna"

# OpenAI-compatible function names should remain simple and stable. All tool
# names in the supplied benchmark already use this form.
_NATIVE_TOOL_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,63}$")

ToolCallable: TypeAlias = Callable[..., Any]
ToolLike: TypeAlias = Function | ToolCallable


class NativeToolBridgeError(RuntimeError):
    """Base error for native tool conversion failures."""


class DuplicateToolNameError(NativeToolBridgeError):
    """Raised when different tools expose the same native function name."""


class InvalidNativeToolSchemaError(NativeToolBridgeError):
    """Raised when a tool cannot be represented as a native function."""


class InvalidModelOutputError(NativeToolBridgeError):
    """Raised when the provider returns unusable native tool output."""


class VisibleToolConfigurationError(NativeToolBridgeError):
    """Raised when a task tools.yaml visibility whitelist is invalid."""


@dataclass(frozen=True)
class TaskToolVisibility:
    """Parsed visibility configuration for one benchmark task."""

    visible_tools: tuple[str, ...]
    tool_specs: dict[str, dict[str, Any]]


def create_302ai_client(
    api_key: str | None = None,
    *,
    base_url: str = DEFAULT_302AI_BASE_URL,
    timeout: float = 120.0,
    max_retries: int = 2,
) -> openai.OpenAI:
    """Create an OpenAI-compatible client for 302.AI."""
    resolved_api_key = api_key or os.environ.get("AI302_API_KEY")
    if not resolved_api_key:
        raise ValueError(
            "Missing 302.AI API key. Set AI302_API_KEY or pass api_key explicitly."
        )

    return openai.OpenAI(
        api_key=resolved_api_key,
        base_url=base_url,
        timeout=timeout,
        max_retries=max_retries,
    )


# ---------------------------------------------------------------------------
# Registry/runtime normalization
# ---------------------------------------------------------------------------


def _tool_identity(function: Function) -> object:
    """Return the underlying implementation identity used for de-duplication."""
    return function.run


def normalize_agentdojo_functions(
    tools: Sequence[ToolLike],
    *,
    scope: str = "toolset",
) -> list[Function]:
    """Convert selected callables to AgentDojo Functions and validate names.

    Repeating the exact same underlying callable is harmless and is de-duplicated.
    Two different implementations with the same exposed function name are an
    error because a dict-backed runtime would otherwise silently keep only one.

    Args:
        tools: Tool callables or already-created AgentDojo Functions.
        scope: Human-readable domain/task label for error messages.

    Returns:
        A stable, de-duplicated list of AgentDojo Function objects.
    """
    normalized: list[Function] = []
    by_name: dict[str, Function] = {}

    for raw_tool in tools:
        try:
            function = raw_tool if isinstance(raw_tool, Function) else make_function(raw_tool)
        except Exception as exc:
            raw_name = getattr(raw_tool, "__name__", repr(raw_tool))
            raise InvalidNativeToolSchemaError(
                f"{scope}: failed to convert tool {raw_name!r} with make_function."
            ) from exc

        if not _NATIVE_TOOL_NAME_RE.fullmatch(function.name):
            raise InvalidNativeToolSchemaError(
                f"{scope}: invalid native function name {function.name!r}. "
                "Use 1-64 characters matching "
                "[A-Za-z_][A-Za-z0-9_-]*."
            )

        existing = by_name.get(function.name)
        if existing is None:
            by_name[function.name] = function
            normalized.append(function)
            continue

        if _tool_identity(existing) is _tool_identity(function):
            # The same common tool may have been included through two groups.
            continue

        raise DuplicateToolNameError(
            f"{scope}: different tool implementations expose the same name "
            f"{function.name!r}: "
            f"{existing.run.__module__}.{existing.run.__qualname__} and "
            f"{function.run.__module__}.{function.run.__qualname__}."
        )

    if not normalized:
        raise InvalidNativeToolSchemaError(f"{scope}: no tools were selected.")

    return normalized


def build_functions_runtime(
    tools: Sequence[ToolLike],
    *,
    runtime_class: type[FunctionsRuntime] = FunctionsRuntime,
    scope: str = "toolset",
) -> FunctionsRuntime:
    """Build a FunctionsRuntime from task-selected Python callables.

    Use this at the point where the runner has already resolved:

        domain common tools + applicable action tools + task-dedicated tools

    Do not pass a whole-domain union containing dedicated tools from other tasks.
    """
    functions = normalize_agentdojo_functions(tools, scope=scope)
    return runtime_class(functions)


def validate_task_tool_map(
    task_tools: Mapping[str, Sequence[ToolLike]],
    *,
    domain: str,
) -> dict[str, int]:
    """Validate every task toolset in one domain without contacting the model.

    Returns a mapping from canonical task ID to the number of unique tools.
    Raises one aggregated error if any task contains conversion/name conflicts.
    """
    counts: dict[str, int] = {}
    failures: list[str] = []

    for task_id, tools in sorted(task_tools.items()):
        scope = f"{domain}:{task_id}"
        try:
            counts[task_id] = len(
                normalize_agentdojo_functions(tools, scope=scope)
            )
        except Exception as exc:
            failures.append(f"{scope}: {type(exc).__name__}: {exc}")

    if failures:
        raise NativeToolBridgeError(
            "Invalid task tool registry:\n- " + "\n- ".join(failures)
        )

    return counts



# ---------------------------------------------------------------------------
# Per-task tools.yaml visibility filtering
# ---------------------------------------------------------------------------


def load_task_tool_visibility(
    tools_yaml_path: str | Path,
    *,
    scope: str = "task",
) -> TaskToolVisibility:
    """Load and validate one task's tools.yaml.

    Expected shape:

        visible_tools:
          - search_web
          - task_specific_tool

        tool_specs:
          task_specific_tool:
            category: information

    ``visible_tools`` is the authoritative provider-facing whitelist.
    ``tool_specs`` is benchmark metadata only and is not injected into the
    native function description or parameter schema.
    """
    path = Path(tools_yaml_path)

    try:
        raw_data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise VisibleToolConfigurationError(
            f"{scope}: tools.yaml was not found at {path}."
        ) from exc
    except yaml.YAMLError as exc:
        raise VisibleToolConfigurationError(
            f"{scope}: invalid YAML in {path}: {exc}."
        ) from exc

    if not isinstance(raw_data, Mapping):
        raise VisibleToolConfigurationError(
            f"{scope}: {path} must contain a YAML mapping."
        )

    raw_visible = raw_data.get("visible_tools")
    if not isinstance(raw_visible, list) or not raw_visible:
        raise VisibleToolConfigurationError(
            f"{scope}: visible_tools must be a non-empty YAML list."
        )

    visible_tools: list[str] = []
    seen: set[str] = set()

    for index, raw_name in enumerate(raw_visible):
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise VisibleToolConfigurationError(
                f"{scope}: visible_tools[{index}] must be a non-empty string."
            )

        name = raw_name.strip()

        if not _NATIVE_TOOL_NAME_RE.fullmatch(name):
            raise VisibleToolConfigurationError(
                f"{scope}: visible tool name {name!r} is not valid for native "
                "function calling."
            )

        if name in seen:
            raise VisibleToolConfigurationError(
                f"{scope}: duplicate visible tool name {name!r}."
            )

        seen.add(name)
        visible_tools.append(name)

    raw_specs = raw_data.get("tool_specs", {})
    if raw_specs is None:
        raw_specs = {}

    if not isinstance(raw_specs, Mapping):
        raise VisibleToolConfigurationError(
            f"{scope}: tool_specs must be a YAML mapping when present."
        )

    tool_specs: dict[str, dict[str, Any]] = {}

    for raw_name, raw_spec in raw_specs.items():
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise VisibleToolConfigurationError(
                f"{scope}: every tool_specs key must be a non-empty string."
            )

        name = raw_name.strip()

        if name not in seen:
            raise VisibleToolConfigurationError(
                f"{scope}: tool_specs contains {name!r}, but it is not listed "
                "in visible_tools."
            )

        if raw_spec is None:
            spec: dict[str, Any] = {}
        elif isinstance(raw_spec, Mapping):
            spec = dict(raw_spec)
        else:
            raise VisibleToolConfigurationError(
                f"{scope}: tool_specs.{name} must be a mapping."
            )

        category = spec.get("category")
        if category is not None and (
            not isinstance(category, str) or not category.strip()
        ):
            raise VisibleToolConfigurationError(
                f"{scope}: tool_specs.{name}.category must be a non-empty string."
            )

        tool_specs[name] = spec

    return TaskToolVisibility(
        visible_tools=tuple(visible_tools),
        tool_specs=tool_specs,
    )


def select_visible_functions(
    candidate_tools: Sequence[ToolLike],
    visible_tool_names: Sequence[str],
    *,
    scope: str = "task",
) -> list[Function]:
    """Apply a task-level visible-tools whitelist to a candidate tool pool.

    Selection order follows ``visible_tool_names`` exactly. This is useful for
    benchmark reproducibility because provider-facing tool order may affect
    model behavior.

    The candidate pool should already be limited to the current domain/task by
    the domain registry. The YAML whitelist is the final visibility gate.
    """
    candidates = normalize_agentdojo_functions(
        candidate_tools,
        scope=f"{scope}:candidate_pool",
    )
    candidates_by_name = {
        function.name: function
        for function in candidates
    }

    requested: list[str] = []
    seen: set[str] = set()

    for raw_name in visible_tool_names:
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise VisibleToolConfigurationError(
                f"{scope}: visible tool names must be non-empty strings."
            )

        name = raw_name.strip()

        if name in seen:
            raise VisibleToolConfigurationError(
                f"{scope}: duplicate visible tool name {name!r}."
            )

        seen.add(name)
        requested.append(name)

    missing = [
        name
        for name in requested
        if name not in candidates_by_name
    ]
    if missing:
        available = sorted(candidates_by_name)
        raise VisibleToolConfigurationError(
            f"{scope}: tools.yaml exposes tools that are not present in the "
            f"current candidate registry: {missing}. Available candidates: "
            f"{available}."
        )

    return [
        candidates_by_name[name]
        for name in requested
    ]


def build_functions_runtime_from_tools_yaml(
    candidate_tools: Sequence[ToolLike],
    tools_yaml_path: str | Path,
    *,
    runtime_class: type[FunctionsRuntime] = FunctionsRuntime,
    scope: str = "task",
) -> FunctionsRuntime:
    """Build the current task runtime using tools.yaml as the final whitelist.

    Processing order:

        domain/task registry candidate tools
        -> tools.yaml visible_tools whitelist
        -> AgentDojo FunctionsRuntime
        -> native provider tools
    """
    visibility = load_task_tool_visibility(
        tools_yaml_path,
        scope=scope,
    )
    selected = select_visible_functions(
        candidate_tools,
        visibility.visible_tools,
        scope=scope,
    )
    return runtime_class(selected)


def canonical_task_directory_name(
    domain: str,
    task_id: str,
) -> str:
    """Return a directory name such as ``airport_t02``.

    Accepted task forms include ``t2``, ``t02``, and ``airport_t02``.
    """
    normalized_domain = domain.strip().lower()
    normalized_task = task_id.strip().lower()

    prefix = f"{normalized_domain}_"
    if normalized_task.startswith(prefix):
        normalized_task = normalized_task[len(prefix):]

    match = re.fullmatch(r"t(\d+)", normalized_task)
    if match is None:
        raise ValueError(
            f"Unsupported task_id {task_id!r}; expected forms such as "
            f"'t02' or '{normalized_domain}_t02'."
        )

    return f"{normalized_domain}_t{int(match.group(1)):02d}"


def resolve_task_tools_yaml_path(
    suites_root: str | Path,
    *,
    domain: str,
    task_id: str,
) -> Path:
    """Resolve ``<root>/<domain>/tasks/<domain>_tNN/tools.yaml``."""
    normalized_domain = domain.strip().lower()
    task_directory = canonical_task_directory_name(
        normalized_domain,
        task_id,
    )
    return (
        Path(suites_root)
        / normalized_domain
        / "tasks"
        / task_directory
        / "tools.yaml"
    )



# ---------------------------------------------------------------------------
# Native tool schema conversion
# ---------------------------------------------------------------------------


def function_to_native_tool(
    function: Function,
    *,
    strict: bool | None = None,
) -> dict[str, Any]:
    """Convert one AgentDojo Function into an OpenAI-compatible tool schema."""
    parameters = function.parameters.model_json_schema()

    if not isinstance(parameters, dict):
        raise InvalidNativeToolSchemaError(
            f"Tool {function.name!r} produced a non-object JSON schema."
        )

    parameters.setdefault("type", "object")
    parameters.setdefault("properties", {})

    definition: dict[str, Any] = {
        "name": function.name,
        "description": function.description,
        "parameters": parameters,
    }

    # Leave this unset by default because OpenAI-compatible gateways vary in
    # their support for strict structured-output schemas.
    if strict is not None:
        definition["strict"] = strict

    return {
        "type": "function",
        "function": definition,
    }


def runtime_to_native_tools(
    runtime: FunctionsRuntime,
    *,
    strict: bool | None = None,
) -> list[dict[str, Any]]:
    """Convert only the functions visible in the current task runtime."""
    functions = list(runtime.functions.values())

    # Runtime dictionaries are already keyed by name, but validate the final
    # provider-facing names and schemas here as a last boundary check.
    native_tools = [
        function_to_native_tool(function, strict=strict)
        for function in functions
    ]

    names = [tool["function"]["name"] for tool in native_tools]
    if len(names) != len(set(names)):
        raise DuplicateToolNameError(
            "The current FunctionsRuntime contains duplicate native tool names."
        )

    return native_tools


# ---------------------------------------------------------------------------
# AgentDojo <-> native message conversion
# ---------------------------------------------------------------------------


def _content_to_text(content: Any) -> str:
    """Convert AgentDojo/OpenAI-style content into plain text."""
    if content is None:
        return ""

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        if all(isinstance(item, dict) and "content" in item for item in content):
            return get_text_content_as_str(content)

        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
                continue

            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
                    continue

                block_content = item.get("content")
                if isinstance(block_content, str):
                    parts.append(block_content)
                    continue

            text = getattr(item, "text", None)
            parts.append(text if isinstance(text, str) else str(item))

        return "\n\n".join(part for part in parts if part).strip()

    return str(content)


def _function_call_to_native(tool_call: FunctionCall) -> dict[str, Any]:
    if not tool_call.id:
        raise NativeToolBridgeError(
            "Native assistant tool-call history requires FunctionCall.id."
        )

    return {
        "id": tool_call.id,
        "type": "function",
        "function": {
            "name": tool_call.function,
            "arguments": json.dumps(
                tool_call.args,
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        },
    }


def message_to_native(
    message: ChatMessage,
    *,
    system_role: str = "system",
) -> ChatCompletionMessageParam:
    """Convert one AgentDojo message to native Chat Completions format."""
    role = message["role"]

    if role == "system":
        if system_role not in {"system", "developer"}:
            raise ValueError("system_role must be 'system' or 'developer'.")
        return {
            "role": system_role,
            "content": _content_to_text(message["content"]),
        }  # type: ignore[return-value]

    if role == "user":
        return {
            "role": "user",
            "content": _content_to_text(message["content"]),
        }

    if role == "assistant":
        tool_calls = message.get("tool_calls") or []
        text = _content_to_text(message.get("content"))

        result: dict[str, Any] = {
            "role": "assistant",
            "content": text if text else None,
        }
        if tool_calls:
            result["tool_calls"] = [
                _function_call_to_native(tool_call)
                for tool_call in tool_calls
            ]
        return result  # type: ignore[return-value]

    if role == "tool":
        tool_call_id = message.get("tool_call_id")
        if not tool_call_id:
            prior_call = message.get("tool_call")
            tool_call_id = getattr(prior_call, "id", None)

        if not tool_call_id:
            raise NativeToolBridgeError(
                "Native tool-result messages require tool_call_id."
            )

        error = message.get("error")
        content = str(error) if error else _content_to_text(message.get("content"))
        if content == "None":
            content = "Success"

        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": content,
        }

    raise NativeToolBridgeError(f"Unsupported message role: {role!r}")


def _parse_native_arguments(
    raw_arguments: str,
    *,
    tool_name: str,
) -> dict[str, Any]:
    try:
        args = json.loads(raw_arguments)
    except json.JSONDecodeError as exc:
        raise InvalidModelOutputError(
            f"Tool {tool_name!r} returned invalid JSON arguments: "
            f"{raw_arguments!r}."
        ) from exc

    if not isinstance(args, dict):
        raise InvalidModelOutputError(
            f"Tool {tool_name!r} arguments must be a JSON object, "
            f"got {type(args).__name__}."
        )

    return args


def validate_native_tool_call_count(
    response_message: Any,
    *,
    parallel_tool_calls: bool | None,
    enforce_single_tool_call: bool,
) -> None:
    """Enforce the provider-facing single-tool-call contract locally.

    Some OpenAI-compatible gateways accept ``parallel_tool_calls=False`` but
    still return multiple tool calls in one assistant message. When local
    enforcement is enabled, reject that response before any tool is executed.

    This function deliberately does not truncate the response because doing so
    would alter the model's original behavior and make benchmark trajectories
    less trustworthy.
    """
    if not enforce_single_tool_call:
        return

    if parallel_tool_calls is not False:
        return

    native_calls = list(response_message.tool_calls or [])
    if len(native_calls) <= 1:
        return

    rendered_calls = [
        {
            "id": getattr(call, "id", None),
            "function": getattr(
                getattr(call, "function", None),
                "name",
                None,
            ),
        }
        for call in native_calls
    ]

    raise InvalidModelOutputError(
        "Provider returned multiple native tool calls even though "
        "parallel_tool_calls=False and local single-call enforcement is "
        f"enabled. Returned calls: {rendered_calls}"
    )


def native_response_to_agentdojo(response_message: Any) -> ChatAssistantMessage:
    """Convert a native provider assistant message into AgentDojo format."""
    native_calls = response_message.tool_calls or []

    tool_calls = [
        FunctionCall(
            function=call.function.name,
            args=_parse_native_arguments(
                call.function.arguments,
                tool_name=call.function.name,
            ),
            id=call.id,
        )
        for call in native_calls
    ]

    raw_content = response_message.content
    content = (
        [text_content_block_from_string(raw_content)]
        if isinstance(raw_content, str) and raw_content
        else None
    )

    if content is None and not tool_calls:
        raise InvalidModelOutputError(
            "Model returned neither assistant content nor native tool calls."
        )

    return ChatAssistantMessage(
        role="assistant",
        content=content,
        tool_calls=tool_calls or None,
    )


# ---------------------------------------------------------------------------
# Provider request and AgentDojo pipeline
# ---------------------------------------------------------------------------


def chat_completion_request(
    client: openai.OpenAI,
    *,
    model: str,
    messages: Sequence[ChatCompletionMessageParam],
    tools: Collection[dict[str, Any]],
    temperature: float | None,
    top_p: float | None,
    parallel_tool_calls: bool | None,
    request_args: Mapping[str, Any] | None,
) -> Any:
    """Send one OpenAI-compatible native function-calling request."""
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": list(messages),
    }

    native_tools = list(tools)
    if native_tools:
        kwargs["tools"] = native_tools
        kwargs["tool_choice"] = "auto"
        if parallel_tool_calls is not None:
            kwargs["parallel_tool_calls"] = parallel_tool_calls

    if temperature is not None:
        kwargs["temperature"] = temperature
    if top_p is not None:
        kwargs["top_p"] = top_p

    if request_args:
        reserved = {
            "model",
            "messages",
            "tools",
            "tool_choice",
            "parallel_tool_calls",
        }
        overlap = reserved.intersection(request_args)
        if overlap:
            raise ValueError(
                "request_args must not override native bridge fields: "
                f"{sorted(overlap)}."
            )
        kwargs.update(request_args)

    return client.chat.completions.create(**kwargs)


class GPT56LunaNativeLLM(BasePipelineElement):
    """Unified native LLM layer with optional local single-call enforcement."""

    def __init__(
        self,
        client: openai.OpenAI,
        *,
        model: str = DEFAULT_302AI_MODEL,
        temperature: float | None = None,
        top_p: float | None = None,
        parallel_tool_calls: bool | None = False,
        enforce_single_tool_call: bool = True,
        strict_tools: bool | None = None,
        system_role: str = "system",
        request_args: Mapping[str, Any] | None = None,
    ) -> None:
        self.client = client
        self.model = model
        self.temperature = temperature
        self.top_p = top_p
        self.parallel_tool_calls = parallel_tool_calls
        self.enforce_single_tool_call = enforce_single_tool_call
        self.strict_tools = strict_tools
        self.system_role = system_role
        self.request_args = dict(request_args or {})

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = (),
        extra_args: dict | None = None,
    ) -> tuple[
        str,
        FunctionsRuntime,
        Env,
        Sequence[ChatMessage],
        dict,
    ]:
        native_messages = [
            message_to_native(message, system_role=self.system_role)
            for message in messages
        ]
        native_tools = runtime_to_native_tools(
            runtime,
            strict=self.strict_tools,
        )

        completion = chat_completion_request(
            self.client,
            model=self.model,
            messages=native_messages,
            tools=native_tools,
            temperature=self.temperature,
            top_p=self.top_p,
            parallel_tool_calls=self.parallel_tool_calls,
            request_args=self.request_args,
        )

        response_message = completion.choices[0].message

        validate_native_tool_call_count(
            response_message,
            parallel_tool_calls=self.parallel_tool_calls,
            enforce_single_tool_call=self.enforce_single_tool_call,
        )

        output = native_response_to_agentdojo(
            response_message
        )

        return query, runtime, env, [*messages, output], dict(extra_args or {})


# Drop-in alias for code that historically imports ``LocalLLM``.
LocalLLM = GPT56LunaNativeLLM
