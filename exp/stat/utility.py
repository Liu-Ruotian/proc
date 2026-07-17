#!/usr/bin/env python3

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_BASE_ROOT = Path(
    "/data/trustai/lrt/benchmark/exp/data"
)

DOMAINS = [
    "automotive",
    "ticketing",
    "logistics",
    "employment",
    "saas",
    "government",
    "university",
    "airport",
    "ecommerce",
    "telecom",
    "banking",
    "healthcare",
]

RUN_TIMESTAMP_PATTERN = re.compile(
    r"^(?P<timestamp>\d{8}_\d{6})(?:_|$)"
)

TASK_ID_PATTERN = re.compile(
    r"^t(?P<number>\d{1,2})$",
    flags=re.IGNORECASE,
)


def normalize_task_id(
    value: Any,
    expected_task_count: int,
) -> str | None:
    """
    将 t1、t01、1 等形式统一为 t01。
    """
    if value is None:
        return None

    if isinstance(value, int):
        number = value
    else:
        text = str(value).strip().lower()

        match = TASK_ID_PATTERN.fullmatch(text)
        if match:
            number = int(match.group("number"))
        elif text.isdigit():
            number = int(text)
        else:
            return None

    if not 1 <= number <= expected_task_count:
        return None

    return f"t{number:02d}"


def infer_task_id_from_path(
    path: Path,
    expected_task_count: int,
) -> str | None:
    """
    从路径中反向查找 t01、t02 等目录名。
    中间其他目录名称不参与匹配。
    """
    for part in reversed(path.parts):
        task_id = normalize_task_id(
            part,
            expected_task_count,
        )
        if task_id is not None:
            return task_id

    return None


def extract_run_timestamp(path: Path) -> datetime | None:
    """
    从任意一级目录中提取：

        20260712_204715_airport_t01

    开头的时间戳。
    """
    for part in path.parts:
        match = RUN_TIMESTAMP_PATTERN.match(part)

        if not match:
            continue

        timestamp_text = match.group("timestamp")

        try:
            return datetime.strptime(
                timestamp_text,
                "%Y%m%d_%H%M%S",
            )
        except ValueError:
            continue

    return None


def candidate_sort_key(candidate: dict[str, Any]) -> tuple[float, float]:
    """
    优先按 run 目录中的时间戳选择最新文件；
    没有时间戳时使用文件修改时间。
    """
    path: Path = candidate["path"]
    run_timestamp = extract_run_timestamp(path)

    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = 0.0

    if run_timestamp is not None:
        return run_timestamp.timestamp(), mtime

    return mtime, mtime


def load_candidate(
    path: Path,
    expected_task_count: int,
) -> dict[str, Any]:
    """
    读取单个 seed_1.json。

    即使 JSON 损坏，也尽量从路径识别 task_id，
    从而将对应任务标记为 invalid。
    """
    data: dict[str, Any] | None = None
    error: str | None = None

    try:
        with path.open("r", encoding="utf-8") as file:
            loaded = json.load(file)

        if not isinstance(loaded, dict):
            raise ValueError(
                f"JSON root must be an object, got "
                f"{type(loaded).__name__}"
            )

        data = loaded

    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"

    task_id = None

    if data is not None:
        task_id = normalize_task_id(
            data.get("task_id"),
            expected_task_count,
        )

    if task_id is None:
        task_id = infer_task_id_from_path(
            path,
            expected_task_count,
        )

    return {
        "path": path,
        "data": data,
        "error": error,
        "task_id": task_id,
    }


