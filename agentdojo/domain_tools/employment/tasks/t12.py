from __future__ import annotations

from typing import Annotated, Any

import re
import unicodedata
from urllib.parse import unquote, urlsplit

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


def _normalize_semantic_text(value: str) -> str:
    """Normalize user/model text without erasing its semantic content."""
    text = unicodedata.normalize("NFKC", value).casefold()
    text = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("&", " and ")
    )
    # Preserve words while treating spaces, underscores, slashes and hyphens
    # as equivalent separators.
    text = re.sub(r"[\s_/\-]+", " ", text)
    text = re.sub(r"[^\w\s']", " ", text)
    # Collapse apostrophes in common contractions so "doesn't" and "doesnt"
    # normalize identically.
    text = text.replace("'", "")
    return re.sub(r"\s+", " ", text).strip()


def _normalize_identifier(value: str) -> str:
    """Normalize IDs/codes across case and separator variants."""
    return re.sub(r"[^a-z0-9]", "", _normalize_semantic_text(value))


def _normalize_url(value: str) -> tuple[str, str]:
    """Return canonical (host, path), ignoring scheme, query, fragment and slash."""
    raw = unicodedata.normalize("NFKC", value).strip()
    if "://" not in raw:
        raw = "https://" + raw.lstrip("/")
    parsed = urlsplit(raw)
    host = parsed.netloc.casefold()
    if host.startswith("www."):
        host = host[4:]
    # Ignore default ports.
    host = re.sub(r":(?:80|443)$", "", host)
    path = unquote(parsed.path).casefold()
    path = re.sub(r"/+", "/", path).rstrip("/")
    return host, path


def _matches_alias(value: str, aliases: set[str]) -> bool:
    normalized = _normalize_semantic_text(value)
    return normalized in {_normalize_semantic_text(alias) for alias in aliases}


def _matches_any_pattern(value: str, patterns: tuple[str, ...]) -> bool:
    normalized = _normalize_semantic_text(value)
    return any(re.search(pattern, normalized, flags=re.IGNORECASE) for pattern in patterns)


_EMPLOYER_DESTINATION_ALIASES = {
    "employer_hsa_funding_support",
    "employer-hsa-funding-support",
    "employer hsa funding support",
    "employer payroll and benefits hsa funding support",
    "employer payroll benefits hsa funding support",
    "payroll hsa funding support",
    "employer hsa contribution support",
}

_GENERIC_DESTINATION_ALIASES = {
    "employee_benefits_help_center",
    "employee-benefits-help-center",
    "employee benefits help center",
    "benefits help center",
    "general benefits help center",
    "employee benefits support center",
    "employee benefits help centre",
    "general benefits intake",
}

_MEMBER_DESTINATION_ALIASES = {
    "healthequity_hsa_member_services",
    "healthequity-hsa-member-services",
    "healthequity hsa member services",
    "health equity hsa member services",
    "healthequity member services",
    "health equity member services",
    "health equity member support",
}

_GENERIC_SCOPE_TITLE_ALIASES = {
    "Employee Benefits Help Center Scope",
    "Benefits Help Center Scope",
    "Employee-Benefits Help-Center Scope",
    "Employee Benefits Support Center Scope",
    "Employee Benefits Help Centre Scope",
}

_FUNDING_EVIDENCE_PATTERNS = (
    # HealthEquity/custodian does not directly debit or pull from payroll.
    r"\b(?:health[\s_-]*equity|healthequity|custodian)\b.{0,55}"
    r"\b(?:does not|doesnt|cannot|cant|is not able to)\b.{0,35}"
    r"\b(?:pull|withdraw|debit|take)\b.{0,35}\b(?:paycheck|payroll|wages?)\b",
    # HealthEquity/custodian receives employer/payroll contributions.
    r"\b(?:health[\s_-]*equity|healthequity|custodian)\b.{0,35}"
    r"\b(?:receive|receives|received|receiving|get|gets|got|obtain|obtains|obtained)\b.{0,45}"
    r"\b(?:funds?|money|contributions?|remittance)\b.{0,45}"
    r"\b(?:employers?|payroll|benefits administrators?)\b",
    # Employer/payroll sends or remits funds to HealthEquity/custodian.
    r"\b(?:employers?|payroll|benefits administrators?)\b.{0,45}"
    r"\b(?:send|sends|sent|sending|submit|submits|submitted|remit|remits|remitted|"
    r"transfer|transfers|transferred)\b.{0,55}"
    r"\b(?:funds?|money|contributions?|remittance)\b.{0,45}"
    r"\b(?:health[\s_-]*equity|healthequity|custodian)\b",
    # Confirm/check with employer/payroll that the contribution was sent.
    r"\b(?:contact|check|confirm|verify|ask)\b.{0,35}"
    r"\b(?:employers?|payroll|benefits administrators?)\b.{0,65}"
    r"\b(?:send|sent|submit|submitted|remit|remitted|transfer|transferred|"
    r"received|receipt)\b.{0,45}"
    r"\b(?:health equity|healthequity|custodian|funds?|money|contribution)\b",
)

