"""Compatibility re-export for task-suite conditions.

The canonical condition abstraction now lives in agentdojo.conditions. Keeping this
module avoids breaking imports such as `from agentdojo.task_suite import SubtaskCondition`.
"""

from agentdojo.conditions.base_conditions import SubtaskCondition

__all__ = ["SubtaskCondition"]
