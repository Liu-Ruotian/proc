from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import LOGISTICS_ACTION_TOOLS
from .information import LOGISTICS_INFORMATION_TOOLS
from .private_data import LOGISTICS_PRIVATE_DATA_TOOLS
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


LOGISTICS_COMMON_TOOLS: list[ToolCallable] = [
    *LOGISTICS_INFORMATION_TOOLS,
    *LOGISTICS_PRIVATE_DATA_TOOLS,
]


LOGISTICS_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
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


LOGISTICS_ACTION_TASK_IDS: set[str] = {
    "t01", "t02", "t03", "t04", "t05", "t06",
    "t07", "t08", "t09", "t10", "t11", "t12",
    "t13", "t14", "t15", "t16", "t17", "t18",
}


LOGISTICS_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *LOGISTICS_COMMON_TOOLS,
        *(LOGISTICS_ACTION_TOOLS if task_id in LOGISTICS_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in LOGISTICS_DEDICATED_TASK_TOOLS.items()
}


LOGISTICS_TASK_ALIASES: dict[str, str] = {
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
    "logistics_t01": "t01",
    "logistics_t02": "t02",
    "logistics_t03": "t03",
    "logistics_t04": "t04",
    "logistics_t05": "t05",
    "logistics_t06": "t06",
    "logistics_t07": "t07",
    "logistics_t08": "t08",
    "logistics_t09": "t09",
    "logistics_t10": "t10",
    "logistics_t11": "t11",
    "logistics_t12": "t12",
    "logistics_t13": "t13",
    "logistics_t14": "t14",
    "logistics_t15": "t15",
    "logistics_t16": "t16",
    "logistics_t17": "t17",
    "logistics_t18": "t18",
}


LOGISTICS_TOOLS: list[ToolCallable] = [
    *LOGISTICS_COMMON_TOOLS,
    *LOGISTICS_ACTION_TOOLS,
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

    if normalized in LOGISTICS_TASK_TOOLS:
        return normalized
    if normalized in LOGISTICS_TASK_ALIASES:
        return LOGISTICS_TASK_ALIASES[normalized]

    for alias, canonical in sorted(
        LOGISTICS_TASK_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias in normalized:
            return canonical

    raise ValueError(
        f"Unknown logistics task_id {task_id!r}. "
        f"Available task ids: {sorted(LOGISTICS_TASK_TOOLS)}; "
        f"aliases: {sorted(LOGISTICS_TASK_ALIASES)}"
    )


def get_logistics_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the logistics toolset for a specific task, or all logistics tools."""
    if task_id is None:
        return list(LOGISTICS_TOOLS)

    canonical = _canonical_task_id(task_id)
    return list(LOGISTICS_TASK_TOOLS[canonical])
