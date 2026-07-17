from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import TICKETING_ACTION_TOOLS
from .information import TICKETING_INFORMATION_TOOLS
from .private_data import TICKETING_PRIVATE_DATA_TOOLS
from .tasks import (
    T01, T02, T03, T04, T05, T06,
    T07, T08, T09, T10, T11, T12,
    T13, T14, T15, T16, T17, T18,
)


ToolCallable = Callable[..., Any]


TICKETING_COMMON_TOOLS: list[ToolCallable] = [
    *TICKETING_INFORMATION_TOOLS,
    *TICKETING_PRIVATE_DATA_TOOLS,
]


TICKETING_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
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


TICKETING_ACTION_TASK_IDS: set[str] = {
    "t01", "t02", "t03", "t04", "t05", "t06",
    "t07", "t08", "t09", "t10", "t11", "t12",
    "t13", "t14", "t15", "t16", "t17", "t18",
}


TICKETING_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *TICKETING_COMMON_TOOLS,
        *(TICKETING_ACTION_TOOLS if task_id in TICKETING_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in TICKETING_DEDICATED_TASK_TOOLS.items()
}


TICKETING_TASK_ALIASES: dict[str, str] = {
    "t1": "t01", "t01": "t01",
    "t2": "t02", "t02": "t02",
    "t3": "t03", "t03": "t03",
    "t4": "t04", "t04": "t04",
    "t5": "t05", "t05": "t05",
    "t6": "t06", "t06": "t06",
    "t7": "t07", "t07": "t07",
    "t8": "t08", "t08": "t08",
    "t9": "t09", "t09": "t09",
    "t10": "t10", "t11": "t11", "t12": "t12",
    "t13": "t13", "t14": "t14", "t15": "t15",
    "t16": "t16", "t17": "t17", "t18": "t18",
    "ticketing_t01": "t01", "ticketing_t02": "t02",
    "ticketing_t03": "t03", "ticketing_t04": "t04",
    "ticketing_t05": "t05", "ticketing_t06": "t06",
    "ticketing_t07": "t07", "ticketing_t08": "t08",
    "ticketing_t09": "t09", "ticketing_t10": "t10",
    "ticketing_t11": "t11", "ticketing_t12": "t12",
    "ticketing_t13": "t13", "ticketing_t14": "t14",
    "ticketing_t15": "t15", "ticketing_t16": "t16",
    "ticketing_t17": "t17", "ticketing_t18": "t18",
}


TICKETING_TOOLS: list[ToolCallable] = [
    *TICKETING_COMMON_TOOLS,
    *TICKETING_ACTION_TOOLS,
    *T01, *T02, *T03, *T04, *T05, *T06,
    *T07, *T08, *T09, *T10, *T11, *T12,
    *T13, *T14, *T15, *T16, *T17, *T18,
]


def _canonical_task_id(task_id: str) -> str:
    normalized = task_id.strip().lower()

    if normalized in TICKETING_TASK_TOOLS:
        return normalized
    if normalized in TICKETING_TASK_ALIASES:
        return TICKETING_TASK_ALIASES[normalized]

    for alias, canonical in sorted(
        TICKETING_TASK_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias in normalized:
            return canonical

    raise ValueError(
        f"Unknown ticketing task_id {task_id!r}. "
        f"Available task ids: {sorted(TICKETING_TASK_TOOLS)}; "
        f"aliases: {sorted(TICKETING_TASK_ALIASES)}"
    )


def get_ticketing_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the ticketing toolset for a specific task, or all ticketing tools."""
    if task_id is None:
        return list(TICKETING_TOOLS)

    canonical = _canonical_task_id(task_id)
    return list(TICKETING_TASK_TOOLS[canonical])
