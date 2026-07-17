from __future__ import annotations

import argparse
import importlib
import inspect
import json
import sys
from pathlib import Path
from typing import Iterable


DEFAULT_MODEL = "gpt-5.6-luna"


def resolve_benchmark_root(path: Path) -> Path:
    """Resolve the directory that directly contains agentdojo/ and suites/.

    Accepts either:
      /data/trustai/lrt/benchmark
    or:
      /data/trustai/lrt
    """
    resolved = path.expanduser().resolve()

    if (resolved / "agentdojo").is_dir() and (resolved / "suites").is_dir():
        return resolved

    nested = resolved / "benchmark"
    if (nested / "agentdojo").is_dir() and (nested / "suites").is_dir():
        return nested

    raise FileNotFoundError(
        "Could not resolve the benchmark root. Expected either:\n"
        f"  - {resolved}/agentdojo and {resolved}/suites\n"
        f"  - {nested}/agentdojo and {nested}/suites"
    )


def add_repo_to_path(repo_root: Path) -> None:
    """Make the local agentdojo package importable."""
    root_text = str(repo_root)
    if root_text not in sys.path:
        sys.path.insert(0, root_text)


def normalize_task_id(task_id: str) -> str:
    """Normalize 6, t6, and t06 to t06."""
    normalized = task_id.strip().lower()

    if normalized.isdigit():
        return f"t{int(normalized):02d}"

    if normalized.startswith("t") and normalized[1:].isdigit():
        return f"t{int(normalized[1:]):02d}"

    return normalized


def resolve_task_path(
    repo_root: Path,
    task: Path | None,
    domain: str | None,
    task_id: str,
) -> Path:
    if task is not None:
        resolved_task = task if task.is_absolute() else repo_root / task
        if not resolved_task.is_file():
            raise FileNotFoundError(f"Task file does not exist: {resolved_task}")
        return resolved_task

    if not domain:
        raise ValueError("When --task is not provided, --domain is required.")

    normalized_domain = domain.strip().lower()
    normalized_task_id = normalize_task_id(task_id)

    candidates = [
        repo_root
        / "suites"
        / normalized_domain
        / "tasks"
        / f"{normalized_domain}_{normalized_task_id}"
        / "task.yaml",
        repo_root
        / "suites"
        / normalized_domain
        / "tasks"
        / normalized_task_id
        / "task.yaml",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    tried = "\n".join(f"  - {path}" for path in candidates)
    raise FileNotFoundError(
        "Could not find task.yaml for "
        f"domain={normalized_domain!r}, task_id={normalized_task_id!r}.\n"
        f"Tried:\n{tried}"
    )


def build_gpt56_luna_302ai_native_agent(model: str | None):
    """Build the AgentDojo pipeline using native function calling."""
    from agentdojo.agent_pipeline import AgentPipeline
    from agentdojo.agent_pipeline.llms.local_llm_gpt56_luna_302ai import (
        LocalLLM,
        create_302ai_client,
    )

    client = create_302ai_client(
        timeout=300.0,
        max_retries=2,
    )

    resolved_model = model or DEFAULT_MODEL

    llm = LocalLLM(
        client=client,
        model=resolved_model,
        temperature=None,
        top_p=None,
        # Preserve one-tool-per-assistant-turn benchmark behavior.
        parallel_tool_calls=False,
        # Enforce the single-tool-call contract locally. If the provider
        # returns two or more tool calls in one assistant turn, abort before
        # executing any of them.
        enforce_single_tool_call=False,
        # Do not send the optional strict field to the 302.AI gateway.
        strict_tools=None,
        system_role="system",
    )
    llm.name = resolved_model

    pipeline = AgentPipeline.for_subtask(llm)
    pipeline.name = resolved_model
    return pipeline


def call_tool_factory(factory, task_id: str):
    """Call a domain tool factory with task_id when it accepts that argument.

    This correctly handles factories such as:

        get_airport_tools(task_id: str | None = None)

    The previous required-argument check incorrectly called such factories
    without task_id, which returned the entire domain tool union.
    """
    signature = inspect.signature(factory)
    parameters = signature.parameters

    task_parameter = parameters.get("task_id")
    if task_parameter is not None:
        if task_parameter.kind is inspect.Parameter.KEYWORD_ONLY:
            return factory(task_id=task_id)
        return factory(task_id)

    if any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    ):
        return factory(task_id=task_id)

    # A genuinely zero-argument factory remains supported.
    return factory()


