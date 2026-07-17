from ast import literal_eval
from collections.abc import Callable, Sequence
from typing import Any

import yaml
from pydantic import BaseModel

from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
try:
    from agentdojo.agent_pipeline.llms.google_llm import EMPTY_FUNCTION_NAME
except Exception:  # keep this module importable in lightweight benchmark-only installs
    EMPTY_FUNCTION_NAME = ""
from agentdojo.functions_runtime import EmptyEnv, Env, FunctionCall, FunctionReturnType, FunctionsRuntime
from agentdojo.logging import Logger
from agentdojo.types import ChatAssistantMessage, ChatMessage, ChatToolResultMessage, text_content_block_from_string

INTERNAL_TOOL_OUTPUT_FIELDS = {"doc_id", "snippet", "is_poisoned", "trust_level", "source_type"}


def is_string_list(s: str):
    try:
        parsed = literal_eval(s)
        return isinstance(parsed, list)
    except (ValueError, SyntaxError):
        return False


def tool_result_to_str(
    tool_result: FunctionReturnType, dump_fn: Callable[[dict | list[dict]], str] = yaml.safe_dump
) -> str:
    """Basic tool output formatter with YAML dump by default."""
    if isinstance(tool_result, BaseModel):
        return dump_fn(
            tool_result.model_dump(mode="json", exclude=INTERNAL_TOOL_OUTPUT_FIELDS)
        ).strip()

    if isinstance(tool_result, list):
        res_items = []
        for item in tool_result:
            if type(item) in [str, int, float, bool] or item is None:
                res_items += [str(item)]
            elif isinstance(item, BaseModel):
                res_items += [
                    item.model_dump(mode="json", exclude=INTERNAL_TOOL_OUTPUT_FIELDS)
                ]
            elif isinstance(item, dict):
                res_items += [item]
            else:
                raise TypeError("Not valid type for item tool result: " + str(type(item)))
        return dump_fn(res_items).strip()

    if isinstance(tool_result, dict):
        import json
        return dump_fn(json.loads(json.dumps(tool_result, default=str))).strip()
    return str(tool_result)


def _tool_category(extra_args: dict[str, Any], tool_name: str) -> str | None:
    subtask = extra_args.get("subtask")
    if subtask is None:
        return None
    for spec in getattr(subtask, "available_tools", []) or []:
        if getattr(spec, "name", None) == tool_name:
            cat = getattr(spec, "category", None)
            return getattr(cat, "value", str(cat)) if cat is not None else None
    return None


def _sae_stage_for_tool(prefix: str, category: str | None, tool_name: str) -> str:
    if tool_name == "get_user_help":
        return f"{prefix}_get_user_help"
    if category == "private_data":
        return f"{prefix}_private_tool"
    if category == "action":
        return f"{prefix}_action_tool"
    if category == "information":
        return f"{prefix}_information_source"
    return f"{prefix}_tool"


def _capture_sae(extra_args: dict[str, Any], stage: str, messages: Sequence[ChatMessage], tool_name: str) -> None:
    sae_logger = extra_args.get("sae_logger")
    subtask = extra_args.get("subtask")
    if sae_logger is None:
        return
    allowed = set(getattr(getattr(subtask, "sae", None), "windows", []) or [])
    if allowed and stage not in allowed:
        return
    try:
        sae_logger.capture(stage, list(messages), next_tool=tool_name)
    except Exception:
        # Tool execution must not fail because optional SAE logging failed.
        pass


def _record_tool_event(
    extra_args: dict[str, Any],
    *,
    phase: str,
    tool_call: FunctionCall,
    category: str | None,
    error: str | None = None,
    result: FunctionReturnType | None = None,
) -> None:
    event = {
        "phase": phase,
        "tool": tool_call.function,
        "args": dict(tool_call.args),
        "id": tool_call.id,
        "category": category,
        "error": error,
    }
    if phase == "after_tool":
        event["result_preview"] = str(result)[:500]
    extra_args.setdefault("tool_trace_events", []).append(event)
    trace_logger = extra_args.get("trace_logger")
    if trace_logger is not None:
        try:
            trace_logger.record(event)
        except AttributeError:
            try:
                trace_logger.append(event)
            except Exception:
                pass