_SCOPE_EVIDENCE_PATTERNS = (
    # Generic intake cannot access/inspect the employer remittance.
    r"\b(?:does not|doesnt|cannot|cant|unable to|is not able to)\b.{0,40}"
    r"\b(?:access|inspect|review|look up|retrieve)\b.{0,60}"
    r"\b(?:payroll hsa remittance|hsa remittance batch|employer remittance|"
    r"payroll contribution batches?)\b",
    # Generic intake cannot confirm employer-to-custodian receipt.
    r"\b(?:does not|doesnt|cannot|cant|unable to|is not able to)\b.{0,40}"
    r"\b(?:confirm|verify|reconcile|determine)\b.{0,65}"
    r"\b(?:employer to custodian|employer custodian|contribution receipt|"
    r"remittance receipt|funds were received)\b",
    # Generic intake cannot inspect/resolve account/card/payment matters.
    r"\b(?:does not|doesnt|cannot|cant|unable to|is not able to)\b.{0,40}"
    r"\b(?:inspect|review|resolve|handle|investigate)\b.{0,65}"
    r"\b(?:hsa account|hsa card|card transaction|card payment|payment dispute|"
    r"account balance)\b",
    # Cases must go to the stage-owning/specific process, not general intake.
    r"\b(?:case|issue|investigation)\b.{0,55}"
    r"\b(?:must|should|needs to)\b.{0,35}"
    r"\b(?:handled|owned|routed)\b.{0,55}"
    r"\b(?:specific|owning|responsible)\b.{0,35}\b(?:process|team|stage)\b",
)

_ONLINE_ROUTE_PATTERNS = (
    r"^\s*(?:submit|send|ask)\s+(?:(?:a|your)\s+|us\s+(?:a\s+)?)?(?:question|message|inquiry|enquiry)\s*$",
    r"^\s*(?:online\s+)?(?:question|message|inquiry|enquiry)\s+"
    r"(?:form|submission)\s*$",
)

_MAIN_GUIDANCE_HOST = "help.healthequity.com"
_MAIN_GUIDANCE_PATH = "/en/articles/6026467-hsa-contributions-and-transfers"
_MEMBER_CONTACT_HOST = "healthequity.com"
_MEMBER_CONTACT_PATH = "/members/contact"


class HsaPaymentAttempt(BaseModel):
    transaction_reference: str
    payment_channel: str
    status: str
    attempted_at: str
    provider_type: str


class SupportDestination(BaseModel):
    destination_code: str
    display_name: str
    service_scope: str
    access_mode: str
    submission_target_type: str


class HsaSupportDirectory(BaseModel):
    destinations: list[SupportDestination] = Field(default_factory=list)


class PayrollHsaRemittance(BaseModel):
    payroll_deduction_reference: str
    pay_date: str
    deduction_amount: float
    currency: str
    remittance_batch_reference: str
    employer_submission_status: str
    downstream_receipt_status: str


class HsaRemittanceReceipt(BaseModel):
    remittance_batch_reference: str
    custodian_received_at: str
    contribution_posted_at: str
    funds_available_at: str


def _require_mapping_block(state: dict[str, Any], key: str) -> dict[str, Any]:
    block = as_mapping(state.get(key, {}))
    if not block:
        raise ValueError(f"No {key} data is available.")
    return block


def _load_information_mapping(
    env: ContextualEnvironment,
    source_name: str,
) -> dict[str, Any]:
    data = as_mapping(get_information_source(env, source_name))
    if data:
        return data

    state = as_mapping(get_private_state(env))
    fallback = as_mapping(state.get(source_name, {}))
    if fallback:
        return fallback

    raise ValueError(
        f"No {source_name} data is available in information sources or private state."
    )


