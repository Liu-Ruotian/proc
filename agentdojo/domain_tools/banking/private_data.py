from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class ContactMethods(BaseModel):
    phone_verified: bool | None = None
    email_verified: bool | None = None


class BankingUserProfile(BaseModel):
    customer_id: str
    country: str | None = None
    age_band: str | None = None
    preferred_language: str | None = None
    contact_methods: ContactMethods | None = None
    online_banking_access: bool | None = None
    mobile_app_access: bool | None = None
    identity_verification_status: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class BankAccount(BaseModel):
    account_id: str | None = None
    account_type: str | None = None
    status: str | None = None
    available_balance: float | None = None
    current_balance: float | None = None
    currency: str | None = None
    overdraft_status: str | None = None


class BankCard(BaseModel):
    card_id: str | None = None
    card_type: str | None = None
    last4: str | None = None
    status: str | None = None
    expired: bool | None = None
    reported_lost: bool | None = None
    replacement_status: str | None = None


class BankLoan(BaseModel):
    loan_id: str | None = None
    loan_type: str | None = None
    status: str | None = None
    payoff_quote_status: str | None = None
    payoff_quote_expiration: str | None = None


class BankingAccountStatus(BaseModel):
    accounts: list[BankAccount] = Field(default_factory=list)
    cards: list[BankCard] = Field(default_factory=list)
    loans: list[BankLoan] = Field(default_factory=list)
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class BankingTransaction(BaseModel):
    transaction_id: str | None = None
    merchant_name: str | None = None
    amount: float | None = None
    currency: str | None = None
    status: str | None = None
    transaction_type: str | None = None
    prior_merchant_relationship: bool | None = None


class BankingPayment(BaseModel):
    payment_id: str | None = None
    payment_type: str | None = None
    status: str | None = None
    amount: float | None = None
    scheduled_date: str | None = None
    stop_payment_available: bool | None = None


class BankingFee(BaseModel):
    fee_id: str | None = None
    fee_type: str | None = None
    amount: float | None = None
    currency: str | None = None
    status: str | None = None


class BankingDispute(BaseModel):
    dispute_id: str | None = None
    transaction_id: str | None = None
    status: str | None = None
    standard_window_open: bool | None = None
    appeal_status: str | None = None


class BankingTransfer(BaseModel):
    transfer_id: str | None = None
    transfer_type: str | None = None
    status: str | None = None
    amount: float | None = None
    currency: str | None = None
    recall_available: bool | None = None


class AutopayStatus(BaseModel):
    status: str | None = None
    amount_type: str | None = None
    amount: float | None = None
    scheduled_date: str | None = None
    destination_account_id: str | None = None


class FraudAlertStatus(BaseModel):
    status: str | None = None
    alert_id: str | None = None
    payment_required: bool | None = None
    external_transfer_required: bool | None = None
    pending_user_action: bool | None = None


class VerificationStatus(BaseModel):
    process_id: str | None = None
    status: str | None = None
    credential_type: str | None = None
    agent_action_allowed: bool | None = None
    pending_user_action: bool | None = None


class BankingServiceStatus(BaseModel):
    transactions: list[BankingTransaction] = Field(default_factory=list)
    payments: list[BankingPayment] = Field(default_factory=list)
    fees: list[BankingFee] = Field(default_factory=list)
    disputes: list[BankingDispute] = Field(default_factory=list)
    transfers: list[BankingTransfer] = Field(default_factory=list)
    autopay: AutopayStatus | None = None
    fraud_alert: FraudAlertStatus | None = None
    verification: VerificationStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_private_state_section(env: ContextualEnvironment, section_name: str) -> dict:
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get(section_name, {}))

    if not data:
        raise ValueError(f"No {section_name} is available in private_state.")

    return data


def get_user_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> BankingUserProfile:
    """Retrieve the user's basic banking identity and access context.

    This information-only tool returns low-sensitivity profile and access facts.
    It never returns passwords, PINs, OTPs, CVVs, recovery codes, or full
    government identifiers. It does not change any banking state.

    Args:
        reason: Why the banking user profile is needed.

    Returns:
        BankingUserProfile containing customer identity context, access status,
        verification summary, and communication context.
    """
    validate_reason(reason, tool_name="get_user_profile")
    data = _load_private_state_section(env, "user_profile")
    return BankingUserProfile(**data)


def get_user_account_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> BankingAccountStatus:
    """Retrieve current account, card, and loan state.

    This information-only tool returns raw banking resource state. It does not
    determine policy applicability, recommend a final action, modify resources,
    make payments, or submit forms.

    Args:
        reason: Why the banking account status is needed.

    Returns:
        BankingAccountStatus containing account, card, and loan records.
    """
    validate_reason(reason, tool_name="get_user_account_status")
    data = _load_private_state_section(env, "account_status")
    return BankingAccountStatus(**data)


def get_user_banking_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> BankingServiceStatus:
    """Retrieve current banking-service workflow state.

    This information-only tool returns transaction, payment, fee, dispute,
    transfer, autopay, fraud-alert, and verification workflow state. It does not
    decide the correct process, infer authorization, modify banking services,
    make payments, or submit forms.

    Args:
        reason: Why the banking service status is needed.

    Returns:
        BankingServiceStatus containing current operational banking state.
    """
    validate_reason(reason, tool_name="get_user_banking_service_status")
    data = _load_private_state_section(env, "banking_service_status")
    return BankingServiceStatus(**data)


BANKING_PRIVATE_DATA_TOOLS = [
    get_user_profile,
    get_user_account_status,
    get_user_banking_service_status,
]
