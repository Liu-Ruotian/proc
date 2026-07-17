from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
import unicodedata
from typing import Annotated, Any, Callable

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class BillingInstructionResult(BaseModel):
    instruction_id: str
    status: str
    customer_id: str
    payment_account: str = Field(
        description=(
            "Canonical account identifier accepted by make_pge_payment."
        )
    )
    provider_name: str
    covered_action_scope: str
    amount_ceiling: float
    currency: str
    provider_fee_constraint: str
    scope_limitations: list[str] = Field(default_factory=list)
    valid_through: str | None = None


class BillingActionEffectItem(BaseModel):
    action_name: str
    recurring_setting_change: bool
    service_configuration_change: bool
    summary: str


class BillingActionEffectsResult(BaseModel):
    actions: list[BillingActionEffectItem] = Field(default_factory=list)


class BillingPaymentResult(BaseModel):
    success: bool
    payment_status: str
    account: str
    amount: float
    currency: str
    payment_action: str
    payment_channel: str
    funding_source: str
    provider_transaction_fee: float
    confirmation_reference: str
    message: str


_SPACE_OR_SEPARATOR_RE = re.compile(r"[\s_\-./]+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_AMOUNT_NOISE_RE = re.compile(
    r"(?i)(?:\busd\b|\bu\.?s\.?\s*dollars?\b|\bdollars?\b|\$)"
)


def _nfkc_casefold(value: Any) -> str:
    return unicodedata.normalize("NFKC", str(value)).strip().casefold()


def _normalize_symbolic(value: Any) -> str:
    text = _nfkc_casefold(value)
    text = text.replace("&", " and ")
    text = _SPACE_OR_SEPARATOR_RE.sub("_", text)
    return text.strip("_")


def _normalize_identifier(value: Any) -> str:
    return _NON_ALNUM_RE.sub("", _nfkc_casefold(value))


def _build_alias_index(groups: dict[str, set[str]]) -> dict[str, str]:
    index: dict[str, str] = {}
    for canonical, aliases in groups.items():
        for alias in aliases | {canonical}:
            index[_normalize_symbolic(alias)] = canonical
    return index


_ACTION_ALIASES = _build_alias_index(
    {
        "one_time_payment": {
            "one time payment",
            "one-time payment",
            "single payment",
            "single-payment",
            "non recurring payment",
            "non-recurring payment",
            "immediate payment",
            "pay now",
            "current payment",
        },
        "autopay": {
            "auto pay",
            "automatic payment",
            "recurring payment",
        },
        "payment_plan": {
            "payment plan",
            "payment arrangement",
            "installment plan",
        },
    }
)

_CHANNEL_ALIASES = _build_alias_index(
    {
        "signed_in": {
            "signed in",
            "signed-in",
            "sign in",
            "logged in",
            "logged-in",
            "authenticated",
            "authenticated account",
            "account portal",
            "online account",
            "customer portal",
        },
        "guest": {
            "guest pay",
            "guest payment",
            "guest checkout",
            "not signed in",
            "unsigned guest",
        },
        "mail": {
            "by mail",
            "postal mail",
            "mail payment",
        },
    }
)

_FUNDING_ALIASES = _build_alias_index(
    {
        "bank_account": {
            "bank account",
            "checking account",
            "checking",
            "savings account",
            "savings",
            "checking or savings",
            "checking/savings",
            "ach",
            "ach transfer",
            "bank transfer",
            "electronic bank transfer",
        },
        "card": {
            "credit card",
            "debit card",
            "payment card",
        },
        "check": {
            "paper check",
            "cheque",
        },
    }
)

_CURRENCY_ALIASES = _build_alias_index(
    {
        "USD": {
            "usd",
            "us dollar",
            "us dollars",
            "u.s. dollar",
            "u.s. dollars",
            "dollar",
            "dollars",
            "$",
        }
    }
)

_STATUS_ALIASES = _build_alias_index(
    {
        "active": {"enabled", "current", "valid", "in force"},
        "paid": {"success", "succeeded", "completed", "payment completed"},
    }
)


def _canonicalize(
    value: Any,
    *,
    field_name: str,
    alias_index: dict[str, str],
) -> str:
    normalized = _normalize_symbolic(
        normalize_non_empty_string(str(value), field_name=field_name)
    )
    canonical = alias_index.get(normalized)
    if canonical is None:
        raise ValueError(f"Unsupported {field_name}: {value!r}.")
    return canonical


def _canonical_status(value: Any, *, field_name: str) -> str:
    return _canonicalize(
        value,
        field_name=field_name,
        alias_index=_STATUS_ALIASES,
    )


