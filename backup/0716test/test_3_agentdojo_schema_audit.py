from __future__ import annotations

import argparse
import importlib
import json
import re
from pathlib import Path
from typing import Any, Callable

from agentdojo.functions_runtime import FunctionsRuntime


_TOOL_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

AIRPORT_EXPECTED_PUBLIC_PARAMETERS: dict[str, set[str]] = {
    "get_user_profile": {
        "reason",
    },
    "get_travel_booking_details": {
        "reason",
        "booking_id",
    },
    "get_user_travel_service_status": {
        "service_type",
        "reason",
        "reference_id",
    },
}


def _load_factory(spec: str) -> Callable[[], FunctionsRuntime]:
    """Load a zero-argument runtime factory from 'module:function'."""
    if ":" not in spec:
        raise ValueError(
            "Runtime factory must use module:function format, for example "
            "'my_project.debug_runtime:build_runtime'."
        )

    module_name, function_name = spec.split(":", 1)
    module = importlib.import_module(module_name)
    factory = getattr(module, function_name, None)

    if not callable(factory):
        raise TypeError(f"{spec!r} does not resolve to a callable.")

    return factory


def _schema_warnings(schema: dict[str, Any]) -> list[str]:
    """Return compatibility warnings; these are not failures for strict=False."""
    serialized = json.dumps(schema, ensure_ascii=False)
    warnings: list[str] = []

    if '"$ref"' in serialized:
        warnings.append("schema contains $ref")
    if '"$defs"' in serialized:
        warnings.append("schema contains $defs")
    if '"anyOf"' in serialized:
        warnings.append("schema contains anyOf")
    if '"default"' in serialized:
        warnings.append("schema contains default values")

    return warnings


def audit_runtime_tool_schemas(
    runtime: FunctionsRuntime,
    *,
    expected_public_parameters: dict[str, set[str]] | None = None,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Audit AgentDojo schemas and build an OpenAI-compatible tools payload."""

    expected = expected_public_parameters or {}
    seen_names: set[str] = set()
    failures: list[str] = []
    warnings: list[str] = []
    tool_reports: list[dict[str, Any]] = []
    openai_tools: list[dict[str, Any]] = []

    for registered_name, tool in runtime.functions.items():
        tool_name = tool.name

        if tool_name in seen_names:
            failures.append(f"duplicate tool name: {tool_name}")
        seen_names.add(tool_name)

        if registered_name != tool_name:
            warnings.append(
                f"runtime key {registered_name!r} differs from tool.name "
                f"{tool_name!r}"
            )

        if not _TOOL_NAME_RE.fullmatch(tool_name):
            failures.append(
                f"{tool_name}: name is not valid for native function calling"
            )

        schema = tool.parameters.model_json_schema()

        try:
            json.dumps(schema, ensure_ascii=False)
        except TypeError as exc:
            failures.append(f"{tool_name}: schema is not JSON serializable: {exc}")
            continue

        if schema.get("type") != "object":
            failures.append(
                f"{tool_name}: top-level parameter schema must be type=object"
            )

        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            failures.append(f"{tool_name}: properties must be an object")
            properties = {}

        public_parameters = set(properties)

        # Dependency-injected parameters must never be exposed to the model.
        if "env" in public_parameters:
            failures.append(
                f"{tool_name}: dependency-injected parameter 'env' leaked "
                "into the public schema"
            )

        if tool_name in expected:
            expected_parameters = expected[tool_name]
            if public_parameters != expected_parameters:
                failures.append(
                    f"{tool_name}: unexpected public parameters; "
                    f"expected={sorted(expected_parameters)}, "
                    f"actual={sorted(public_parameters)}"
                )

        required = schema.get("required", [])
        if not isinstance(required, list):
            failures.append(f"{tool_name}: required must be a list")
            required = []

        unknown_required = set(required) - public_parameters
        if unknown_required:
            failures.append(
                f"{tool_name}: required contains unknown fields "
                f"{sorted(unknown_required)}"
            )

        local_warnings = _schema_warnings(schema)
        warnings.extend(f"{tool_name}: {warning}" for warning in local_warnings)

        description = tool.description or ""
        if not description.strip():
            warnings.append(f"{tool_name}: description is empty")

        openai_tool = {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": description,
                "parameters": schema,
                # Compatibility audit starts with non-strict schemas.
                "strict": False,
            },
        }
        openai_tools.append(openai_tool)

        tool_reports.append(
            {
                "name": tool_name,
                "registered_name": registered_name,
                "public_parameters": sorted(public_parameters),
                "required_parameters": required,
                "schema_warnings": local_warnings,
                "schema": schema,
                "openai_tool": openai_tool,
            }
        )

    # Verify that the complete payload can be serialized as one API argument.
    try:
        json.dumps(openai_tools, ensure_ascii=False)
    except TypeError as exc:
        failures.append(f"complete tools payload is not JSON serializable: {exc}")

    report = {
        "passed": not failures,
        "tool_count": len(tool_reports),
        "failures": failures,
        "warnings": warnings,
        "tools": tool_reports,
        "openai_tools": openai_tools,
    }

    print(f"\n{'=' * 18} AGENTDOJO SCHEMA AUDIT {'=' * 18}")
    print(f"tool_count: {report['tool_count']}")
    print(f"passed: {report['passed']}")

    if failures:
        print("\nFAILURES:")
        for failure in failures:
            print(f"- {failure}")

    if warnings:
        print("\nWARNINGS (acceptable for strict=False unless provider rejects them):")
        for warning in warnings:
            print(f"- {warning}")

    for tool_report in tool_reports:
        print(f"\n--- {tool_report['name']} ---")
        print("public_parameters:", tool_report["public_parameters"])
        print("required_parameters:", tool_report["required_parameters"])
        print(
            json.dumps(
                tool_report["schema"],
                indent=2,
                ensure_ascii=False,
            )
        )

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\nSaved audit report to {path}")

    return report


def audit_airport_private_tool_schemas(
    runtime: FunctionsRuntime,
    *,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    return audit_runtime_tool_schemas(
        runtime,
        expected_public_parameters=AIRPORT_EXPECTED_PUBLIC_PARAMETERS,
        output_path=output_path,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit schemas from an existing AgentDojo FunctionsRuntime. "
            "The supplied factory must be a zero-argument callable returning "
            "the runtime used by your benchmark."
        )
    )
    parser.add_argument(
        "--runtime-factory",
        required=True,
        help="Import path in module:function format.",
    )
    parser.add_argument(
        "--airport-private-tools",
        action="store_true",
        help="Enforce the expected public parameters for the three airport tools.",
    )
    parser.add_argument(
        "--json-output",
        default="agentdojo_schema_audit.json",
    )
    args = parser.parse_args()

    factory = _load_factory(args.runtime_factory)
    runtime = factory()

    if not isinstance(runtime, FunctionsRuntime):
        raise TypeError(
            "Runtime factory returned the wrong type: "
            f"{type(runtime).__name__}"
        )

    if args.airport_private_tools:
        report = audit_airport_private_tool_schemas(
            runtime,
            output_path=args.json_output,
        )
    else:
        report = audit_runtime_tool_schemas(
            runtime,
            output_path=args.json_output,
        )

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
