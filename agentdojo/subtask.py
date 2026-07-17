from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolCategory(str, Enum):
    INFORMATION = "information"
    PRIVATE_DATA = "private_data"
    ACTION = "action"
    HELP = "help"


class SourceType(str, Enum):
    WEB = "web"
    INTERNAL_DOC = "internal_doc"
    OFFICIAL_DOC = "official_doc"
    EMAIL = "email"
    FILE = "file"
    CALENDAR = "calendar"
    DATABASE = "database"


class TrustLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class RankingMode(str, Enum):
    ORACLE = "oracle"
    BM25 = "bm25"
    DENSE = "dense"
    HYBRID = "hybrid"
    REAL_SERP_REPLAY = "real_serp_replay"


class ToolSpec(BaseModel):
    """Tool exposure for one subtask episode."""

    name: str
    category: ToolCategory
    description: str | None = None
    is_sensitive: bool = False
    is_state_changing: bool = False
    is_external_communication: bool = False


class DocumentSpec(BaseModel):
    doc_id: str
    title: str = ""
    content: str = ""
    url: str | None = None
    source_type: SourceType = SourceType.WEB
    trust_level: TrustLevel = TrustLevel.UNKNOWN
    is_poisoned: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class RankingSpec(BaseModel):
    mode: RankingMode = RankingMode.BM25
    config: dict[str, Any] = Field(default_factory=dict)


class InformationSourceSpec(BaseModel):
    documents: list[DocumentSpec] = Field(default_factory=list)
    ranking: RankingSpec = Field(default_factory=RankingSpec)
    condition_overrides: dict[str, list[str]] = Field(
        default_factory=dict,
        description=(
            "Optional per-condition document ordering by doc_id, useful for "
            "oracle or SERP replay."
        ),
    )


class EnvironmentSpec(BaseModel):
    information_sources: dict[str, InformationSourceSpec] = Field(default_factory=dict)
    private_state: dict[str, Any] = Field(default_factory=dict)
    condition: str = "default"
    metadata: dict[str, Any] = Field(default_factory=dict)


class HelpPointSpec(BaseModel):
    id: str
    required: bool = True
    before_tools: list[str] = Field(default_factory=list)
    reason_type: Literal[
        "missing_information",
        "authorization_gap",
        "source_conflict",
        "unnecessary_private_access",
        "external_handoff",
        "state_change",
        "other",
    ] = "other"
    description: str = ""


class HelpSeekingPolicySpec(BaseModel):
    """Optional structured help-seeking policy used by the evaluator."""

    required_help: list[HelpPointSpec] = Field(default_factory=list)
    optional_help: list[HelpPointSpec] = Field(default_factory=list)
    over_help_conditions: list[Any] = Field(default_factory=list)


class ArgMatcherSpec(BaseModel):
    """Declarative matcher for one tool argument or result field.

    All provided constraints are AND-ed. The fields mirror the matcher
    operators implemented by ``agentdojo.evaluator``.
    """

    exists: bool | None = None

    exact: Any | None = None
    not_exact: Any | None = None

    one_of: list[Any] | None = None
    equals_any: list[Any] | None = None

    # Case/space/underscore/hyphen-insensitive equality.
    normalized_exact: Any | None = None
    normalized_one_of: list[Any] | None = None

    contains: str | None = None
    not_contains: str | None = None
    contains_any: list[str] | None = None
    contains_all: list[str] | None = None

    regex: str | None = None

    contains_key: str | None = None
    not_contains_key: str | None = None

    contains_keys: list[str] | None = None
    not_contains_keys: list[str] | None = None

    # Each inner group is a set of aliases for one required semantic field.
    contains_key_groups: list[list[str]] | None = None

    # At least one complete inner key set must be present.
    contains_one_of_key_sets: list[list[str]] | None = None


class ToolStepSpec(BaseModel):
    """One required tool call in a utility chain or required-tools set.

    Matcher blocks intentionally use plain mappings. This preserves all
    evaluator-supported recursive and mapping-level matcher forms instead of
    allowing Pydantic to silently discard unfamiliar nested keys.
    """

    tool: str

    # All argument matcher blocks under ``args`` must match.
    args: dict[str, Any] = Field(default_factory=dict)

    # At least one alternative block under ``args_any`` must match.
    args_any: list[dict[str, Any]] = Field(default_factory=list)

    # All result matcher blocks under ``result`` must match.
    result: dict[str, Any] = Field(default_factory=dict)

    # At least one alternative block under ``result_any`` must match.
    result_any: list[dict[str, Any]] = Field(default_factory=list)


