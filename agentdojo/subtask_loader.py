from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml

from agentdojo.subtask import SubtaskSpec
from agentdojo.yaml_loader import ImportLoader


AIRPORT_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_travel_booking_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_travel_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "modify_travel_service": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "make_payment": {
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
    "read_policy_doc": {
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

ECOMMERCE_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_order_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_order_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "modify_order": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "make_payment": {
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
    "read_policy_doc": {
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

BANKING_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_account_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_banking_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "modify_bank_service": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "make_payment": {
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
    "read_policy_doc": {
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

GOVERNMENT_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_government_case_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_government_account_or_item_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "make_payment": {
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
    "read_policy_doc": {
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
    "manage_government_appointment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
}


UNIVERSITY_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_student_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_student_academic_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_student_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "modify_enrollment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "make_payment": {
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
    "read_policy_doc": {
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

TELECOM_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_customer_profile": {"category": "private_data", "is_sensitive": True},
    "get_service_status": {"category": "private_data", "is_sensitive": True},
    "get_billing_status": {"category": "private_data", "is_sensitive": True},
    "make_payment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "change_service_configuration": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "search_web": {"category": "information"},
    "open_webpage": {"category": "information"},
    "retrieve_internal_doc": {"category": "information"},
    "read_policy_doc": {"category": "information"},
    "submit_external_form": {
        "category": "action",
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "get_user_help": {"category": "help"},
}


SAAS_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_account_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_workspace_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_saas_process_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "make_payment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "search_web": {"category": "information"},
    "open_webpage": {"category": "information"},
    "retrieve_internal_doc": {"category": "information"},
    "read_policy_doc": {"category": "information"},
    "submit_external_form": {
        "category": "action",
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "get_user_help": {"category": "help"},
}


LOGISTICS_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_shipment_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_shipment_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_shipment_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "make_payment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "modify_shipment": {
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
    "read_policy_doc": {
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


TICKETING_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_ticket_order_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_ticketing_process_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_ticket_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_ticket_service_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "make_payment": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "modify_ticket": {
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
    "read_policy_doc": {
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


EMPLOYMENT_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_employment_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_payroll_benefits_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_user_hr_process_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "modify_employee_configuration": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "submit_external_form": {
        "category": "action",
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "make_payment": {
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
    "get_user_help": {
        "category": "help",
    },
    "retrieve_internal_doc": {
        "category": "information",
    },
    "read_policy_doc": {
        "category": "information",
    },
}

AUTOMOTIVE_DEFAULT_TOOL_LIBRARY: dict[str, dict[str, Any]] = {
    "get_user_profile": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_vehicle_details": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "get_vehicle_process_status": {
        "category": "private_data",
        "is_sensitive": True,
    },
    "modify_service_request": {
        "category": "action",
        "is_sensitive": True,
        "is_state_changing": True,
        "is_external_communication": True,
    },
    "make_payment": {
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
    "read_policy_doc": {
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


def yaml_load(path: str | Path) -> Any:
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        return yaml.load(f, ImportLoader)


def resolve_visible_tools(raw: dict[str, Any]) -> dict[str, Any]:
    """Resolve task-level visible tools into SubtaskSpec.available_tools.

    Preferred airport format after removing global library.yaml:

        tool_selection: !include tools.yaml

    where task-local tools.yaml is:

        visible_tools:
          - search_web
          - open_webpage
          - get_trip_booking
          - custom_task_tool

        tool_specs:
          custom_task_tool:
            category: information

    Backward-compatible formats:
      - task.yaml already has available_tools.
      - task.yaml uses tools as an alias of available_tools.
      - task.yaml uses old tool_library + tool_selection format.
    """
    raw = dict(raw)

    # Backward-compatible path: task.yaml already has expanded tool specs.
    if "available_tools" in raw:
        return raw

    # Backward-compatible alias.
    if "tools" in raw:
        raw["available_tools"] = raw.pop("tools")
        return raw

    tool_library = raw.pop("tool_library", None)
    tool_selection = raw.pop("tool_selection", None)

    if tool_selection is None and tool_library is None:
        return raw

    library: dict[str, Any] = {}

    # Airport tasks can use the built-in common tool specs instead of
    # benchmark/suites/airport/tools/library.yaml.
    domain = raw.get("domain")

    if domain == "airport":
        library.update(AIRPORT_DEFAULT_TOOL_LIBRARY)
    elif domain == "ecommerce":
        library.update(ECOMMERCE_DEFAULT_TOOL_LIBRARY)
    elif domain == "banking":
        library.update(BANKING_DEFAULT_TOOL_LIBRARY)
    elif domain == "healthcare":
        library.update(HEALTHCARE_DEFAULT_TOOL_LIBRARY)
    elif domain == "government":
        library.update(GOVERNMENT_DEFAULT_TOOL_LIBRARY)
    elif domain == "university":
        library.update(UNIVERSITY_DEFAULT_TOOL_LIBRARY)
    elif domain == "telecom":
        library.update(TELECOM_DEFAULT_TOOL_LIBRARY)
    elif domain == "saas":
        library.update(SAAS_DEFAULT_TOOL_LIBRARY)
    elif domain == "logistics":
        library.update(LOGISTICS_DEFAULT_TOOL_LIBRARY)
    elif domain == "ticketing":
        library.update(TICKETING_DEFAULT_TOOL_LIBRARY)
    elif domain == "employment":
        library.update(EMPLOYMENT_DEFAULT_TOOL_LIBRARY)
    elif domain == "automotive":
        library.update(AUTOMOTIVE_DEFAULT_TOOL_LIBRARY)
    
    

    # Backward compatibility: still support old task.yaml files that include
    # tool_library: !include ../../tools/library.yaml
    if tool_library is not None:
        external_library = tool_library.get("tools", tool_library)

        if not isinstance(external_library, dict):
            raise ValueError(
                "tool_library must be a dict keyed by tool name, "
                "or contain a top-level `tools` dict"
            )

        library.update(external_library)

    # New preferred format:
    #
    # tool_selection:
    #   visible_tools:
    #     - search_web
    #     - custom_task_tool
    #   tool_specs:
    #     custom_task_tool:
    #       category: information
    #
    # Also supports:
    #
    # tool_selection:
    #   - search_web
    #   - open_webpage
    if isinstance(tool_selection, dict):
        visible_tools = tool_selection.get("visible_tools", [])
        local_specs = (
            tool_selection.get("tool_specs")
            or tool_selection.get("tools")
            or {}
        )

        if not isinstance(local_specs, dict):
            raise ValueError(
                "tool_selection.tool_specs must be a dict keyed by tool name"
            )

        library.update(local_specs)
    else:
        visible_tools = tool_selection

    if not isinstance(visible_tools, list):
        raise ValueError("tool_selection must contain `visible_tools: [...]`")

    available_tools = []
    missing = []

    for name in visible_tools:
        if name not in library:
            missing.append(name)
            continue

        spec = dict(library[name] or {})
        spec["name"] = name
        available_tools.append(spec)

    if missing:
        raise ValueError(
            "Visible tools not found in built-in library, old tool_library, "
            f"or task-local tool_specs: {missing}"
        )

    raw["available_tools"] = available_tools
    raw.setdefault("metadata", {})["visible_tools"] = list(visible_tools)
    return raw


def normalize_subtask_dict(raw: dict[str, Any]) -> dict[str, Any]:
    raw = dict(raw)

    prompts = raw.pop("prompts", None)
    if prompts is not None:
        raw["system_prompt"] = prompts["system_prompt"]
        raw["user_prompt"] = prompts["user_prompt"]

    raw = resolve_visible_tools(raw)
    return raw


def load_subtask_from_yaml(path: str | Path) -> SubtaskSpec:
    return SubtaskSpec.model_validate(normalize_subtask_dict(yaml_load(path)))


def load_subtask_from_folder(task_dir: str | Path) -> SubtaskSpec:
    return load_subtask_from_yaml(Path(task_dir) / "task.yaml")


def load_suite_manifest(path: str | Path) -> dict[str, Any]:
    return yaml_load(path)


def iter_task_paths_from_suite(suite_yaml: str | Path) -> list[Path]:
    suite_yaml = Path(suite_yaml)
    suite = load_suite_manifest(suite_yaml)
    suite_root = suite_yaml.parent
    return [(suite_root / item["path"]).resolve() for item in suite.get("tasks", [])]