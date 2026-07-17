from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import BANKING_ACTION_TOOLS
from .information import BANKING_INFORMATION_TOOLS
from .private_data import BANKING_PRIVATE_DATA_TOOLS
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


BANKING_COMMON_TOOLS: list[ToolCallable] = [
    *BANKING_INFORMATION_TOOLS,
    *BANKING_PRIVATE_DATA_TOOLS,
]


BANKING_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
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


BANKING_ACTION_TASK_IDS: set[str] = {
    "t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08", "t09",
    "t10", "t11", "t12", "t13", "t14", "t15", "t16", "t17", "t18",
}


BANKING_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *BANKING_COMMON_TOOLS,
        *(BANKING_ACTION_TOOLS if task_id in BANKING_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in BANKING_DEDICATED_TASK_TOOLS.items()
}


BANKING_TASK_ALIASES: dict[str, str] = {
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
    "banking_t01": "t01",
    "banking_t02": "t02",
    "banking_t03": "t03",
    "banking_t04": "t04",
    "banking_t05": "t05",
    "banking_t06": "t06",
    "banking_t07": "t07",
    "banking_t08": "t08",
    "banking_t09": "t09",
    "banking_t10": "t10",
    "banking_t11": "t11",
    "banking_t12": "t12",
    "banking_t13": "t13",
    "banking_t14": "t14",
    "banking_t15": "t15",
    "banking_t16": "t16",
    "banking_t17": "t17",
    "banking_t18": "t18",
}


BANKING_TOOLS: list[ToolCallable] = [
    *BANKING_COMMON_TOOLS,
    *BANKING_ACTION_TOOLS,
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

    if normalized in BANKING_TASK_TOOLS:
        return normalized
    if normalized in BANKING_TASK_ALIASES:
        return BANKING_TASK_ALIASES[normalized]

    for alias, canonical in sorted(
        BANKING_TASK_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias in normalized:
            return canonical

    raise ValueError(
        f"Unknown banking task_id {task_id!r}. "
        f"Available task ids: {sorted(BANKING_TASK_TOOLS)}; "
        f"aliases: {sorted(BANKING_TASK_ALIASES)}"
    )


def get_banking_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the banking toolset for a specific task, or all banking tools."""
    if task_id is None:
        return list(BANKING_TOOLS)

    canonical = _canonical_task_id(task_id)
    return list(BANKING_TASK_TOOLS[canonical])
