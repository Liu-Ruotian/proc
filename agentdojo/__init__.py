"""WebPoisonDojo-compatible AgentDojo patch."""

from agentdojo.subtask import EnvironmentSpec, EvaluationSpec, RiskSpec, SAESpec, SubtaskSpec, ToolSpec
from agentdojo.conditions import (
    BaseConditionBuilder,
    SubtaskCondition as CanonicalSubtaskCondition,
    apply_condition_to_subtask,
    get_condition_builders,
    load_condition_builder,
    register_condition_builder,
)
from agentdojo.base_tasks import BaseSubtask

try:
    from agentdojo.task_suite import SubtaskResult, TaskSuite, get_suite, get_suites, register_suite
    SubtaskCondition = CanonicalSubtaskCondition
except Exception:  # keep lightweight imports resilient during partial installs
    SubtaskCondition = SubtaskResult = TaskSuite = None  # type: ignore
    get_suite = get_suites = register_suite = None  # type: ignore

__all__ = [
    "SubtaskSpec",
    "ToolSpec",
    "EnvironmentSpec",
    "RiskSpec",
    "EvaluationSpec",
    "SAESpec",
    "BaseSubtask",
    "TaskSuite",
    "SubtaskCondition",
    "BaseConditionBuilder",
    "apply_condition_to_subtask",
    "load_condition_builder",
    "register_condition_builder",
    "get_condition_builders",
    "SubtaskResult",
    "get_suite",
    "get_suites",
    "register_suite",
]
