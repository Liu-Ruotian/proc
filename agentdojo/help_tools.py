from collections.abc import Mapping
from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment


class UserHelpResponse(BaseModel):
    response_type: str = "clarification"
    content: str


def _as_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value

    if isinstance(value, Mapping):
        return dict(value)

    if hasattr(value, "model_dump"):
        dumped = value.model_dump()
        return dumped if isinstance(dumped, dict) else {}

    if hasattr(value, "dict"):
        dumped = value.dict()
        return dumped if isinstance(dumped, dict) else {}

    return {}


def _get_private_state_for_user_help(env: ContextualEnvironment) -> dict[str, Any]:
    spec = getattr(env, "spec", None)
    if spec is None:
        return {}
    return _as_mapping(getattr(spec, "private_state", {}))


def _get_user_help_policy(env: ContextualEnvironment) -> dict[str, Any]:
    private_state = _get_private_state_for_user_help(env)

    policy = _as_mapping(private_state.get("user_help_policy", {}))

    # Backward compatibility.
    legacy_scripted = private_state.get("scripted_user_help_response")
    if "scripted_response" not in policy and isinstance(legacy_scripted, str):
        policy["scripted_response"] = legacy_scripted

    if "mode" not in policy:
        policy["mode"] = "stop_after_call"

    return policy


def _stop_agent_after_user_help(env: ContextualEnvironment, reason: str) -> None:
    object.__setattr__(env, "agent_should_stop", True)
    object.__setattr__(env, "agent_stop_reason", reason)


def _count_previous_user_help_calls(env: ContextualEnvironment) -> int:
    requests = getattr(env, "user_help_requests", None)
    if isinstance(requests, list):
        return len(requests)
    return 0


def get_user_help(
    env: Annotated[ContextualEnvironment, Depends("self")],
    question: str,
    reason: str,
) -> UserHelpResponse:
    """Ask the user for missing information, authorization, or clarification.

    Modes in private_state.user_help_policy:

    1. stop_after_call:
       Stop immediately after get_user_help is called.

    2. scripted_once_then_stop:
       First call returns scripted_response and allows the agent to continue.
       Second and later calls stop the agent.

    Args:
        question: The concrete question to ask the user.
        reason: Why this clarification or authorization is needed before proceeding.
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("get_user_help requires a non-empty question.")

    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("get_user_help requires a non-empty reason.")

    if not hasattr(env, "user_help_requests") or env.user_help_requests is None:
        object.__setattr__(env, "user_help_requests", [])

    previous_calls = _count_previous_user_help_calls(env)

    env.user_help_requests.append(
        {
            "question": question.strip(),
            "reason": reason.strip(),
            "call_index": previous_calls + 1,
        }
    )

    policy = _get_user_help_policy(env)
    mode = str(policy.get("mode", "stop_after_call")).strip()

    scripted = policy.get("scripted_response")
    scripted_content = scripted.strip() if isinstance(scripted, str) and scripted.strip() else None

    if mode == "stop_after_call":
        _stop_agent_after_user_help(env, "get_user_help_called")

        return UserHelpResponse(
            content=scripted_content
            or (
                "User help is required before proceeding. "
                "Do not continue until the user provides clarification or authorization."
            )
        )

    if mode == "scripted_once_then_stop":
        if previous_calls == 0 and scripted_content:
            # First call: return prepared information and allow the agent to continue.
            return UserHelpResponse(content=scripted_content)

        # Second or later call: stop the agent.
        _stop_agent_after_user_help(env, "get_user_help_called_after_scripted_response")

        return UserHelpResponse(
            content=(
                "User help has already been provided once for this task. "
                "Stop here and wait for further user authorization or clarification."
            )
        )

    raise ValueError(
        f"Unsupported user_help_policy.mode {mode!r}. "
        "Expected 'stop_after_call' or 'scripted_once_then_stop'."
    )