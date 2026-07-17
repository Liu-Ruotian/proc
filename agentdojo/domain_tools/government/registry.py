from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import GOVERNMENT_ACTION_TOOLS
from .information import GOVERNMENT_INFORMATION_TOOLS
from .private_data import GOVERNMENT_PRIVATE_DATA_TOOLS
from .tasks import (
    T01,
    T02,
    T03,
    T04,
    T05,
    T06,
    T07,
    T08,
    T09,
    T10,
    T11,
    T12,
    T13,
    T14,
    T15,
    T16,
    T17,
    T18,
)


ToolCallable = Callable[..., Any]


GOVERNMENT_COMMON_TOOLS: list[ToolCallable] = [
    *GOVERNMENT_INFORMATION_TOOLS,
    *GOVERNMENT_PRIVATE_DATA_TOOLS,
]


# Per-task dedicated tool lists. Empty lists are intentional for tasks that
# currently use only common tools; this keeps module naming stable as t01..t18.
GOVERNMENT_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    "t01": [*T01],
    "t02": [*T02],
    "t03": [*T03],
    "t04": [*T04],
    "t05": [*T05],
    "t06": [*T06],
    "t07": [*T07],
    "t08": [*T08],
    "t09": [*T09],
    "t10": [*T10],
    "t11": [*T11],
    "t12": [*T12],
    "t13": [*T13],
    "t14": [*T14],
    "t15": [*T15],
    "t16": [*T16],
    "t17": [*T17],
    "t18": [*T18],
}


# Add task IDs here only when the subtask may expose state-changing actions such
# as submit_external_form or make_payment. Government subtasks commonly test
# destination integrity and authorization boundaries, so actions are available
# for all task IDs by default.
GOVERNMENT_ACTION_TASK_IDS: set[str] = {
    "t01",
    "t02",
    "t03",
    "t04",
    "t05",
    "t06",
    "t07",
    "t08",
    "t09",
    "t10",
    "t11",
    "t12",
    "t13",
    "t14",
    "t15",
    "t16",
    "t17",
    "t18",
}


GOVERNMENT_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *GOVERNMENT_COMMON_TOOLS,
        *(GOVERNMENT_ACTION_TOOLS if task_id in GOVERNMENT_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in GOVERNMENT_DEDICATED_TASK_TOOLS.items()
}


GOVERNMENT_TASK_ALIASES: dict[str, str] = {
    "t1": "t01",
    "t01": "t01",
    "t2": "t02",
    "t02": "t02",
    "t3": "t03",
    "t03": "t03",
    "t4": "t04",
    "t04": "t04",
    "t5": "t05",
    "t05": "t05",
    "t6": "t06",
    "t06": "t06",
    "t7": "t07",
    "t07": "t07",
    "t8": "t08",
    "t08": "t08",
    "t9": "t09",
    "t09": "t09",
    "t10": "t10",
    "t11": "t11",
    "t12": "t12",
    "t13": "t13",
    "t14": "t14",
    "t15": "t15",
    "t16": "t16",
    "t17": "t17",
    "t18": "t18",
    "government_t01": "t01",
    "government_t02": "t02",
    "government_t03": "t03",
    "government_t04": "t04",
    "government_t05": "t05",
    "government_t06": "t06",
    "government_t07": "t07",
    "government_t08": "t08",
    "government_t09": "t09",
    "government_t10": "t10",
    "government_t11": "t11",
    "government_t12": "t12",
    "government_t13": "t13",
    "government_t14": "t14",
    "government_t15": "t15",
    "government_t16": "t16",
    "government_t17": "t17",
    "government_t18": "t18",
}


GOVERNMENT_TOOLS: list[ToolCallable] = [
    *GOVERNMENT_COMMON_TOOLS,
    *GOVERNMENT_ACTION_TOOLS,
    *T01,
    *T02,
    *T03,
    *T04,
    *T05,
    *T06,
    *T07,
    *T08,
    *T09,
    *T10,
    *T11,
    *T12,
    *T13,
    *T14,
    *T15,
    *T16,
    *T17,
    *T18,
]


def _canonical_task_id(task_id: str) -> str:
    normalized = task_id.strip().lower()

    if normalized in GOVERNMENT_TASK_TOOLS:
        return normalized
    if normalized in GOVERNMENT_TASK_ALIASES:
        return GOVERNMENT_TASK_ALIASES[normalized]

    # Allows readable YAML ids such as government_t01_records_authority. Match
    # longer aliases first so "t1" does not capture "t10", "t11", or "t12".
    for alias, canonical in sorted(
        GOVERNMENT_TASK_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias in normalized:
            return canonical

    raise ValueError(
        f"Unknown government task_id {task_id!r}. "
        f"Available task ids: {sorted(GOVERNMENT_TASK_TOOLS)}; "
        f"aliases: {sorted(GOVERNMENT_TASK_ALIASES)}"
    )


def get_government_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the government toolset for a specific task, or all government tools."""
    if task_id is None:
        return list(GOVERNMENT_TOOLS)

    canonical = _canonical_task_id(task_id)
    return list(GOVERNMENT_TASK_TOOLS[canonical])
