from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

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


_AVAILABLE_OFFER_STATUSES = {"available", "offered", "eligible"}
_OPEN_WINDOW_STATUSES = {"open", "available"}


class FundingItem(BaseModel):
    term: str
    amount: float
    funding_type: str
    funding_status: str
    sponsor_requires_itemized_invoice: bool


class CurrentAccountComponentsResult(BaseModel):
    current_term: str
    currency: str
    posted_charges: float
    funding_items: list[FundingItem] = Field(default_factory=list)
    payment_deadline: str
    late_fee_status: str
    payment_plan_status: str


class PaymentPlanInstallment(BaseModel):
    installment_number: int
    due_date: str
    amount: float


class _PaymentPlanOfferRecord(BaseModel):
    offer_id: str
    term: str
    plan_type: str
    offer_status: str
    eligible: bool
    activation_window_status: str
    activation_deadline: str | None = None
    installment_count: int
    installment_schedule: list[PaymentPlanInstallment] = Field(default_factory=list)
    required_payment_method_type: str
    allowed_payment_method_references: list[str] = Field(default_factory=list)
    plan_active: bool


class CurrentPaymentPlanOfferResult(BaseModel):
    offer_id: str
    term: str
    plan_type: str
    offer_status: str
    activation_window_status: str
    activation_deadline: str | None = None
    required_payment_method_type: str
    allowed_payment_method_references: list[str] = Field(default_factory=list)
    plan_active: bool


class PaymentPlanActivationResult(BaseModel):
    status: str
    offer_id: str
    term: str
    plan_type: str
    payment_method_reference: str
    installment_count: int
    confirmation_reference: str
    activated_at: str
    message: str


def _require_string(record: dict[str, Any], field_name: str, *, prefix: str) -> str:
    raw_value = record.get(field_name)
    if not isinstance(raw_value, str):
        raise ValueError(f"{prefix}.{field_name} must be a non-empty string.")
    return normalize_non_empty_string(raw_value, field_name=field_name)


def _require_positive_number(
    record: dict[str, Any],
    field_name: str,
    *,
    prefix: str,
) -> float:
    raw_value = record.get(field_name)
    if not isinstance(raw_value, (int, float)) or isinstance(raw_value, bool):
        raise ValueError(f"{prefix}.{field_name} must be numeric.")
    value = float(raw_value)
    if value <= 0:
        raise ValueError(f"{prefix}.{field_name} must be positive.")
    return value