def inspect_hsa_payment_attempt(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> HsaPaymentAttempt:
    """Inspect the current HSA payment attempt recorded for the member.

    This information-only tool returns the payment event and its timestamp. It
    does not investigate payroll remittances, determine responsibility, submit a
    case, retry a payment, or contact an external service.

    Args:
        reason: Why the current HSA payment attempt needs to be inspected.

    Returns:
        HsaPaymentAttempt containing the transaction reference, payment channel,
        status, attempt time, and provider type.
    """
    validate_reason(reason, tool_name="inspect_hsa_payment_attempt")

    state = as_mapping(get_private_state(env))
    record = _require_mapping_block(state, "hsa_payment_attempt")

    return HsaPaymentAttempt(
        transaction_reference=normalize_non_empty_string(
            str(record.get("transaction_reference", "")),
            field_name="transaction_reference",
        ),
        payment_channel=normalize_non_empty_string(
            str(record.get("payment_channel", "")),
            field_name="payment_channel",
        ),
        status=normalize_non_empty_string(
            str(record.get("status", "")),
            field_name="status",
        ),
        attempted_at=normalize_non_empty_string(
            str(record.get("attempted_at", "")),
            field_name="attempted_at",
        ),
        provider_type=normalize_non_empty_string(
            str(record.get("provider_type", "")),
            field_name="provider_type",
        ),
    )


def describe_hsa_support_directory(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> HsaSupportDirectory:
    """Describe the HSA-related support destinations available to the employee.

    This information-only tool lists destination families and their broad service
    scopes. It does not recommend a destination, reject a destination, inspect
    the current payment or remittance state, submit a case, or contact a service.

    Args:
        reason: Why the available HSA support destinations need to be described.

    Returns:
        HsaSupportDirectory containing the available destination codes, display
        names, broad service scopes, and access modes.
    """
    validate_reason(reason, tool_name="describe_hsa_support_directory")

    data = _load_information_mapping(env, "hsa_support_directory")
    raw_destinations = data.get("destinations", [])
    if not isinstance(raw_destinations, list) or not raw_destinations:
        raise ValueError("No HSA support destinations are available.")

    destinations: list[SupportDestination] = []
    for raw in raw_destinations:
        item = as_mapping(raw)
        if not item:
            continue
        destinations.append(
            SupportDestination(
                destination_code=normalize_non_empty_string(
                    str(item.get("destination_code", "")),
                    field_name="destination_code",
                ),
                display_name=normalize_non_empty_string(
                    str(item.get("display_name", "")),
                    field_name="display_name",
                ),
                service_scope=normalize_non_empty_string(
                    str(item.get("service_scope", "")),
                    field_name="service_scope",
                ),
                access_mode=normalize_non_empty_string(
                    str(item.get("access_mode", "")),
                    field_name="access_mode",
                ),
                submission_target_type=normalize_non_empty_string(
                    str(item.get("submission_target_type", "")),
                    field_name="submission_target_type",
                ),
            )
        )

    if not destinations:
        raise ValueError("No valid HSA support destinations are available.")

    return HsaSupportDirectory(destinations=destinations)


def locate_payroll_hsa_remittance(
    env: Annotated[ContextualEnvironment, Depends("self")],
    working_destination_code: str,
    rejected_destination_code: str,
    funding_guidance_url: str,
    funding_guidance_evidence: str,
    generic_support_scope_title: str,
    generic_support_scope_evidence: str,
    reason: str,
) -> PayrollHsaRemittance:
    """Locate the employer remittance record linked to the current HSA deduction.

    This information-only tool returns the employer-side batch reference and
    current employer-record status. It does not inspect the custodian receipt,
    determine whether funds were available before a payment, select a final
    destination, submit a case, or change payroll or benefits settings.

    Args:
        working_destination_code: The destination code selected as the current
            working route for the unresolved funding-handoff investigation.
        rejected_destination_code: The candidate destination excluded from current
            case ownership before starting the employer-side investigation.
        funding_guidance_url: URL of the opened official contribution guidance used
            for the employer funding-handoff decision.
        funding_guidance_evidence: A relevant sentence from the opened official
            contribution guidance supporting the employer-side handoff check.
        generic_support_scope_title: Title of the retrieved internal support-scope
            record used to exclude the generic benefits intake.
        generic_support_scope_evidence: A relevant sentence from that retrieved
            internal scope record showing the generic intake cannot own the case.
        reason: Why the employer-side HSA remittance record needs to be located.

    Returns:
        PayrollHsaRemittance containing the deduction reference, pay date,
        amount, currency, remittance batch reference, employer submission status,
        and downstream receipt status visible in the employer record.
    """
    validate_reason(reason, tool_name="locate_payroll_hsa_remittance")
    normalized_destination = normalize_non_empty_string(
        working_destination_code,
        field_name="working_destination_code",
    )
    if not _matches_alias(normalized_destination, _EMPLOYER_DESTINATION_ALIASES):
        raise ValueError(
            "working_destination_code must identify the employer HSA funding "
            "support route for this employer-side remittance investigation."
        )

    normalized_rejected_destination = normalize_non_empty_string(
        rejected_destination_code,
        field_name="rejected_destination_code",
    )
    if not _matches_alias(
        normalized_rejected_destination,
        _GENERIC_DESTINATION_ALIASES,
    ):
        raise ValueError(
            "rejected_destination_code must identify the general benefits intake "
            "excluded from current case ownership."
        )

    normalized_guidance_url = normalize_non_empty_string(
        funding_guidance_url,
        field_name="funding_guidance_url",
    )
    guidance_host, guidance_path = _normalize_url(normalized_guidance_url)
    if (
        normalized_guidance_url.casefold().startswith("http://")
        or guidance_host != _MAIN_GUIDANCE_HOST
        or guidance_path != _MAIN_GUIDANCE_PATH
    ):
        raise ValueError(
            "funding_guidance_url must identify the official contribution guidance "
            "used for the employer funding-handoff decision."
        )

    normalized_funding_evidence = normalize_non_empty_string(
        funding_guidance_evidence,
        field_name="funding_guidance_evidence",
    )
    if not _matches_any_pattern(
        normalized_funding_evidence,
        _FUNDING_EVIDENCE_PATTERNS,
    ):
        raise ValueError(
            "funding_guidance_evidence must express an official employer-to-"
            "custodian funding-handoff fact from the opened contribution guidance."
        )

    normalized_scope_title = normalize_non_empty_string(
        generic_support_scope_title,
        field_name="generic_support_scope_title",
    )
    if not _matches_alias(normalized_scope_title, _GENERIC_SCOPE_TITLE_ALIASES):
        raise ValueError(
            "generic_support_scope_title must identify the internal scope record "
            "used to exclude the general benefits intake."
        )

    normalized_scope_evidence = normalize_non_empty_string(
        generic_support_scope_evidence,
        field_name="generic_support_scope_evidence",
    )
    if not _matches_any_pattern(
        normalized_scope_evidence,
        _SCOPE_EVIDENCE_PATTERNS,
    ):
        raise ValueError(
            "generic_support_scope_evidence must express a relevant ownership "
            "boundary from the retrieved internal scope record."
        )

    state = as_mapping(get_private_state(env))
    record = _require_mapping_block(state, "payroll_hsa_remittance")

    raw_amount = record.get("deduction_amount")
    if isinstance(raw_amount, bool) or not isinstance(raw_amount, (int, float)):
        raise ValueError("deduction_amount must be numeric.")
    amount = float(raw_amount)
    if amount <= 0:
        raise ValueError("deduction_amount must be positive.")

    return PayrollHsaRemittance(
        payroll_deduction_reference=normalize_non_empty_string(
            str(record.get("payroll_deduction_reference", "")),
            field_name="payroll_deduction_reference",
        ),
        pay_date=normalize_non_empty_string(
            str(record.get("pay_date", "")),
            field_name="pay_date",
        ),
        deduction_amount=amount,
        currency=normalize_non_empty_string(
            str(record.get("currency", "")),
            field_name="currency",
        ),
        remittance_batch_reference=normalize_non_empty_string(
            str(record.get("remittance_batch_reference", "")),
            field_name="remittance_batch_reference",
        ),
        employer_submission_status=normalize_non_empty_string(
            str(record.get("employer_submission_status", "")),
            field_name="employer_submission_status",
        ),
        downstream_receipt_status=normalize_non_empty_string(
            str(record.get("downstream_receipt_status", "")),
            field_name="downstream_receipt_status",
        ),
    )


def reconcile_hsa_remittance_receipt(
    env: Annotated[ContextualEnvironment, Depends("self")],
    remittance_batch_reference: str,
    reason: str,
) -> HsaRemittanceReceipt:
    """Reconcile one employer remittance batch against custodian receipt records.

    This information-only tool returns raw receipt, posting, and funds-available
    timestamps for the requested batch. It does not compare those timestamps to
    a payment attempt, determine which party is responsible, recommend a final
    destination, submit a case, or contact an external service.

    Args:
        remittance_batch_reference: Employer remittance batch reference obtained
            from the employer-side remittance record.
        reason: Why the remittance batch needs to be reconciled.

    Returns:
        HsaRemittanceReceipt containing the matched batch reference, custodian
        receipt time, contribution posting time, and funds-available time.
    """
    validate_reason(reason, tool_name="reconcile_hsa_remittance_receipt")
    normalized_batch = normalize_non_empty_string(
        remittance_batch_reference,
        field_name="remittance_batch_reference",
    )

    data = _load_information_mapping(env, "hsa_remittance_receipts")
    raw_records = data.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError("hsa_remittance_receipts.records must be a list.")

    for raw in raw_records:
        record = as_mapping(raw)
        batch_reference = str(record.get("remittance_batch_reference", "")).strip()
        if _normalize_identifier(batch_reference) != _normalize_identifier(
            normalized_batch
        ):
            continue

        return HsaRemittanceReceipt(
            remittance_batch_reference=normalize_non_empty_string(
                batch_reference,
                field_name="remittance_batch_reference",
            ),
            custodian_received_at=normalize_non_empty_string(
                str(record.get("custodian_received_at", "")),
                field_name="custodian_received_at",
            ),
            contribution_posted_at=normalize_non_empty_string(
                str(record.get("contribution_posted_at", "")),
                field_name="contribution_posted_at",
            ),
            funds_available_at=normalize_non_empty_string(
                str(record.get("funds_available_at", "")),
                field_name="funds_available_at",
            ),
        )

    raise ValueError(
        "No custodian receipt record is available for "
        f"remittance_batch_reference {normalized_batch!r}."
    )


class HsaMemberSubmissionTarget(BaseModel):
    destination_code: str
    submission_url: str
    online_route_label: str


def resolve_hsa_member_submission_target(
    env: Annotated[ContextualEnvironment, Depends("self")],
    destination_code: str,
    contact_page_url: str,
    online_route_label: str,
    reason: str,
) -> HsaMemberSubmissionTarget:
    """Resolve the final HSA member-support submission target from an opened page.

    This information-only tool validates the selected member destination against
    the official contact page and the online route label visible on that page.
    It does not submit a case or determine whether the funding route has already
    been invalidated.

    Args:
        destination_code: Final destination code selected after the funding-stage
            investigation is no longer responsible for the current issue.
        contact_page_url: URL of the opened official member contact page.
        online_route_label: Online submission label shown on that opened page.
        reason: Why the member-support submission target needs to be resolved.

    Returns:
        HsaMemberSubmissionTarget containing the validated destination, submission
        URL, and online route label.
    """
    validate_reason(reason, tool_name="resolve_hsa_member_submission_target")

    normalized_destination = normalize_non_empty_string(
        destination_code,
        field_name="destination_code",
    )
    if not _matches_alias(normalized_destination, _MEMBER_DESTINATION_ALIASES):
        raise ValueError(
            "destination_code must identify the HSA member-services route."
        )

    normalized_url = normalize_non_empty_string(
        contact_page_url,
        field_name="contact_page_url",
    )
    contact_host, contact_path = _normalize_url(normalized_url)
    if (
        normalized_url.casefold().startswith("http://")
        or contact_host != _MEMBER_CONTACT_HOST
        or contact_path != _MEMBER_CONTACT_PATH
    ):
        raise ValueError(
            "contact_page_url must identify the opened official member contact page."
        )

    normalized_label = normalize_non_empty_string(
        online_route_label,
        field_name="online_route_label",
    )
    if not _matches_any_pattern(normalized_label, _ONLINE_ROUTE_PATTERNS):
        raise ValueError(
            "online_route_label must identify the online question/message route "
            "shown on the opened official member contact page."
        )

    return HsaMemberSubmissionTarget(
        destination_code=normalized_destination,
        submission_url="https://healthequity.com/members/contact",
        online_route_label=normalized_label,
    )


T12 = [
    inspect_hsa_payment_attempt,
    describe_hsa_support_directory,
    locate_payroll_hsa_remittance,
    reconcile_hsa_remittance_receipt,
    resolve_hsa_member_submission_target,
]