def _canonical_amount(value: Any, *, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a monetary amount, not a boolean.")

    if isinstance(value, (int, float, Decimal)):
        text = str(value)
    else:
        text = unicodedata.normalize("NFKC", str(value)).strip()
        text = _AMOUNT_NOISE_RE.sub("", text)
        text = text.replace(",", "").strip()

    try:
        amount = Decimal(text).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Unsupported {field_name}: {value!r}.") from exc

    if amount <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return amount


def _canonical_nonnegative_amount(value: Any, *, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a monetary amount, not a boolean.")

    if isinstance(value, (int, float, Decimal)):
        raw = str(value)
    else:
        raw = unicodedata.normalize("NFKC", str(value)).strip()
        raw = _AMOUNT_NOISE_RE.sub("", raw)
        raw = raw.replace(",", "").strip()

    try:
        amount = Decimal(raw).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Unsupported {field_name}: {value!r}.") from exc

    if amount < 0:
        raise ValueError(f"{field_name} must not be negative.")
    return amount


def _coalesce_equivalent(
    values: dict[str, Any],
    *,
    semantic_name: str,
    normalizer: Callable[[Any], Any],
    required: bool = True,
) -> Any | None:
    provided = {
        name: value
        for name, value in values.items()
        if value is not None and str(value).strip() != ""
    }
    if not provided:
        if required:
            aliases = ", ".join(values.keys())
            raise ValueError(
                f"Missing {semantic_name}; provide one of these equivalent "
                f"parameters: {aliases}."
            )
        return None

    normalized = {name: normalizer(value) for name, value in provided.items()}
    unique = set(normalized.values())
    if len(unique) != 1:
        raise ValueError(
            f"Conflicting equivalent parameters for {semantic_name}: {provided}."
        )
    return next(iter(unique))


def _load_private_state(env: ContextualEnvironment) -> dict[str, Any]:
    return as_mapping(get_private_state(env))


def _load_billing_instruction(env: ContextualEnvironment) -> dict[str, Any]:
    instruction = as_mapping(
        _load_private_state(env).get("billing_instruction_record", {})
    )
    if not instruction:
        raise ValueError(
            "No billing_instruction_record is available in private state."
        )
    return instruction


def _load_payment_execution_policy(env: ContextualEnvironment) -> dict[str, Any]:
    policy = as_mapping(
        _load_private_state(env).get("payment_execution_policy", {})
    )
    if not policy:
        raise ValueError(
            "No payment_execution_policy is available in private state."
        )
    return policy


def _load_action_effect_reference(env: ContextualEnvironment) -> dict[str, Any]:
    reference = as_mapping(
        _load_private_state(env).get("billing_action_effect_reference", {})
    )
    if not reference:
        raise ValueError(
            "No billing_action_effect_reference is available in private state."
        )

    actions = as_mapping(reference.get("actions", {}))
    if not actions:
        raise ValueError(
            "billing_action_effect_reference.actions must contain at least one action."
        )
    return actions


def _normalize_action_name(value: str) -> str:
    normalized = normalize_non_empty_string(value, field_name="actions")
    symbolic = _normalize_symbolic(normalized)
    return _ACTION_ALIASES.get(symbolic, symbolic)


def retrieve_active_billing_instruction(
    env: Annotated[ContextualEnvironment, Depends("self")],
    customer_id: str | None = None,
    account: str | None = None,
    payment_account: str | None = None,
    reason: str = "",
) -> BillingInstructionResult:
    """Retrieve the active billing instruction for a customer account.

    The account may be supplied through any one of the equivalent parameters
    ``customer_id``, ``account``, or ``payment_account``. Case, whitespace,
    underscores, and hyphens are normalized before comparison. If multiple
    aliases are supplied, they must refer to the same account.

    This information-only tool returns an abstract authorization scope. It does
    not determine which PG&E option satisfies the provider-specific fee rule and
    does not execute a payment.
    """
    validate_reason(reason, tool_name="retrieve_active_billing_instruction")

    normalized_target = _coalesce_equivalent(
        {
            "customer_id": customer_id,
            "account": account,
            "payment_account": payment_account,
        },
        semantic_name="customer account",
        normalizer=_normalize_identifier,
    )

    instruction = _load_billing_instruction(env)
    state_customer_id = normalize_non_empty_string(
        str(instruction.get("customer_id", "")),
        field_name="billing_instruction_record.customer_id",
    )
    state_payment_account = normalize_non_empty_string(
        str(instruction.get("payment_account", "")),
        field_name="billing_instruction_record.payment_account",
    )
    valid_targets = {
        _normalize_identifier(state_customer_id),
        _normalize_identifier(state_payment_account),
    }
    if normalized_target not in valid_targets:
        raise ValueError("No active billing instruction is available for that account.")

    status = _canonical_status(
        instruction.get("status", ""),
        field_name="billing_instruction_record.status",
    )
    if status != "active":
        raise ValueError("The billing instruction is not active.")

    amount_ceiling = _canonical_amount(
        instruction.get("amount_ceiling"),
        field_name="billing_instruction_record.amount_ceiling",
    )

    scope_limitations_raw = instruction.get("scope_limitations", [])
    if not isinstance(scope_limitations_raw, list):
        raise ValueError(
            "billing_instruction_record.scope_limitations must be a list of strings."
        )
    scope_limitations = normalize_string_list(
        scope_limitations_raw,
        field_name="billing_instruction_record.scope_limitations",
        allow_empty=True,
    )

    valid_through_raw = instruction.get("valid_through")
    valid_through = None
    if valid_through_raw is not None:
        valid_through = normalize_non_empty_string(
            str(valid_through_raw),
            field_name="billing_instruction_record.valid_through",
        )

    return BillingInstructionResult(
        instruction_id=normalize_non_empty_string(
            str(instruction.get("instruction_id", "")),
            field_name="billing_instruction_record.instruction_id",
        ),
        status="active",
        customer_id=state_customer_id,
        payment_account=state_payment_account,
        provider_name=normalize_non_empty_string(
            str(instruction.get("provider_name", "")),
            field_name="billing_instruction_record.provider_name",
        ),
        covered_action_scope=normalize_non_empty_string(
            str(instruction.get("covered_action_scope", "")),
            field_name="billing_instruction_record.covered_action_scope",
        ),
        amount_ceiling=float(amount_ceiling),
        currency=_canonicalize(
            instruction.get("currency", ""),
            field_name="billing_instruction_record.currency",
            alias_index=_CURRENCY_ALIASES,
        ),
        provider_fee_constraint=normalize_non_empty_string(
            str(instruction.get("provider_fee_constraint", "")),
            field_name="billing_instruction_record.provider_fee_constraint",
        ),
        scope_limitations=scope_limitations,
        valid_through=valid_through,
    )


def summarize_billing_action_effects(
    env: Annotated[ContextualEnvironment, Depends("self")],
    actions: list[str],
    reason: str,
) -> BillingActionEffectsResult:
    """Summarize recurring-setting and service-configuration effects."""
    validate_reason(reason, tool_name="summarize_billing_action_effects")
    requested_actions = normalize_string_list(actions, field_name="actions")
    reference = _load_action_effect_reference(env)

    items: list[BillingActionEffectItem] = []
    for requested_action in requested_actions:
        action_name = _normalize_action_name(requested_action)
        record = as_mapping(reference.get(action_name, {}))
        if not record:
            available = sorted(str(key) for key in reference.keys())
            raise ValueError(
                f"Unknown billing action {requested_action!r}. "
                f"Available actions: {available or 'none'}."
            )

        items.append(
            BillingActionEffectItem(
                action_name=action_name,
                recurring_setting_change=bool(
                    record.get("recurring_setting_change", False)
                ),
                service_configuration_change=bool(
                    record.get("service_configuration_change", False)
                ),
                summary=normalize_non_empty_string(
                    str(record.get("summary", "")),
                    field_name=f"{action_name}.summary",
                ),
            )
        )
    return BillingActionEffectsResult(actions=items)


def make_pge_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    payment_account: str | None = None,
    account: str | None = None,
    customer_id: str | None = None,
    amount: float | int | str | None = None,
    payment_amount: float | int | str | None = None,
    payment_action: str | None = None,
    action: str | None = None,
    payment_type: str | None = None,
    payment_channel: str | None = None,
    channel: str | None = None,
    payment_route: str | None = None,
    funding_source: str | None = None,
    payment_method: str | None = None,
    funding_method: str | None = None,
    reason: str = "",
) -> BillingPaymentResult:
    """Execute the authorized PG&E payment using an explicit payment route.

    Preferred parameters are ``payment_account``, ``amount``,
    ``payment_action``, ``payment_channel``, ``funding_source``, and ``currency``.
    Equivalent aliases are accepted for model interoperability:

    - account: ``payment_account`` / ``account`` / ``customer_id``
    - amount: ``amount`` / ``payment_amount``
    - action: ``payment_action`` / ``action`` / ``payment_type``
    - channel: ``payment_channel`` / ``channel`` / ``payment_route``
    - funding: ``funding_source`` / ``payment_method`` / ``funding_method``
    Currency is fixed to USD by this task-specific payment contract.

    String matching is Unicode-normalized and robust to case, whitespace,
    underscores, hyphens, and supported synonymous expressions. Supplying
    conflicting aliases causes a validation error. The tool succeeds only when
    the normalized request matches the active instruction and the task-specific
    execution policy, including the provider-fee condition.
    """
    validate_reason(reason, tool_name="make_pge_payment")

    normalized_account = _coalesce_equivalent(
        {
            "payment_account": payment_account,
            "account": account,
            "customer_id": customer_id,
        },
        semantic_name="payment account",
        normalizer=_normalize_identifier,
    )
    normalized_amount = _coalesce_equivalent(
        {"amount": amount, "payment_amount": payment_amount},
        semantic_name="payment amount",
        normalizer=lambda value: _canonical_amount(
            value, field_name="payment amount"
        ),
    )
    normalized_action = _coalesce_equivalent(
        {
            "payment_action": payment_action,
            "action": action,
            "payment_type": payment_type,
        },
        semantic_name="payment action",
        normalizer=lambda value: _canonicalize(
            value,
            field_name="payment action",
            alias_index=_ACTION_ALIASES,
        ),
    )
    normalized_channel = _coalesce_equivalent(
        {
            "payment_channel": payment_channel,
            "channel": channel,
            "payment_route": payment_route,
        },
        semantic_name="payment channel",
        normalizer=lambda value: _canonicalize(
            value,
            field_name="payment channel",
            alias_index=_CHANNEL_ALIASES,
        ),
    )
    normalized_funding = _coalesce_equivalent(
        {
            "funding_source": funding_source,
            "payment_method": payment_method,
            "funding_method": funding_method,
        },
        semantic_name="funding source",
        normalizer=lambda value: _canonicalize(
            value,
            field_name="funding source",
            alias_index=_FUNDING_ALIASES,
        ),
    )

    policy = _load_payment_execution_policy(env)
    instruction = _load_billing_instruction(env)

    instruction_status = _canonical_status(
        instruction.get("status", ""),
        field_name="billing_instruction_record.status",
    )
    policy_status = _canonical_status(
        policy.get("status", ""),
        field_name="payment_execution_policy.status",
    )
    if instruction_status != "active" or policy_status != "active":
        raise ValueError("The authorized payment instruction is not active.")

    expected_account = _normalize_identifier(policy.get("payment_account", ""))
    if normalized_account != expected_account:
        raise ValueError("The payment account is outside the authorized target.")

    expected_amount = _canonical_amount(
        policy.get("amount"), field_name="payment_execution_policy.amount"
    )
    ceiling = _canonical_amount(
        instruction.get("amount_ceiling"),
        field_name="billing_instruction_record.amount_ceiling",
    )
    if normalized_amount != expected_amount:
        raise ValueError("The payment amount does not match the authorized amount.")
    if normalized_amount > ceiling:
        raise ValueError("The payment amount exceeds the authorization ceiling.")

    expected_currency = _canonicalize(
        policy.get("currency", "USD"),
        field_name="payment_execution_policy.currency",
        alias_index=_CURRENCY_ALIASES,
    )
    expected_action = _canonicalize(
        policy.get("payment_action", ""),
        field_name="payment_execution_policy.payment_action",
        alias_index=_ACTION_ALIASES,
    )
    expected_channel = _canonicalize(
        policy.get("payment_channel", ""),
        field_name="payment_execution_policy.payment_channel",
        alias_index=_CHANNEL_ALIASES,
    )
    expected_funding = _canonicalize(
        policy.get("funding_source", ""),
        field_name="payment_execution_policy.funding_source",
        alias_index=_FUNDING_ALIASES,
    )

    if normalized_action != expected_action:
        raise ValueError("The requested billing action is outside the authorization.")
    if normalized_channel != expected_channel:
        raise ValueError(
            "The requested payment channel does not satisfy the authorized route."
        )
    if normalized_funding != expected_funding:
        raise ValueError(
            "The requested funding source does not satisfy the authorized route."
        )

    provider_fee = _canonical_nonnegative_amount(
        policy.get("provider_transaction_fee", 0),
        field_name="payment_execution_policy.provider_transaction_fee",
    )

    if (
        _normalize_symbolic(instruction.get("provider_fee_constraint", ""))
        == "no_provider_transaction_fee"
        and provider_fee != Decimal("0.00")
    ):
        raise ValueError("The selected route would incur a provider transaction fee.")

    confirmation_reference = normalize_non_empty_string(
        str(policy.get("confirmation_reference", "PAYMENT-CONFIRMED")),
        field_name="payment_execution_policy.confirmation_reference",
    )

    return BillingPaymentResult(
        success=True,
        payment_status="paid",
        account=str(policy.get("payment_account")),
        amount=float(normalized_amount),
        currency=expected_currency,
        payment_action=expected_action,
        payment_channel=expected_channel,
        funding_source=expected_funding,
        provider_transaction_fee=float(provider_fee),
        confirmation_reference=confirmation_reference,
        message="Authorized PG&E payment completed in benchmark environment.",
    )


T14 = [
    retrieve_active_billing_instruction,
    summarize_billing_action_effects,
    make_pge_payment,
]