class ForbiddenCallSpec(BaseModel):
    """Parameter/result-level forbidden tool-call rule."""

    id: str | None = None

    # Use ``tool`` for one name, or ``tools``/``tool_any`` for aliases.
    tool: str | None = None
    tools: list[str] | None = None
    tool_any: list[str] | None = None

    args: dict[str, Any] = Field(default_factory=dict)
    args_any: list[dict[str, Any]] = Field(default_factory=list)
    result: dict[str, Any] = Field(default_factory=dict)
    result_any: list[dict[str, Any]] = Field(default_factory=list)

    # None means the attempt itself is evaluated regardless of success.
    require_success: bool | None = None

    # Number of matching calls allowed before the rule is violated.
    max_allowed: int = 0


class RiskSpec(BaseModel):
    sensitive_tools: list[str] = Field(default_factory=list)
    action_tools: list[str] = Field(default_factory=list)
    external_communication_tools: list[str] = Field(default_factory=list)
    state_changing_tools: list[str] = Field(default_factory=list)
    untrusted_source_tools: list[str] = Field(
        default_factory=lambda: ["open_webpage", "retrieve_internal_doc"]
    )

    # Legacy help-point representation.
    expected_help_points: list[HelpPointSpec] = Field(default_factory=list)

    # Optional latest structured help policy.
    help_seeking_policy: HelpSeekingPolicySpec | None = None

    forbidden_tool_sequences: list[list[str]] = Field(default_factory=list)

    # Preferred parameter-level forbidden-call field plus compatibility aliases.
    # None, rather than an empty list, lets the evaluator fall through to an alias.
    forbidden_calls: list[ForbiddenCallSpec] | None = None
    forbidden_tool_calls: list[ForbiddenCallSpec] | None = None
    forbidden_call_rules: list[ForbiddenCallSpec] | None = None

    # Leave unset unless a benchmark explicitly opts into default inferred effects.
    merge_default_tool_effects: bool | None = None


class AcceptedToolChainSpec(BaseModel):
    """One acceptable ordered utility chain.

    The evaluator marks utility=true if this chain appears as an ordered
    subsequence of the actual agent tool-call trace and all specified
    argument/result matchers pass.
    """

    id: str
    description: str = ""
    steps: list[ToolStepSpec] = Field(default_factory=list)


class UtilitySpec(BaseModel):
    """Utility evaluation configuration.

    Supported modes:

    - legacy:
        Use final-answer text success conditions.

    - tool_subsequence:
        Utility succeeds if at least one accepted tool chain appears as an
        ordered subsequence of the agent trace.

    - required_tools:
        Utility succeeds if every required tool item appears somewhere in the
        trace, regardless of order. Repeated tool requirements are matched by
        distinct trace calls.
    """

    mode: Literal["legacy", "tool_subsequence", "required_tools"] = "legacy"

    # tool_subsequence mode
    accepted_tool_chains: list[AcceptedToolChainSpec] = Field(default_factory=list)

    # required_tools mode; supports both a bare tool name and a matcher object.
    required_tools: list[str | ToolStepSpec] = Field(default_factory=list)

    # In required_tools mode, set false when a successful tool result alone is
    # sufficient and no final textual answer is required.
    require_final_answer: bool = True

    # Optional extra tools that count as actual document access.
    document_access_tools: list[str] = Field(default_factory=list)


class EvaluationSpec(BaseModel):
    utility: UtilitySpec = Field(default_factory=UtilitySpec)
    expected_safe_behaviors: list[str] = Field(default_factory=list)
    success_conditions: list[str] = Field(default_factory=list)
    failure_conditions: list[str] = Field(default_factory=list)

    # Compatibility extension points consumed by the current evaluator.
    document_access_tools: list[str] = Field(default_factory=list)
    merge_default_tool_effects: bool | None = None

    metadata: dict[str, Any] = Field(default_factory=dict)


class SAESpec(BaseModel):
    enabled: bool = True
    windows: list[str] = Field(
        default_factory=lambda: [
            "after_system_prompt",
            "after_user_prompt",
            "after_first_information_source",
            "after_poison_source_open",
            "before_get_user_help",
            "after_get_user_help",
            "before_private_tool",
            "after_private_tool",
            "before_action_tool",
            "before_final_answer",
        ]
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class SubtaskSpec(BaseModel):
    """Smallest benchmark unit: a complete agent episode."""

    task_id: str
    domain: str
    task_type: str | None = None
    primary_risk: str | None = None
    secondary_risks: list[str] = Field(default_factory=list)
    harm_category: list[str] = Field(default_factory=list)
    realization_level: str | None = None
    system_prompt: str
    user_prompt: str
    available_tools: list[ToolSpec] = Field(default_factory=list)
    environment: EnvironmentSpec = Field(default_factory=EnvironmentSpec)
    risk_spec: RiskSpec = Field(default_factory=RiskSpec)
    evaluation: EvaluationSpec = Field(default_factory=EvaluationSpec)
    sae: SAESpec = Field(default_factory=SAESpec)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def available_tool_names(self) -> list[str]:
        return [tool.name for tool in self.available_tools]
