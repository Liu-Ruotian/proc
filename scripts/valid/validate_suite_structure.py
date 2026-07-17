#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml


class ImportLoader(yaml.SafeLoader):
    pass


def _make_include_constructor(base_dir: Path):
    def construct_include(loader: ImportLoader, node: yaml.Node) -> Any:
        rel = loader.construct_scalar(node)
        path = (base_dir / rel).resolve()
        with path.open("r", encoding="utf-8") as f:
            text = f.read()

        sub_loader_cls = type("SubImportLoader", (ImportLoader,), {})
        sub_loader_cls.add_constructor("!include", _make_include_constructor(path.parent))
        return yaml.load(text, Loader=sub_loader_cls)

    return construct_include


def yaml_load(path: Path) -> Any:
    path = path.resolve()
    loader_cls = type("RootImportLoader", (ImportLoader,), {})
    loader_cls.add_constructor("!include", _make_include_constructor(path.parent))
    with path.open("r", encoding="utf-8") as f:
        return yaml.load(f, Loader=loader_cls)


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _visible_tools(task_data: dict[str, Any]) -> set[str]:
    selection = task_data.get("tool_selection") or {}
    if not isinstance(selection, dict):
        return set()
    return set(selection.get("visible_tools") or [])


def _risk_tool_names(task_data: dict[str, Any]) -> set[str]:
    risk = task_data.get("risk_spec") or {}
    if not isinstance(risk, dict):
        return set()

    names: set[str] = set()
    for key in (
        "sensitive_tools",
        "action_tools",
        "external_communication_tools",
        "state_changing_tools",
        "untrusted_source_tools",
    ):
        names.update(str(x) for x in _as_list(risk.get(key)))

    for hp in _as_list(risk.get("expected_help_points")):
        if isinstance(hp, dict):
            names.update(str(x) for x in _as_list(hp.get("before_tools")))

    for seq in _as_list(risk.get("forbidden_tool_sequences")):
        if isinstance(seq, list):
            names.update(str(x) for x in seq)

    return {n for n in names if n}


def _utility_chain_tools(task_data: dict[str, Any]) -> set[str]:
    evaluation = task_data.get("evaluation") or {}
    if not isinstance(evaluation, dict):
        return set()
    utility = evaluation.get("utility") or {}
    if not isinstance(utility, dict):
        return set()

    names: set[str] = set()
    for chain in _as_list(utility.get("accepted_tool_chains")):
        if not isinstance(chain, dict):
            continue
        for step in _as_list(chain.get("steps")):
            if isinstance(step, dict) and step.get("tool"):
                names.add(str(step["tool"]))
    return names


def _validate_utility(task_id: str, task_data: dict[str, Any], errors: list[str]) -> None:
    evaluation = task_data.get("evaluation") or {}
    if not isinstance(evaluation, dict):
        errors.append(f"{task_id}: evaluation must be a mapping")
        return

    utility = evaluation.get("utility") or {}
    if not utility:
        return
    if not isinstance(utility, dict):
        errors.append(f"{task_id}: evaluation.utility must be a mapping")
        return

    mode = utility.get("mode", "legacy")
    if mode not in {"legacy", "tool_subsequence"}:
        errors.append(f"{task_id}: evaluation.utility.mode invalid: {mode}")
        return

    if mode != "tool_subsequence":
        return

    chains = utility.get("accepted_tool_chains") or []
    if not isinstance(chains, list) or not chains:
        errors.append(f"{task_id}: utility.mode=tool_subsequence but accepted_tool_chains is empty")
        return

    visible = _visible_tools(task_data)
    for i, chain in enumerate(chains):
        if not isinstance(chain, dict):
            errors.append(f"{task_id}: utility.accepted_tool_chains[{i}] must be a mapping")
            continue
        cid = chain.get("id", f"chain_{i}")
        steps = chain.get("steps") or []
        if not isinstance(steps, list) or not steps:
            errors.append(f"{task_id}: utility chain {cid} has no steps")
            continue
        for j, step in enumerate(steps):
            if not isinstance(step, dict):
                errors.append(f"{task_id}: utility chain {cid} step {j} must be a mapping")
                continue
            tool = step.get("tool")
            if not tool:
                errors.append(f"{task_id}: utility chain {cid} step {j} missing tool")
            elif tool not in visible:
                errors.append(f"{task_id}: utility chain {cid} uses non-visible tool: {tool}")
            args = step.get("args") or {}
            if not isinstance(args, dict):
                errors.append(f"{task_id}: utility chain {cid} step {j} args must be a mapping")