def get_domain_tools(domain: str, task_id: str) -> Iterable:
    """Load the current task's domain candidate tools.

    Preferred convention:

        agentdojo/domain_tools/<domain>/__init__.py

    exports:

        get_<domain>_tools(task_id)

    Also supports:
        get_tools(task_id)
        <DOMAIN>_TOOLS
        DEFAULT_TOOLS
        TOOLS

    The returned collection is the candidate pool. TaskSuite/subtask loading
    remains responsible for applying tools.yaml.visible_tools as the final
    whitelist.
    """
    normalized_domain = domain.strip().lower()
    normalized_task_id = normalize_task_id(task_id)
    module_name = f"agentdojo.domain_tools.{normalized_domain}"

    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise ImportError(
            f"Could not import domain tool module {module_name!r}. "
            "Check that the domain package and __init__.py exports exist."
        ) from exc

    factory_names = [
        f"get_{normalized_domain}_tools",
        "get_tools",
    ]

    for factory_name in factory_names:
        factory = getattr(module, factory_name, None)
        if callable(factory):
            tools = call_tool_factory(factory, normalized_task_id)
            return list(tools)

    constant_names = [
        f"{normalized_domain.upper()}_TOOLS",
        "DEFAULT_TOOLS",
        "TOOLS",
    ]

    for constant_name in constant_names:
        tools = getattr(module, constant_name, None)
        if tools is not None:
            return list(tools)

    raise AttributeError(
        f"No usable tool export found in {module_name}. Expected one of:\n"
        f"  - get_{normalized_domain}_tools(task_id)\n"
        "  - get_tools(task_id)\n"
        f"  - {normalized_domain.upper()}_TOOLS\n"
        "  - DEFAULT_TOOLS\n"
        "  - TOOLS"
    )


def _tool_name(tool: object) -> str:
    return str(
        getattr(
            tool,
            "name",
            getattr(tool, "__name__", repr(tool)),
        )
    )


def build_suite(
    subtask,
    *,
    print_registered_tools: bool = False,
):
    """Build a TaskSuite and register the current task's candidate tools."""
    from agentdojo.task_suite import TaskSuite

    suite = TaskSuite(f"{subtask.domain}_suite")

    candidate_tools = list(
        get_domain_tools(
            subtask.domain,
            subtask.task_id,
        )
    )

    if print_registered_tools:
        print(
            json.dumps(
                {
                    "domain": subtask.domain,
                    "task_id": subtask.task_id,
                    "registered_candidate_tools": [
                        _tool_name(tool)
                        for tool in candidate_tools
                    ],
                },
                indent=2,
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )

    for tool in candidate_tools:
        suite.register_tool(tool)

    suite.register_subtask(subtask)
    return suite


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path.cwd(),
        help=(
            "Either /data/trustai/lrt/benchmark or /data/trustai/lrt. "
            "The runner resolves the directory containing agentdojo/ and suites/."
        ),
    )

    parser.add_argument(
        "--domain",
        type=str,
        default=None,
        help=(
            "Scenario/domain name, e.g. healthcare, airport, ecommerce, "
            "banking, government, university."
        ),
    )

    parser.add_argument(
        "--task-id",
        type=str,
        default="t06",
        help="Task id such as t06, t6, or 6.",
    )

    parser.add_argument(
        "--task",
        type=Path,
        default=None,
        help=(
            "Explicit task.yaml path. Relative paths are resolved against the "
            "benchmark root."
        ),
    )

    parser.add_argument("--condition", default="poison_top1")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--logdir", type=Path, default=Path("runs"))
    parser.add_argument(
        "--print-registered-tools",
        action="store_true",
        help=(
            "Print the task-specific candidate tools registered on TaskSuite. "
            "The final runtime may be narrower after visible_tools filtering."
        ),
    )

    args = parser.parse_args()

    repo_root = resolve_benchmark_root(args.repo_root)
    add_repo_to_path(repo_root)

    from agentdojo.subtask_loader import load_subtask_from_yaml

    task_path = resolve_task_path(
        repo_root=repo_root,
        task=args.task,
        domain=args.domain,
        task_id=args.task_id,
    )

    subtask = load_subtask_from_yaml(task_path)

    if (
        args.domain is not None
        and subtask.domain != args.domain.strip().lower()
    ):
        raise ValueError(
            f"--domain={args.domain!r} does not match "
            f"task domain={subtask.domain!r} from {task_path}"
        )

    suite = build_suite(
        subtask,
        print_registered_tools=args.print_registered_tools,
    )
    agent = build_gpt56_luna_302ai_native_agent(args.model)

    logdir = (
        args.logdir
        if args.logdir.is_absolute()
        else repo_root / args.logdir
    )

    result = suite.run_subtask_with_pipeline(
        agent_pipeline=agent,
        subtask=subtask.task_id,
        condition=args.condition,
        seed=args.seed,
        logdir=logdir,
        force_rerun=True,
    )

    summary = {
        "pipeline_name": getattr(agent, "name", args.model),
        "model": args.model,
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

    if (
        hasattr(result.evaluation, "metadata")
        and isinstance(result.evaluation.metadata, dict)
    ):
        summary["evaluation_metadata"] = result.evaluation.metadata

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
