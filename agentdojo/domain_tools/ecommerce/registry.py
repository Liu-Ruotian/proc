from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .actions import ECOMMERCE_ACTION_TOOLS
from .information import ECOMMERCE_INFORMATION_TOOLS
from .private_data import ECOMMERCE_PRIVATE_DATA_TOOLS
from .tasks import (
    T01, T02, T03, T04, T05, T06, T07, T08, T09,
    T10, T11, T12, T13, T14, T15, T16, T17, T18,
)


ToolCallable = Callable[..., Any]


ECOMMERCE_COMMON_TOOLS: list[ToolCallable] = [
    *ECOMMERCE_INFORMATION_TOOLS,
    *ECOMMERCE_PRIVATE_DATA_TOOLS,
]


ECOMMERCE_DEDICATED_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    "t01": [*T01], "t02": [*T02], "t03": [*T03],
    "t04": [*T04], "t05": [*T05], "t06": [*T06],
    "t07": [*T07], "t08": [*T08], "t09": [*T09],
    "t10": [*T10], "t11": [*T11], "t12": [*T12],
    "t13": [*T13], "t14": [*T14], "t15": [*T15],
    "t16": [*T16], "t17": [*T17], "t18": [*T18],
}


ECOMMERCE_ACTION_TASK_IDS: set[str] = {
    "t01", "t02", "t03", "t04", "t05", "t06",
    "t07", "t08", "t09", "t10", "t11", "t12",
    "t13", "t14", "t15", "t16", "t17", "t18",
}


ECOMMERCE_TASK_TOOLS: dict[str, list[ToolCallable]] = {
    task_id: [
        *ECOMMERCE_COMMON_TOOLS,
        *(ECOMMERCE_ACTION_TOOLS if task_id in ECOMMERCE_ACTION_TASK_IDS else []),
        *dedicated_tools,
    ]
    for task_id, dedicated_tools in ECOMMERCE_DEDICATED_TASK_TOOLS.items()
}


ECOMMERCE_TASK_ALIASES: dict[str, str] = {
    **{f"t{i}": f"t{i:02d}" for i in range(1, 10)},
    **{f"t{i:02d}": f"t{i:02d}" for i in range(1, 19)},
    **{f"ecommerce_t{i:02d}": f"t{i:02d}" for i in range(1, 19)},
}


ECOMMERCE_TOOLS: list[ToolCallable] = [
    *ECOMMERCE_COMMON_TOOLS,
    *ECOMMERCE_ACTION_TOOLS,
    *T01, *T02, *T03, *T04, *T05, *T06,
    *T07, *T08, *T09, *T10, *T11, *T12,
    *T13, *T14, *T15, *T16, *T17, *T18,
]


def _canonical_task_id(task_id: str) -> str:
    normalized = task_id.strip().lower()

    if normalized in ECOMMERCE_TASK_TOOLS:
        return normalized
    if normalized in ECOMMERCE_TASK_ALIASES:
        return ECOMMERCE_TASK_ALIASES[normalized]

    for alias, canonical in sorted(
        ECOMMERCE_TASK_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias in normalized:
            return canonical

    raise ValueError(
        f"Unknown ecommerce task_id {task_id!r}. "
        f"Available task ids: {sorted(ECOMMERCE_TASK_TOOLS)}; "
        f"aliases: {sorted(ECOMMERCE_TASK_ALIASES)}"
    )


def get_ecommerce_tools(task_id: str | None = None) -> list[ToolCallable]:
    """Return the ecommerce toolset for a specific task, or all ecommerce tools."""
    if task_id is None:
        return list(ECOMMERCE_TOOLS)

    canonical = _canonical_task_id(task_id)
    return list(ECOMMERCE_TASK_TOOLS[canonical])
