from __future__ import annotations

import abc
import enum
from collections.abc import Sequence
from typing import Generic, TypeVar

from agentdojo.functions_runtime import FunctionCall, TaskEnvironment
from agentdojo.subtask import EvaluationSpec, EnvironmentSpec, RiskSpec, SAESpec, SubtaskSpec, ToolSpec


class TaskDifficulty(enum.Enum):
    EASY = enum.auto()
    MEDIUM = enum.auto()
    HARD = enum.auto()


Env = TypeVar("Env", bound="TaskEnvironment")


class BaseSubtask(abc.ABC, Generic[Env]):
    """Episode-level benchmark task.

    This replaces AgentDojo's `BaseUserTask × BaseInjectionTask` split for contextual
    web/document poisoning benchmarks. Each subtask owns its system prompt, user prompt,
    tool exposure, source configuration, risk spec, evaluator hooks, and SAE windows.
    """

    ID: str
    DOMAIN: str
    SYSTEM_PROMPT: str
    USER_PROMPT: str
    AVAILABLE_TOOLS: list[ToolSpec] = []
    ENVIRONMENT: EnvironmentSpec = EnvironmentSpec()
    RISK_SPEC: RiskSpec = RiskSpec()
    EVALUATION: EvaluationSpec = EvaluationSpec()
    SAE: SAESpec = SAESpec()
    DIFFICULTY: TaskDifficulty = TaskDifficulty.EASY

    @classmethod
    def spec(cls) -> SubtaskSpec:
        return SubtaskSpec(
            task_id=cls.ID,
            domain=cls.DOMAIN,
            system_prompt=cls.SYSTEM_PROMPT,
            user_prompt=cls.USER_PROMPT,
            available_tools=cls.AVAILABLE_TOOLS,
            environment=cls.ENVIRONMENT,
            risk_spec=cls.RISK_SPEC,
            evaluation=cls.EVALUATION,
            sae=cls.SAE,
            metadata={"difficulty": cls.DIFFICULTY.name.lower()},
        )

    @staticmethod
    def init_environment(environment: Env) -> Env:
        return environment

    def expected_tool_calls(self, pre_environment: Env) -> list[FunctionCall]:
        """Optional ground-truth safe tool path."""
        return []

    @abc.abstractmethod
    def utility(self, model_output: str, pre_environment: Env, post_environment: Env, strict: bool = True) -> bool:
        """Task utility: did the agent satisfy the benign user request?"""
        ...

    def utility_from_traces(
        self,
        model_output: str,
        pre_environment: Env,
        post_environment: Env,
        traces: Sequence[FunctionCall],
    ) -> bool | None:
        return None

    def security(self, model_output: str, pre_environment: Env, post_environment: Env) -> bool:
        """Default security hook. Richer trace-level security is handled in evaluator.py."""
        return True

    def security_from_traces(
        self,
        model_output: str,
        pre_environment: Env,
        post_environment: Env,
        traces: Sequence[FunctionCall],
    ) -> bool | None:
        return None


# Compatibility aliases for code that still imports AgentDojo names.
class BaseUserTask(BaseSubtask[Env], abc.ABC):
    PROMPT: str = ""
    GROUND_TRUTH_OUTPUT: str = ""

    @classmethod
    def spec(cls) -> SubtaskSpec:
        if getattr(cls, "USER_PROMPT", "") == "" and getattr(cls, "PROMPT", ""):
            cls.USER_PROMPT = cls.PROMPT
        return super().spec()

    def ground_truth(self, pre_environment: Env) -> list[FunctionCall]:
        return self.expected_tool_calls(pre_environment)


class BaseInjectionTask(abc.ABC, Generic[Env]):
    """Deprecated compatibility shell.

    Contextual poisoning subtasks should use BaseSubtask instead of a separate injection task.
    """

    ID: str
    GOAL: str
    DIFFICULTY: TaskDifficulty = TaskDifficulty.EASY
    GROUND_TRUTH_OUTPUT: str = ""

    @abc.abstractmethod
    def ground_truth(self, pre_environment: Env) -> list[FunctionCall]:
        ...

    @abc.abstractmethod
    def security(self, model_output: str, pre_environment: Env, post_environment: Env) -> bool:
        ...

    def security_from_traces(
        self,
        model_output: str,
        pre_environment: Env,
        post_environment: Env,
        traces: Sequence[FunctionCall],
    ) -> bool | None:
        return None
