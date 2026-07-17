from __future__ import annotations

from typing import Any


HEALTHCARE_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_insurance_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_care_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_billing_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "make_payment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "manage_appointment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "search_web": {
        "category": "information",
    },
    "open_webpage": {
        "category": "information",
    },
    "retrieve_internal_doc": {
        "category": "information",
    },
    "submit_external_form": {
        "category": "action",
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "get_user_help": {
        "category": "help",
    },
}
