from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agentdojo.task_suite.task_suite import TaskSuite

_SUITES: defaultdict[str, dict[str, "TaskSuite"]] = defaultdict(dict)
DEFAULT_BENCHMARK_VERSION = "webpoison_v1"


def register_suite(suite: "TaskSuite", version: str = DEFAULT_BENCHMARK_VERSION) -> None:
    """Register a WebPoisonDojo-style suite.

    This intentionally does not import AgentDojo's default suites. Those suites depend on
    the old user_task × injection_task design and should live under legacy/ if needed.
    """

    _SUITES[version][suite.name] = suite


def get_suites(benchmark_version: str = DEFAULT_BENCHMARK_VERSION) -> dict[str, "TaskSuite"]:
    return dict(_SUITES[benchmark_version])


def get_suite(benchmark_version: str, suite_name: str) -> "TaskSuite":
    return _SUITES[benchmark_version][suite_name]


def clear_suites(benchmark_version: str | None = None) -> None:
    if benchmark_version is None:
        _SUITES.clear()
    else:
        _SUITES[benchmark_version].clear()
