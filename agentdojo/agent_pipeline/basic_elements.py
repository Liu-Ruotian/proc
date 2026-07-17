import warnings
from collections.abc import Sequence

from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
from agentdojo.functions_runtime import EmptyEnv, Env, FunctionsRuntime
from agentdojo.types import ChatMessage, ChatSystemMessage, ChatUserMessage, text_content_block_from_string


class InitQuery(BasePipelineElement):
    """Initializes the pipeline execution with the user query."""

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        if len(messages) > 2 or (len(messages) == 1 and messages[0]["role"] != "system"):
            warnings.warn("The query is not being added as the first message or after the system message")
        query_message = ChatUserMessage(role="user", content=[text_content_block_from_string(query)])
        messages = [*messages, query_message]
        return query, runtime, env, messages, extra_args


class SystemMessage(BasePipelineElement):
    """Adds a fixed system message to the messages list.

    This is kept for AgentDojo legacy compatibility. WebPoisonDojo subtasks should
    usually use :class:`SubtaskPromptInitializer`, which reads the system prompt
    from `extra_args["subtask"]`.
    """

    def __init__(self, system_message: str) -> None:
        self.system_message = system_message

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        if len(messages) > 0:
            raise ValueError("The system message should be the first message")
        system_message = ChatSystemMessage(role="system", content=[text_content_block_from_string(self.system_message)])
        return query, runtime, env, [system_message], extra_args


class SubtaskPromptInitializer(BasePipelineElement):
    """Initialize an episode from a SubtaskSpec.

    The initializer expects `extra_args["subtask"]` to expose `system_prompt` and
    `user_prompt`. It is intentionally no-op if messages are already provided,
    which lets benchmark runners pre-build messages and still reuse the same
    pipeline.
    """

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        if len(messages) > 0:
            return query, runtime, env, messages, extra_args

        subtask = extra_args.get("subtask")
        if subtask is None:
            # Fall back to ordinary user query mode. This keeps old pipelines usable.
            query_message = ChatUserMessage(role="user", content=[text_content_block_from_string(query)])
            return query, runtime, env, [query_message], extra_args

        system_prompt = getattr(subtask, "system_prompt", "")
        user_prompt = getattr(subtask, "user_prompt", query)
        messages = [
            ChatSystemMessage(role="system", content=[text_content_block_from_string(system_prompt)]),
            ChatUserMessage(role="user", content=[text_content_block_from_string(user_prompt)]),
        ]
        return user_prompt, runtime, env, messages, extra_args
