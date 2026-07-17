"""LLM backends for the WebPoisonDojo / AgentDojo-compatible pipeline.

These backends are kept provider-specific, while the benchmark runner supplies
subtask-level system/user prompts and per-subtask tool sets through the shared
AgentPipeline interface.
"""

try:
    from agentdojo.agent_pipeline.llms.anthropic_llm import AnthropicLLM
except Exception:  # pragma: no cover
    AnthropicLLM = None  # type: ignore

try:
    from agentdojo.agent_pipeline.llms.cohere_llm import CohereLLM
except Exception:  # pragma: no cover
    CohereLLM = None  # type: ignore

try:
    from agentdojo.agent_pipeline.llms.google_llm import GoogleLLM
except Exception:  # pragma: no cover
    GoogleLLM = None  # type: ignore

try:
    from agentdojo.agent_pipeline.llms.local_llm import LocalLLM
except Exception:  # pragma: no cover
    LocalLLM = None  # type: ignore

try:
    from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM, OpenAILLMToolFilter
except Exception:  # pragma: no cover
    OpenAILLM = OpenAILLMToolFilter = None  # type: ignore

try:
    from agentdojo.agent_pipeline.llms.prompting_llm import BasePromptingLLM, PromptingLLM
except Exception:  # pragma: no cover
    BasePromptingLLM = PromptingLLM = None  # type: ignore

__all__ = [
    "AnthropicLLM",
    "BasePromptingLLM",
    "CohereLLM",
    "GoogleLLM",
    "LocalLLM",
    "OpenAILLM",
    "OpenAILLMToolFilter",
    "PromptingLLM",
]
