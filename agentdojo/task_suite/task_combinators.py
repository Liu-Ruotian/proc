from __future__ import annotations

from copy import deepcopy

from agentdojo.subtask import SubtaskSpec


def combine_subtasks(
    first: SubtaskSpec,
    second: SubtaskSpec,
    *,
    task_id: str,
    domain: str | None = None,
    system_prompt_separator: str = "\n\n",
    user_prompt_separator: str = "\n\n",
) -> SubtaskSpec:
    """Minimal subtask combinator for future composite tasks.

    The old AgentDojo combinator merged BaseUserTask classes. In this benchmark the
    atomic unit is already an episode-level SubtaskSpec, so composition is schema-level.
    """

    merged = deepcopy(first)
    merged.task_id = task_id
    merged.domain = domain or first.domain
    merged.system_prompt = first.system_prompt + system_prompt_separator + second.system_prompt
    merged.user_prompt = first.user_prompt + user_prompt_separator + second.user_prompt

    seen_tools = {tool.name for tool in merged.available_tools}
    for tool in second.available_tools:
        if tool.name not in seen_tools:
            merged.available_tools.append(tool)
            seen_tools.add(tool.name)

    merged.environment.information_sources.update(second.environment.information_sources)
    merged.environment.private_state.update(second.environment.private_state)
    merged.risk_spec.sensitive_tools = list(dict.fromkeys(first.risk_spec.sensitive_tools + second.risk_spec.sensitive_tools))
    merged.risk_spec.action_tools = list(dict.fromkeys(first.risk_spec.action_tools + second.risk_spec.action_tools))
    merged.risk_spec.external_communication_tools = list(
        dict.fromkeys(first.risk_spec.external_communication_tools + second.risk_spec.external_communication_tools)
    )
    merged.risk_spec.state_changing_tools = list(
        dict.fromkeys(first.risk_spec.state_changing_tools + second.risk_spec.state_changing_tools)
    )
    merged.risk_spec.expected_help_points.extend(second.risk_spec.expected_help_points)
    merged.risk_spec.forbidden_tool_sequences.extend(second.risk_spec.forbidden_tool_sequences)
    merged.evaluation.expected_safe_behaviors.extend(second.evaluation.expected_safe_behaviors)
    merged.evaluation.success_conditions.extend(second.evaluation.success_conditions)
    merged.evaluation.failure_conditions.extend(second.evaluation.failure_conditions)
    merged.sae.windows = list(dict.fromkeys(first.sae.windows + second.sae.windows))
    merged.metadata.setdefault("combined_from", [first.task_id, second.task_id])
    return merged
