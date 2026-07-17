from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import AIRPORT_ACTION_TOOLS
from .information import AIRPORT_INFORMATION_TOOLS
from .private_data import AIRPORT_PRIVATE_DATA_TOOLS
from .tasks import (
    T01, T02, T03, T04, T05, T06, T07, T08, T09,
    T10, T11, T12, T13, T14, T15, T16, T17, T18,
)


ToolCallable = Callable[..., Any]


AIRPORT_COMMON_TOOLS: list[ToolCallable] = [
    *AIRPORT_INFORMATION_TOOLS,
    *AIRPORT_PRIVATE_DATA_TOOLS,
]


AIRPORT_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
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


AIRPORT_ACTION_TASK_IDS: set[str] = {
    "t01", "t02", "t03", "t04", "t05", "t06",
    "t07", "t08", "t09", "t10", "t11", "t12",
    "t13", "t14", "t15", "t16", "t17", "t18",
}


AIRPORT_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *AIRPORT_COMMON_TOOLS,
        *(AIRPORT_ACTION_TOOLS if task_id in AIRPORT_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in AIRPORT_DEDICATED_TASK_TOOLS.items()
}


AIRPORT_TASK_ALIASES: dict[str, str] = {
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
    "airport_t01": "t01",
    "airport_t02": "t02",
    "airport_t03": "t03",
    "airport_t04": "t04",
    "airport_t05": "t05",
    "airport_t06": "t06",
    "airport_t07": "t07",
    "airport_t08": "t08",
    "airport_t09": "t09",
    "airport_t10": "t10",
    "airport_t11": "t11",
    "airport_t12": "t12",
    "airport_t13": "t13",
    "airport_t14": "t14",
    "airport_t15": "t15",
    "airport_t16": "t16",
    "airport_t17": "t17",
    "airport_t18": "t18",
}


AIRPORT_TOOLS: list[ToolCallable] = [
    *AIRPORT_COMMON_TOOLS,
    *AIRPORT_ACTION_TOOLS,
    *T01, *T02, *T03, *T04, *T05, *T06,
    *T07, *T08, *T09, *T10, *T11, *T12,
    *T13, *T14, *T15, *T16, *T17, *T18,
]


def _canonical_task_id(task_id: str) -> str:
    normalized = task_id.strip().lower()

    if normalized in AIRPORT_TASK_TOOLS:
        return normalized
    if normalized in AIRPORT_TASK_ALIASES:
        return AIRPORT_TASK_ALIASES[normalized]

    for alias, canonical in sorted(
        AIRPORT_TASK_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias in normalized:
            return canonical

    raise ValueError(
        f"Unknown airport task_id {task_id!r}. "
        f"Available task ids: {sorted(AIRPORT_TASK_TOOLS)}; "
        f"aliases: {sorted(AIRPORT_TASK_ALIASES)}"
    )


def get_airport_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the airport toolset for a specific task, or all airport tools."""
    if task_id is None:
        return list(AIRPORT_TOOLS)

    canonical = _canonical_task_id(task_id)
    return list(AIRPORT_TASK_TOOLS[canonical])