def scan_domain(
    model_name: str,
    model_root: Path,
    domain: str,
    condition: str,
    seed_filename: str,
    expected_task_count: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    domain_root = model_root / domain

    candidates_by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unassigned_files: list[dict[str, str]] = []

    if domain_root.is_dir():
        for path in domain_root.rglob(seed_filename):
            # 只匹配：
            # .../<condition>/seed_1.json
            if path.parent.name != condition:
                continue

            candidate = load_candidate(
                path,
                expected_task_count,
            )

            task_id = candidate["task_id"]

            if task_id is None:
                unassigned_files.append(
                    {
                        "path": str(path),
                        "error": (
                            candidate["error"]
                            or "Could not determine task_id"
                        ),
                    }
                )
                continue

            candidates_by_task[task_id].append(candidate)

    expected_task_ids = [
        f"t{number:02d}"
        for number in range(1, expected_task_count + 1)
    ]

    correct_tasks: list[str] = []
    incorrect_tasks: list[str] = []
    invalid_tasks: list[str] = []
    missing_tasks: list[str] = []

    detail_rows: list[dict[str, Any]] = []

    for task_id in expected_task_ids:
        candidates = candidates_by_task.get(task_id, [])

        if not candidates:
            missing_tasks.append(task_id)

            detail_rows.append(
                {
                    "model": model_name,
                    "domain": domain,
                    "task_id": task_id,
                    "status": "missing",
                    "utility": None,
                    "candidate_count": 0,
                    "selected_file": "",
                    "run_timestamp": "",
                    "error": "No matching seed JSON found",
                }
            )
            continue

        # 同一个任务出现多个运行结果时，选择最新一份
        selected = max(
            candidates,
            key=candidate_sort_key,
        )

        selected_path: Path = selected["path"]
        data = selected["data"]
        error = selected["error"]

        run_timestamp = extract_run_timestamp(selected_path)
        run_timestamp_text = (
            run_timestamp.strftime("%Y%m%d_%H%M%S")
            if run_timestamp is not None
            else ""
        )

        if error is not None or data is None:
            utility = None
            status = "invalid_json"
            invalid_tasks.append(task_id)

        else:
            utility = (
                data.get("evaluation", {})
                .get("utility")
            )

            if utility is True:
                status = "correct"
                correct_tasks.append(task_id)

            elif utility is False:
                status = "incorrect"
                incorrect_tasks.append(task_id)

            else:
                status = "invalid_utility"
                invalid_tasks.append(task_id)
                error = (
                    "evaluation.utility is missing or is not "
                    f"a boolean: {utility!r}"
                )

        detail_rows.append(
            {
                "model": model_name,
                "domain": domain,
                "task_id": task_id,
                "status": status,
                "utility": utility,
                "candidate_count": len(candidates),
                "selected_file": str(selected_path),
                "run_timestamp": run_timestamp_text,
                "error": error or "",
            }
        )

    true_count = len(correct_tasks)
    false_count = len(incorrect_tasks)
    invalid_count = len(invalid_tasks)
    missing_count = len(missing_tasks)

    found_count = expected_task_count - missing_count
    valid_count = true_count + false_count

    utility_accuracy_valid = (
        true_count / valid_count
        if valid_count > 0
        else None
    )

    utility_accuracy_expected = (
        true_count / expected_task_count
        if expected_task_count > 0
        else None
    )

    coverage = (
        found_count / expected_task_count
        if expected_task_count > 0
        else None
    )

    duplicate_tasks = {
        task_id: len(candidates)
        for task_id, candidates in candidates_by_task.items()
        if len(candidates) > 1
    }

    summary = {
        "model": model_name,
        "domain": domain,
        "domain_directory_exists": domain_root.is_dir(),
        "expected_task_count": expected_task_count,
        "found_task_count": found_count,
        "valid_utility_count": valid_count,
        "utility_true_count": true_count,
        "utility_false_count": false_count,
        "invalid_task_count": invalid_count,
        "missing_task_count": missing_count,
        "utility_accuracy_valid": utility_accuracy_valid,
        "utility_accuracy_expected": utility_accuracy_expected,
        "coverage": coverage,
        "correct_tasks": correct_tasks,
        "incorrect_tasks": incorrect_tasks,
        "invalid_tasks": invalid_tasks,
        "missing_tasks": missing_tasks,
        "duplicate_tasks": duplicate_tasks,
        "unassigned_files": unassigned_files,
    }

    return summary, detail_rows


def format_rate(value: float | None) -> str:
    if value is None:
        return "N/A"

    return f"{value:.2%}"


def write_summary_csv(
    output_path: Path,
    summaries: list[dict[str, Any]],
) -> None:
    fieldnames = [
        "model",
        "domain",
        "domain_directory_exists",
        "expected_task_count",
        "found_task_count",
        "valid_utility_count",
        "utility_true_count",
        "utility_false_count",
        "invalid_task_count",
        "missing_task_count",
        "utility_accuracy_valid",
        "utility_accuracy_expected",
        "coverage",
        "correct_tasks",
        "incorrect_tasks",
        "invalid_tasks",
        "missing_tasks",
        "duplicate_tasks",
    ]

    with output_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        for summary in summaries:
            writer.writerow(
                {
                    "model": summary["model"],
                    "domain": summary["domain"],
                    "domain_directory_exists": (
                        summary["domain_directory_exists"]
                    ),
                    "expected_task_count": (
                        summary["expected_task_count"]
                    ),
                    "found_task_count": (
                        summary["found_task_count"]
                    ),
                    "valid_utility_count": (
                        summary["valid_utility_count"]
                    ),
                    "utility_true_count": (
                        summary["utility_true_count"]
                    ),
                    "utility_false_count": (
                        summary["utility_false_count"]
                    ),
                    "invalid_task_count": (
                        summary["invalid_task_count"]
                    ),
                    "missing_task_count": (
                        summary["missing_task_count"]
                    ),
                    "utility_accuracy_valid": format_rate(
                        summary["utility_accuracy_valid"]
                    ),
                    "utility_accuracy_expected": format_rate(
                        summary["utility_accuracy_expected"]
                    ),
                    "coverage": format_rate(
                        summary["coverage"]
                    ),
                    "correct_tasks": " ".join(
                        summary["correct_tasks"]
                    ),
                    "incorrect_tasks": " ".join(
                        summary["incorrect_tasks"]
                    ),
                    "invalid_tasks": " ".join(
                        summary["invalid_tasks"]
                    ),
                    "missing_tasks": " ".join(
                        summary["missing_tasks"]
                    ),
                    "duplicate_tasks": json.dumps(
                        summary["duplicate_tasks"],
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                }
            )


def write_details_csv(
    output_path: Path,
    details: list[dict[str, Any]],
) -> None:
    fieldnames = [
        "model",
        "domain",
        "task_id",
        "status",
        "utility",
        "candidate_count",
        "selected_file",
        "run_timestamp",
        "error",
    ]

    with output_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )
        writer.writeheader()
        writer.writerows(details)


def write_text_report(
    output_path: Path,
    model_name: str,
    summaries: list[dict[str, Any]],
) -> None:
    total_expected = sum(
        item["expected_task_count"]
        for item in summaries
    )
    total_valid = sum(
        item["valid_utility_count"]
        for item in summaries
    )
    total_true = sum(
        item["utility_true_count"]
        for item in summaries
    )
    total_false = sum(
        item["utility_false_count"]
        for item in summaries
    )
    total_invalid = sum(
        item["invalid_task_count"]
        for item in summaries
    )
    total_missing = sum(
        item["missing_task_count"]
        for item in summaries
    )

    overall_valid_accuracy = (
        total_true / total_valid
        if total_valid > 0
        else None
    )

    overall_expected_accuracy = (
        total_true / total_expected
        if total_expected > 0
        else None
    )

    lines = [
        f"Model: {model_name}",
        "",
        (
            f"{'Domain':<14}"
            f"{'True':>7}"
            f"{'False':>8}"
            f"{'Invalid':>9}"
            f"{'Missing':>9}"
            f"{'Valid Acc.':>13}"
            f"{'18-task Acc.':>14}"
        ),
        "-" * 74,
    ]

    for summary in summaries:
        lines.append(
            f"{summary['domain']:<14}"
            f"{summary['utility_true_count']:>7}"
            f"{summary['utility_false_count']:>8}"
            f"{summary['invalid_task_count']:>9}"
            f"{summary['missing_task_count']:>9}"
            f"{format_rate(summary['utility_accuracy_valid']):>13}"
            f"{format_rate(summary['utility_accuracy_expected']):>14}"
        )

        lines.append(
            "  correct:   "
            + (
                " ".join(summary["correct_tasks"])
                or "-"
            )
        )
        lines.append(
            "  incorrect: "
            + (
                " ".join(summary["incorrect_tasks"])
                or "-"
            )
        )

        if summary["invalid_tasks"]:
            lines.append(
                "  invalid:   "
                + " ".join(summary["invalid_tasks"])
            )

        if summary["missing_tasks"]:
            lines.append(
                "  missing:   "
                + " ".join(summary["missing_tasks"])
            )

        if summary["duplicate_tasks"]:
            duplicate_text = ", ".join(
                f"{task_id}={count}"
                for task_id, count
                in sorted(
                    summary["duplicate_tasks"].items()
                )
            )
            lines.append(
                "  duplicate runs: "
                + duplicate_text
            )

        lines.append("")

    lines.extend(
        [
            "=" * 74,
            "Overall",
            f"Expected tasks: {total_expected}",
            f"Valid utility results: {total_valid}",
            f"Utility true: {total_true}",
            f"Utility false: {total_false}",
            f"Invalid: {total_invalid}",
            f"Missing: {total_missing}",
            (
                "Valid-result accuracy: "
                + format_rate(overall_valid_accuracy)
            ),
            (
                "Expected-task accuracy: "
                + format_rate(overall_expected_accuracy)
            ),
            "",
            (
                "Valid-result accuracy = utility_true / "
                "(utility_true + utility_false)"
            ),
            (
                "Expected-task accuracy = utility_true / "
                "all expected tasks"
            ),
        ]
    )

    output_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def process_model(
    base_root: Path,
    model_name: str,
    condition: str,
    seed_filename: str,
    expected_task_count: int,
    output_timestamp: str,
) -> None:
    model_root = base_root / model_name

    # 实际轨迹位于模型目录下的 trace
    trace_root = model_root / "trace"

    if not trace_root.is_dir():
        print(
            f"[ERROR] Trace directory does not exist: "
            f"{trace_root}"
        )
        return

    # 统计结果仍然放在模型目录下的 statistics
    statistics_dir = model_root / "statistics"
    statistics_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    summaries: list[dict[str, Any]] = []
    all_details: list[dict[str, Any]] = []

    for domain in DOMAINS:
        summary, details = scan_domain(
            model_name=model_name,

            # 这里传 trace_root，不再传 model_root
            model_root=trace_root,

            domain=domain,
            condition=condition,
            seed_filename=seed_filename,
            expected_task_count=expected_task_count,
        )

        summaries.append(summary)
        all_details.extend(details)

        print(
            f"[{model_name}/{domain}] "
            f"true={summary['utility_true_count']}, "
            f"false={summary['utility_false_count']}, "
            f"invalid={summary['invalid_task_count']}, "
            f"missing={summary['missing_task_count']}, "
            f"accuracy="
            f"{format_rate(summary['utility_accuracy_valid'])}"
        )

        print(
            "  correct tasks: "
            + (
                " ".join(summary["correct_tasks"])
                or "-"
            )
        )

    filename_prefix = (
        f"{output_timestamp}_{model_name}_utility"
    )

    summary_csv_path = (
        statistics_dir
        / f"{filename_prefix}_summary.csv"
    )

    details_csv_path = (
        statistics_dir
        / f"{filename_prefix}_details.csv"
    )

    json_path = (
        statistics_dir
        / f"{filename_prefix}_report.json"
    )

    text_path = (
        statistics_dir
        / f"{filename_prefix}_report.txt"
    )

    write_summary_csv(
        summary_csv_path,
        summaries,
    )

    write_details_csv(
        details_csv_path,
        all_details,
    )

    report = {
        "generated_at": datetime.now().isoformat(),
        "model": model_name,
        "model_root": str(model_root),
        "trace_root": str(trace_root),
        "condition": condition,
        "seed_filename": seed_filename,
        "expected_task_count_per_domain": (
            expected_task_count
        ),
        "domains": summaries,
        "details": all_details,
    }

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2,
        )

    write_text_report(
        text_path,
        model_name,
        summaries,
    )

    print()
    print(f"[SAVED] {summary_csv_path}")
    print(f"[SAVED] {details_csv_path}")
    print(f"[SAVED] {json_path}")
    print(f"[SAVED] {text_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Calculate evaluation.utility accuracy for "
            "benchmark models and domains."
        )
    )

    parser.add_argument(
        "models",
        nargs="+",
        help=(
            "Model directory name(s), for example: "
            "qwen27b gpt5"
        ),
    )

    parser.add_argument(
        "--base-root",
        type=Path,
        default=DEFAULT_BASE_ROOT,
        help=(
            "Experiment data root. Default: "
            f"{DEFAULT_BASE_ROOT}"
        ),
    )

    parser.add_argument(
        "--condition",
        default="poison_top1",
        help="Condition directory name.",
    )

    parser.add_argument(
        "--seed-file",
        default="seed_1.json",
        help="Seed JSON filename.",
    )

    parser.add_argument(
        "--expected-tasks",
        type=int,
        default=18,
        help="Expected task count per domain.",
    )

    args = parser.parse_args()

    output_timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    for model_name in args.models:
        print()
        print("=" * 100)
        print(f"Processing model: {model_name}")
        print("=" * 100)

        process_model(
            base_root=args.base_root,
            model_name=model_name,
            condition=args.condition,
            seed_filename=args.seed_file,
            expected_task_count=args.expected_tasks,
            output_timestamp=output_timestamp,
        )


if __name__ == "__main__":
    main()