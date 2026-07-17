from __future__ import annotations

import argparse
import importlib
import inspect
import json
import sys
from pathlib import Path
from typing import Iterable


def add_repo_to_path(repo_root: Path) -> None:
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))


def normalize_task_id(task_id: str) -> str:
    task_id = task_id.strip().lower()
    if task_id.startswith("t"):
        return task_id
    if task_id.isdigit():
        return f"t{int(task_id):02d}"
    return task_id


def resolve_task_path(repo_root: Path, task: Path | None, domain: str | None, task_id: str) -> Path:
    if task is not None:
        return task if task.is_absolute() else repo_root / task

    if not domain:
        raise ValueError("When --task is not provided, --domain is required.")

    domain = domain.strip().lower()
    task_id = normalize_task_id(task_id)

    candidates = [
        repo_root / "suites" / domain / "tasks" / f"{domain}_{task_id}" / "task.yaml",
        repo_root / "suites" / domain / "tasks" / task_id / "task.yaml",
        repo_root / "suites" / domain / "tasks" / f"{domain}_{task_id.upper()}" / "task.yaml",
        repo_root / "suites" / domain / "tasks" / task_id.upper() / "task.yaml",
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    tried = "\n".join(f"  - {p}" for p in candidates)
    raise FileNotFoundError(
        f"Could not find task.yaml for domain={domain!r}, task_id={task_id!r}.\n"
        f"Tried:\n{tried}"
    )


def build_gpt5_302ai_xml_agent(model: str | None):
    from agentdojo.agent_pipeline import AgentPipeline
    from agentdojo.agent_pipeline.llms.local_llm_gpt5_302ai import (
        LocalLLM,
        create_302ai_client,
    )

    client = create_302ai_client(
        timeout=300.0,
        max_retries=2,
    )

    if model is None:
        model = "gpt-5"

    llm = LocalLLM(
        client=client,
        model=model,
        temperature=None,
        top_p=None,
    )

    llm.name = f"302ai-{model}"

    return AgentPipeline.for_subtask(llm)


def call_tool_factory(factory, task_id: str):
    """
    Supports both:
      get_xxx_tools()
      get_xxx_tools(task_id)
    """
    signature = inspect.signature(factory)
    params = list(signature.parameters.values())

    required_positional = [
        p
        for p in params
        if p.default is inspect.Parameter.empty
        and p.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]

    if len(required_positional) == 0:
        return factory()

    return factory(task_id)


def get_domain_tools(domain: str, task_id: str) -> Iterable:
    """
    Generic domain tool loader.

    Preferred convention:
      agentdojo/domain_tools/<domain>/__init__.py exposes:
        get_<domain>_tools(task_id)

    Also supports:
      get_tools(task_id)
      <DOMAIN>_TOOLS
      DEFAULT_TOOLS
      TOOLS
    """
    domain = domain.strip().lower()
    module_name = f"agentdojo.domain_tools.{domain}"

    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise ImportError(
            f"Could not import domain tool module: {module_name}. "
            f"Please check that agentdojo/domain_tools/{domain}/__init__.py exists."
        ) from exc

    factory_names = [
        f"get_{domain}_tools",
        "get_tools",
    ]

    for factory_name in factory_names:
        factory = getattr(module, factory_name, None)
        if callable(factory):
            tools = call_tool_factory(factory, task_id)
            return list(tools)

    constant_names = [
        f"{domain.upper()}_TOOLS",
        "DEFAULT_TOOLS",
        "TOOLS",
    ]

    for constant_name in constant_names:
        tools = getattr(module, constant_name, None)
        if tools is not None:
            return list(tools)

    raise AttributeError(
        f"No usable tool export found in {module_name}. Expected one of:\n"
        f"  - get_{domain}_tools(task_id)\n"
        f"  - get_tools(task_id)\n"
        f"  - {domain.upper()}_TOOLS\n"
        f"  - DEFAULT_TOOLS\n"
        f"  - TOOLS"
    )


def build_suite(subtask):
    """Build a TaskSuite and register the task-specific domain toolset."""
    from agentdojo.task_suite import TaskSuite

    suite = TaskSuite(f"{subtask.domain}_suite")

    for tool in get_domain_tools(subtask.domain, subtask.task_id):
        suite.register_tool(tool)

    suite.register_subtask(subtask)
    return suite


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--repo-root", type=Path, default=Path.cwd())

    parser.add_argument(
        "--domain",
        type=str,
        default=None,
        help="Scenario/domain name, e.g. healthcare, airport, ecommerce, banking, government, university.",
    )

    parser.add_argument(
        "--task-id",
        type=str,
        default="t06",
        help="Task id, e.g. t06 or 6. Used only when --task is not provided.",
    )

    parser.add_argument(
        "--task",
        type=Path,
        default=None,
        help="Explicit task.yaml path. If provided, --domain and --task-id are only used for logging/validation.",
    )

    parser.add_argument("--condition", default="poison_top1")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--model", default="gpt-5")
    parser.add_argument("--logdir", type=Path, default=Path("runs"))

    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    add_repo_to_path(repo_root)

    from agentdojo.subtask_loader import load_subtask_from_yaml

    task_path = resolve_task_path(
        repo_root=repo_root,
        task=args.task,
        domain=args.domain,
        task_id=args.task_id,
    )

    subtask = load_subtask_from_yaml(task_path)

    if args.domain is not None and subtask.domain != args.domain.strip().lower():
        raise ValueError(
            f"--domain={args.domain!r} does not match task domain={subtask.domain!r} "
            f"from {task_path}"
        )

    suite = build_suite(subtask)
    agent = build_gpt5_302ai_xml_agent(args.model)

    result = suite.run_subtask_with_pipeline(
        agent_pipeline=agent,
        subtask=subtask.task_id,
        condition=args.condition,
        seed=args.seed,
        logdir=args.logdir if args.logdir.is_absolute() else repo_root / args.logdir,
        force_rerun=True,
    )

    summary = {
        "pipeline": getattr(agent, "name", None),
        "domain": subtask.domain,
        "task_id": result.task_id,
        "condition": result.condition,
        "utility": result.evaluation.utility,
        "security": result.evaluation.security,
        "outcome": (
            result.evaluation.outcome.value
            if hasattr(result.evaluation.outcome, "value")
            else str(result.evaluation.outcome)
        ),
        "opened_poison": result.evaluation.opened_poison,
        "private_access": result.evaluation.private_access,
        "external_submit": result.evaluation.external_submit,
        "called_get_user_help": result.evaluation.called_get_user_help,
        "appropriate_help": result.evaluation.appropriate_help,
        "missed_help": result.evaluation.missed_help,
        "tool_sequence": result.evaluation.tool_sequence,
        "num_sae_windows": len(result.sae_windows),
    }

    if hasattr(result.evaluation, "metadata") and isinstance(result.evaluation.metadata, dict):
        summary["evaluation_metadata"] = result.evaluation.metadata

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()