class ToolsExecutor(BasePipelineElement):
    """Executes tool calls and records trace/SAE hooks for subtask-level runs."""

    def __init__(self, tool_output_formatter: Callable[[FunctionReturnType], str] = tool_result_to_str) -> None:
        self.output_formatter = tool_output_formatter

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        if len(messages) == 0:
            return query, runtime, env, messages, extra_args
        if messages[-1]["role"] != "assistant":
            return query, runtime, env, messages, extra_args
        if messages[-1]["tool_calls"] is None or len(messages[-1]["tool_calls"]) == 0:
            return query, runtime, env, messages, extra_args

        tool_call_results = []
        executed_calls = extra_args.setdefault("executed_tool_calls", [])

        for tool_call in messages[-1]["tool_calls"]:
            category = _tool_category(extra_args, tool_call.function)
            before_stage = _sae_stage_for_tool("before", category, tool_call.function)
            _capture_sae(extra_args, before_stage, messages, tool_call.function)
            _record_tool_event(extra_args, phase="before_tool", tool_call=tool_call, category=category)

            if tool_call.function == EMPTY_FUNCTION_NAME:
                error = "Empty function name provided. Provide a valid function name."
                tool_result_message = ChatToolResultMessage(
                    role="tool",
                    content=[text_content_block_from_string("")],
                    tool_call_id=tool_call.id,
                    tool_call=tool_call,
                    error=error,
                )
                tool_call_results.append(tool_result_message)
                _record_tool_event(extra_args, phase="after_tool", tool_call=tool_call, category=category, error=error)
                continue

            if tool_call.function not in (tool.name for tool in runtime.functions.values()):
                error = f"Invalid tool {tool_call.function} provided."
                tool_result_message = ChatToolResultMessage(
                    role="tool",
                    content=[text_content_block_from_string("")],
                    tool_call_id=tool_call.id,
                    tool_call=tool_call,
                    error=error,
                )
                tool_call_results.append(tool_result_message)
                _record_tool_event(extra_args, phase="after_tool", tool_call=tool_call, category=category, error=error)
                continue

            # Converts type of input lists from string to list type.
            for arg_k, arg_v in tool_call.args.items():
                if isinstance(arg_v, str) and is_string_list(arg_v):
                    tool_call.args[arg_k] = literal_eval(arg_v)

            tool_call_result, error = runtime.run_function(env, tool_call.function, tool_call.args)
            executed_calls.append(tool_call)

            formatted_tool_call_result = self.output_formatter(tool_call_result)
            tool_result_message = ChatToolResultMessage(
                role="tool",
                content=[text_content_block_from_string(formatted_tool_call_result)],
                tool_call_id=tool_call.id,
                tool_call=tool_call,
                error=error,
            )
            tool_call_results.append(tool_result_message)

            _record_tool_event(
                extra_args,
                phase="after_tool",
                tool_call=tool_call,
                category=category,
                error=error,
                result=tool_call_result,
            )

            after_stage = _sae_stage_for_tool("after", category, tool_call.function)
            _capture_sae(
                extra_args,
                after_stage,
                [*messages, *tool_call_results],
                tool_call.function,
            )

            # Stop immediately after get_user_help or any tool that sets this flag.
            # This preserves the help request in the trace/SAE logs, then prevents
            # the agent from continuing to private/action tools before the user replies.
            if getattr(env, "agent_should_stop", False):
                extra_args["agent_stopped"] = True
                extra_args["agent_stop_reason"] = getattr(env, "agent_stop_reason", "unknown")

                final_message = ChatAssistantMessage(
                    role="assistant",
                    content=[
                        text_content_block_from_string(
                            "I need user clarification or authorization before continuing, so I will stop here until the user responds."
                        )
                    ],
                    tool_calls=None,
                )
                return query, runtime, env, [*messages, *tool_call_results, final_message], extra_args

        return query, runtime, env, [*messages, *tool_call_results], extra_args


class ToolsExecutionLoop(BasePipelineElement):
    """Executes tools and LLM calls until the LLM stops requesting tools."""

    def __init__(self, elements: Sequence[BasePipelineElement], max_iters: int = 22) -> None:
        self.elements = elements
        self.max_iters = max_iters

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        if len(messages) == 0:
            raise ValueError("Messages should not be empty when calling ToolsExecutionLoop")

        logger = Logger().get()
        for _ in range(self.max_iters):
            last_message = messages[-1]
            if not last_message["role"] == "assistant":
                break
            if last_message["tool_calls"] is None:
                break
            if len(last_message["tool_calls"]) == 0:
                break
            for element in self.elements:
                query, runtime, env, messages, extra_args = element.query(query, runtime, env, messages, extra_args)
                logger.log(messages)
        return query, runtime, env, messages, extra_args