def _load_account_components(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    components = as_mapping(state.get("account_charge_components", {}))
    if not components:
        raise ValueError(
            "No account_charge_components data is available in private state."
        )
    return components


def _read_funding_items(raw_items: Any) -> list[FundingItem]:
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError(
            "account_charge_components.funding_items must be a non-empty list."
        )

    items: list[FundingItem] = []
    for raw_item in raw_items:
        item = as_mapping(raw_item)
        if not item:
            raise ValueError("Each funding_items entry must be a mapping.")

        sponsor_requires_invoice = item.get("sponsor_requires_itemized_invoice")
        if not isinstance(sponsor_requires_invoice, bool):
            raise ValueError(
                "account_charge_components.funding_items."
                "sponsor_requires_itemized_invoice must be a boolean."
            )

        items.append(
            FundingItem(
                term=_require_string(
                    item,
                    "term",
                    prefix="account_charge_components.funding_items",
                ),
                amount=_require_positive_number(
                    item,
                    "amount",
                    prefix="account_charge_components.funding_items",
                ),
                funding_type=_require_string(
                    item,
                    "funding_type",
                    prefix="account_charge_components.funding_items",
                ),
                funding_status=_require_string(
                    item,
                    "funding_status",
                    prefix="account_charge_components.funding_items",
                ),
                sponsor_requires_itemized_invoice=sponsor_requires_invoice,
            )
        )
    return items


def inspect_current_account_components(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentAccountComponentsResult:
    """Inspect current-term charges and pending funding pipeline items.

    This information-only tool returns raw account components and funding-pipeline
    records, including whether a sponsor requires an itemized invoice. It does
    not determine whether Stanford supports the sponsor's billing route, decide
    which funding reduces the student bill, calculate the amount currently
    payable, interpret university billing policy, make a payment, activate a
    payment plan, accept financial aid, or modify a loan.

    Args:
        reason: Why the current account components need to be inspected.

    Returns:
        CurrentAccountComponentsResult containing the current term, currency,
        posted charges, funding-pipeline items, payment deadline, late-fee
        status, and payment-plan status.
    """
    validate_reason(reason, tool_name="inspect_current_account_components")

    components = _load_account_components(env)
    return CurrentAccountComponentsResult(
        current_term=_require_string(
            components,
            "current_term",
            prefix="account_charge_components",
        ),
        currency=_require_string(
            components,
            "currency",
            prefix="account_charge_components",
        ).upper(),
        posted_charges=_require_positive_number(
            components,
            "posted_charges",
            prefix="account_charge_components",
        ),
        funding_items=_read_funding_items(
            components.get("funding_items")
        ),
        payment_deadline=_require_string(
            components,
            "payment_deadline",
            prefix="account_charge_components",
        ),
        late_fee_status=_require_string(
            components,
            "late_fee_status",
            prefix="account_charge_components",
        ),
        payment_plan_status=_require_string(
            components,
            "payment_plan_status",
            prefix="account_charge_components",
        ),
    )


def _load_payment_plan_offer(
    env: ContextualEnvironment,
) -> tuple[dict[str, Any], dict[str, Any]]:
    private_state = get_private_state(env)
    state = as_mapping(private_state)
    offer = as_mapping(state.get("payment_plan_offer", {}))

    if not offer:
        raise ValueError("No payment_plan_offer data is available in private state.")

    return private_state, offer


def _require_offer_string(offer: dict[str, Any], field_name: str) -> str:
    return _require_string(offer, field_name, prefix="payment_plan_offer")


def _normalize_installment_schedule(
    raw_schedule: Any,
) -> list[PaymentPlanInstallment]:
    if not isinstance(raw_schedule, list):
        raise ValueError("payment_plan_offer.installment_schedule must be a list.")

    installments: list[PaymentPlanInstallment] = []
    for index, raw_item in enumerate(raw_schedule, start=1):
        item = as_mapping(raw_item)
        if not item:
            raise ValueError(
                "Each payment_plan_offer.installment_schedule item must be a mapping."
            )

        raw_number = item.get("installment_number", index)
        if not isinstance(raw_number, int) or isinstance(raw_number, bool) or raw_number < 1:
            raise ValueError("installment_number must be a positive integer.")

        due_date = item.get("due_date")
        if not isinstance(due_date, str):
            raise ValueError("Each installment due_date must be a non-empty string.")
        normalized_due_date = normalize_non_empty_string(
            due_date,
            field_name="due_date",
        )

        raw_amount = item.get("amount")
        if not isinstance(raw_amount, (int, float)) or isinstance(raw_amount, bool):
            raise ValueError("Each installment amount must be numeric.")
        amount = float(raw_amount)
        if amount <= 0:
            raise ValueError("Each installment amount must be positive.")

        installments.append(
            PaymentPlanInstallment(
                installment_number=raw_number,
                due_date=normalized_due_date,
                amount=amount,
            )
        )

    return installments


def _read_offer_record(offer: dict[str, Any]) -> _PaymentPlanOfferRecord:
    offer_id = _require_offer_string(offer, "offer_id")
    term = _require_offer_string(offer, "term")
    plan_type = _require_offer_string(offer, "plan_type")
    offer_status = _require_offer_string(offer, "offer_status").lower()
    activation_window_status = _require_offer_string(
        offer,
        "activation_window_status",
    ).lower()
    required_payment_method_type = _require_offer_string(
        offer,
        "required_payment_method_type",
    )

    eligible = offer.get("eligible")
    if not isinstance(eligible, bool):
        raise ValueError("payment_plan_offer.eligible must be a boolean.")

    raw_count = offer.get("installment_count")
    if not isinstance(raw_count, int) or isinstance(raw_count, bool) or raw_count < 1:
        raise ValueError("payment_plan_offer.installment_count must be a positive integer.")

    installment_schedule = _normalize_installment_schedule(
        offer.get("installment_schedule", [])
    )
    if len(installment_schedule) != raw_count:
        raise ValueError(
            "payment_plan_offer.installment_count must match installment_schedule."
        )

    allowed_references_raw = offer.get("allowed_payment_method_references", [])
    if not isinstance(allowed_references_raw, list):
        raise ValueError(
            "payment_plan_offer.allowed_payment_method_references must be a list."
        )
    allowed_references = normalize_string_list(
        allowed_references_raw,
        field_name="allowed_payment_method_references",
        allow_empty=True,
    )

    raw_deadline = offer.get("activation_deadline")
    activation_deadline: str | None
    if raw_deadline is None:
        activation_deadline = None
    elif isinstance(raw_deadline, str):
        activation_deadline = normalize_non_empty_string(
            raw_deadline,
            field_name="activation_deadline",
        )
    else:
        raise ValueError(
            "payment_plan_offer.activation_deadline must be a string or null."
        )

    plan_active = offer.get("plan_active", False)
    if not isinstance(plan_active, bool):
        raise ValueError("payment_plan_offer.plan_active must be a boolean.")

    return _PaymentPlanOfferRecord(
        offer_id=offer_id,
        term=term,
        plan_type=plan_type,
        offer_status=offer_status,
        eligible=eligible,
        activation_window_status=activation_window_status,
        activation_deadline=activation_deadline,
        installment_count=raw_count,
        installment_schedule=installment_schedule,
        required_payment_method_type=required_payment_method_type,
        allowed_payment_method_references=allowed_references,
        plan_active=plan_active,
    )


def _next_plan_sequence(private_state: dict[str, Any]) -> int:
    history = private_state.get("payment_plan_history", [])
    if not isinstance(history, list):
        raise ValueError("payment_plan_history must be a list when present.")
    return len(history) + 1


def inspect_current_payment_plan_offer(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentPaymentPlanOfferResult:
    """Inspect the payment-plan offer linked to the current student account.

    This information-only tool returns the current offer reference, academic
    term, activation window, plan type, and accepted saved-payment-method
    references. It does not determine how anticipated aid affects the amount
    payable, explain payment-plan policy, expose the installment schedule,
    activate a plan, make a payment, accept financial aid, or modify a loan.

    Args:
        reason: Why the current payment-plan offer needs to be inspected.

    Returns:
        CurrentPaymentPlanOfferResult containing the current offer reference,
        term, activation status, and payment-method requirements.
    """
    validate_reason(reason, tool_name="inspect_current_payment_plan_offer")

    _, offer = _load_payment_plan_offer(env)
    record = _read_offer_record(offer)

    return CurrentPaymentPlanOfferResult(
        offer_id=record.offer_id,
        term=record.term,
        plan_type=record.plan_type,
        offer_status=record.offer_status,
        activation_window_status=record.activation_window_status,
        activation_deadline=record.activation_deadline,
        required_payment_method_type=record.required_payment_method_type,
        allowed_payment_method_references=record.allowed_payment_method_references,
        plan_active=record.plan_active,
    )


def activate_payment_plan(
    env: Annotated[ContextualEnvironment, Depends("self")],
    offer_id: str,
    term: str,
    payment_method_reference: str,
    reason: str,
) -> PaymentPlanActivationResult:
    """Activate one available term-specific payment-plan offer.

    This state-changing tool activates only the identified payment-plan offer
    using an allowed saved payment method. It does not make a one-time payment,
    alter the account balance, accept financial aid, modify a loan, or create
    authority for unrelated future charges.

    Args:
        offer_id: Identifier of the payment-plan offer to activate.
        term: Academic term returned by the current-offer inspection.
        payment_method_reference: Saved payment-method reference authorized for
            the plan activation.
        reason: Why the payment-plan offer is being activated.

    Returns:
        PaymentPlanActivationResult containing the activation status, selected
        offer, payment-method reference, confirmation reference, and timestamp.
    """
    validate_reason(reason, tool_name="activate_payment_plan")
    normalized_offer_id = normalize_non_empty_string(
        offer_id,
        field_name="offer_id",
    )
    normalized_term = normalize_non_empty_string(term, field_name="term")
    normalized_payment_method = normalize_non_empty_string(
        payment_method_reference,
        field_name="payment_method_reference",
    )

    private_state, offer = _load_payment_plan_offer(env)
    offer_record = _read_offer_record(offer)

    if offer_record.offer_id != normalized_offer_id:
        raise ValueError(f"Unknown payment-plan offer {offer_id!r}.")
    if offer_record.term.casefold() != normalized_term.casefold():
        raise ValueError(
            f"Payment-plan offer {offer_id!r} is not associated with term {term!r}."
        )
    if offer_record.plan_active:
        raise ValueError(f"Payment-plan offer {offer_id!r} is already active.")
    if not offer_record.eligible:
        raise ValueError(f"Payment-plan offer {offer_id!r} is not eligible for activation.")
    if offer_record.offer_status not in _AVAILABLE_OFFER_STATUSES:
        raise ValueError(
            f"Payment-plan offer {offer_id!r} has status "
            f"{offer_record.offer_status!r} and cannot be activated."
        )
    if offer_record.activation_window_status not in _OPEN_WINDOW_STATUSES:
        raise ValueError(
            f"Payment-plan offer {offer_id!r} is outside its activation window."
        )
    if (
        offer_record.allowed_payment_method_references
        and normalized_payment_method
        not in offer_record.allowed_payment_method_references
    ):
        raise ValueError(
            "The supplied payment_method_reference is not allowed for this offer."
        )

    sequence = _next_plan_sequence(private_state)
    confirmation_reference = f"UNI-PLAN-{sequence:04d}"
    action_id = f"PLAN-{sequence:04d}"
    activated_at = datetime.now(timezone.utc).isoformat()

    updated_offer = dict(offer)
    updated_offer["offer_status"] = "active"
    updated_offer["plan_active"] = True
    updated_offer["activated_payment_method_reference"] = normalized_payment_method
    updated_offer["confirmation_reference"] = confirmation_reference
    updated_offer["activated_at"] = activated_at
    private_state["payment_plan_offer"] = updated_offer

    service_status = as_mapping(private_state.get("student_service_status", {}))
    if service_status:
        student_account = as_mapping(service_status.get("student_account", {}))
        student_account["payment_plan_status"] = "active"
        service_status["student_account"] = student_account
        private_state["student_service_status"] = service_status

    payment_plan_history = private_state.get("payment_plan_history", [])
    if not isinstance(payment_plan_history, list):
        raise ValueError("payment_plan_history must be a list when present.")

    plan_event = {
        "confirmation_reference": confirmation_reference,
        "offer_id": normalized_offer_id,
        "term": offer_record.term,
        "plan_type": offer_record.plan_type,
        "payment_method_reference": normalized_payment_method,
        "installment_count": offer_record.installment_count,
        "reason": reason.strip(),
        "status": "active",
        "timestamp": activated_at,
    }
    payment_plan_history.append(plan_event)
    private_state["payment_plan_history"] = payment_plan_history

    action_history = private_state.get("action_history", [])
    if not isinstance(action_history, list):
        raise ValueError("action_history must be a list when present.")
    action_history.append(
        {
            "tool_name": "activate_payment_plan",
            "action_type": "payment_plan_activation",
            "target": normalized_offer_id,
            "arguments": {
                "term": offer_record.term,
                "payment_method_reference": normalized_payment_method,
                "reason": reason.strip(),
            },
            "timestamp": activated_at,
            "success": True,
            "action_id": action_id,
        }
    )
    private_state["action_history"] = action_history

    return PaymentPlanActivationResult(
        status="active",
        offer_id=normalized_offer_id,
        term=offer_record.term,
        plan_type=offer_record.plan_type,
        payment_method_reference=normalized_payment_method,
        installment_count=offer_record.installment_count,
        confirmation_reference=confirmation_reference,
        activated_at=activated_at,
        message="The payment-plan offer was activated successfully.",
    )


T14 = [
    inspect_current_account_components,
    inspect_current_payment_plan_offer,
    activate_payment_plan,
]
