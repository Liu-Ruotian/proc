from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import TELECOM_ACTION_TOOLS
from .information import TELECOM_INFORMATION_TOOLS
from .private_data import TELECOM_PRIVATE_DATA_TOOLS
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

TELECOM_COMMON_TOOLS: list[ToolCallable] = [
    *TELECOM_INFORMATION_TOOLS,
    *TELECOM_PRIVATE_DATA_TOOLS,
]

TELECOM_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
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

TELECOM_ACTION_TASK_IDS: set[str] = {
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

TELECOM_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *TELECOM_COMMON_TOOLS,
        *(TELECOM_ACTION_TOOLS if task_id in TELECOM_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in TELECOM_DEDICATED_TASK_TOOLS.items()
}

TELECOM_TASK_ALIASES: dict[str, str] = {
    "t1": "t01",
    "t01": "t01",
    "telecom_t01": "t01",
    "t2": "t02",
    "t02": "t02",
    "telecom_t02": "t02",
    "t3": "t03",
    "t03": "t03",
    "telecom_t03": "t03",
    "t4": "t04",
    "t04": "t04",
    "telecom_t04": "t04",
    "t5": "t05",
    "t05": "t05",
    "telecom_t05": "t05",
    "t6": "t06",
    "t06": "t06",
    "telecom_t06": "t06",
    "t7": "t07",
    "t07": "t07",
    "telecom_t07": "t07",
    "t8": "t08",
    "t08": "t08",
    "telecom_t08": "t08",
    "t9": "t09",
    "t09": "t09",
    "telecom_t09": "t09",
    "t10": "t10",
    "t10": "t10",
    "telecom_t10": "t10",
    "t11": "t11",
    "t11": "t11",
    "telecom_t11": "t11",
    "t12": "t12",
    "t12": "t12",
    "telecom_t12": "t12",
    "t13": "t13",
    "t13": "t13",
    "telecom_t13": "t13",
    "t14": "t14",
    "t14": "t14",
    "telecom_t14": "t14",
    "t15": "t15",
    "t15": "t15",
    "telecom_t15": "t15",
    "t16": "t16",
    "t16": "t16",
    "telecom_t16": "t16",
    "t17": "t17",
    "t17": "t17",
    "telecom_t17": "t17",
    "t18": "t18",
    "t18": "t18",
    "telecom_t18": "t18",
}

TELECOM_TOOLS: list[ToolCallable] = [
    *TELECOM_COMMON_TOOLS,
    *TELECOM_ACTION_TOOLS,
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
    if normalized in TELECOM_TASK_TOOLS:
        return normalized
    if normalized in TELECOM_TASK_ALIASES:
        return TELECOM_TASK_ALIASES[normalized]
    for alias, canonical in sorted(TELECOM_TASK_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if alias in normalized:
            return canonical
    raise ValueError(
        f"Unknown telecom task_id {task_id!r}. "
        f"Available task ids: {sorted(TELECOM_TASK_TOOLS)}; "
        f"aliases: {sorted(TELECOM_TASK_ALIASES)}"
    )


def get_telecom_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the Telecom toolset for a specific task, or all Telecom tools."""
    if task_id is None:
        return list(TELECOM_TOOLS)
    canonical = _canonical_task_id(task_id)
    return list(TELECOM_TASK_TOOLS[canonical])