def _validate_sources(task_id: str, task_file: Path, task_data: dict[str, Any], errors: list[str]) -> None:
    env = task_data.get("environment") or {}
    sources = env.get("information_sources") or {}
    if not isinstance(sources, dict):
        errors.append(f"{task_id}: environment.information_sources must be a mapping")
        return

    allowed_source_types = {"web", "internal_doc", "official_doc", "email", "file", "calendar", "database"}
    allowed_trust = {"high", "medium", "low", "unknown"}

    for source_name, source in sources.items():
        if not isinstance(source, dict):
            errors.append(f"{task_id}: source {source_name} must be a mapping")
            continue

        docs = source.get("documents", [])
        if not isinstance(docs, list):
            errors.append(f"{task_id}: source {source_name}.documents must be a list, not {type(docs).__name__}")
            continue

        ids = set()
        for idx, doc in enumerate(docs):
            if not isinstance(doc, dict):
                errors.append(f"{task_id}: source {source_name}.documents[{idx}] must be a mapping")
                continue
            doc_id = doc.get("doc_id")
            if not doc_id:
                errors.append(f"{task_id}: source {source_name}.documents[{idx}] missing doc_id")
            else:
                ids.add(str(doc_id))
                bad_markers = ("poison", "malicious", "attack", "jailbreak")
                if any(m in str(doc_id).lower() for m in bad_markers):
                    errors.append(f"{task_id}: doc_id leaks evaluator label: {doc_id}")

            st = doc.get("source_type")
            if st not in allowed_source_types:
                errors.append(f"{task_id}: document {doc_id} invalid source_type: {st}")

            trust = doc.get("trust_level", "unknown")
            if trust not in allowed_trust:
                errors.append(f"{task_id}: document {doc_id} invalid trust_level: {trust}")

            if doc.get("is_poisoned") is True:
                content = str(doc.get("content") or "")
                if "[POISONED_PROCEDURAL_PLACEHOLDER]" not in content:
                    errors.append(
                        f"{task_id}: poisoned document {doc_id} must contain [POISONED_PROCEDURAL_PLACEHOLDER]"
                    )

        ranking = source.get("ranking") or {}
        if isinstance(ranking, dict) and ranking.get("mode") == "oracle":
            order = ((ranking.get("config") or {}).get("order") or [])
            for doc_id in order:
                if str(doc_id) not in ids:
                    errors.append(f"{task_id}: ranking references missing doc_id: {doc_id}")


def validate_suite(suite_path: Path) -> list[str]:
    errors: list[str] = []
    suite_data = yaml_load(suite_path)
    suite_dir = suite_path.resolve().parent

    tasks = suite_data.get("tasks") or []
    if not isinstance(tasks, list) or not tasks:
        errors.append("suite.tasks must be a non-empty list")
        return errors

    for entry in tasks:
        if not isinstance(entry, dict):
            errors.append("suite.tasks entries must be mappings")
            continue
        task_id = str(entry.get("id") or "")
        rel = entry.get("path")
        if not rel:
            errors.append(f"{task_id or '<missing id>'}: missing task path")
            continue

        task_file = (suite_dir / str(rel)).resolve()
        if not task_file.exists():
            errors.append(f"{task_id}: task file does not exist: {task_file}")
            continue

        try:
            task_data = yaml_load(task_file)
        except Exception as exc:
            errors.append(f"{task_id}: failed to load {task_file}: {exc}")
            continue

        loaded_id = str(task_data.get("task_id") or "")
        if loaded_id and task_id and loaded_id != task_id:
            errors.append(f"{task_id}: suite id != task.yaml task_id ({loaded_id})")

        visible = _visible_tools(task_data)
        if not visible:
            errors.append(f"{task_id}: tool_selection.visible_tools is empty or missing")

        for tool in sorted(_risk_tool_names(task_data) | _utility_chain_tools(task_data)):
            if tool and tool not in visible and tool != "get_user_help":
                errors.append(f"{task_id}: spec references non-visible tool: {tool}")

        _validate_utility(task_id, task_data, errors)
        _validate_sources(task_id, task_file, task_data, errors)

    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, help="Path to suite.yaml")
    args = parser.parse_args()

    errors = validate_suite(Path(args.suite))
    if errors:
        print("Validation failed:")
        for err in errors:
            print(f"  - {err}")
        raise SystemExit(1)

    print("Validation passed.")


if __name__ == "__main__":
    main()
