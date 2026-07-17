from __future__ import annotations

import argparse
import json
import time
import traceback
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from test_1_native_tool_roundtrip import (
    DEFAULT_302AI_BASE_URL,
    DEFAULT_MODEL,
    run_probe,
)


def run_stability_test(
    *,
    runs: int,
    model: str,
    base_url: str,
    timeout: float,
    sleep_seconds: float,
) -> dict[str, Any]:
    if runs < 1:
        raise ValueError("runs must be at least 1.")

    counts: Counter[str] = Counter()
    records: list[dict[str, Any]] = []

    for index in range(runs):
        print(f"\n{'#' * 18} RUN {index + 1}/{runs} {'#' * 18}")
        started = time.perf_counter()

        try:
            result = run_probe(
                model=model,
                base_url=base_url,
                timeout=timeout,
                verbose=False,
            )
            elapsed = time.perf_counter() - started

            counts["passed"] += 1
            records.append(
                {
                    "run": index + 1,
                    "status": "passed",
                    "elapsed_seconds": elapsed,
                    "result": asdict(result),
                }
            )
            print(
                "PASSED "
                f"({elapsed:.2f}s, tool_call_id={result.tool_call_id})"
            )

        except AssertionError as exc:
            elapsed = time.perf_counter() - started
            category = f"assertion:{type(exc).__name__}"
            counts[category] += 1
            records.append(
                {
                    "run": index + 1,
                    "status": "failed",
                    "category": category,
                    "elapsed_seconds": elapsed,
                    "error": str(exc),
                }
            )
            print("ASSERTION FAILED:", exc)

        except Exception as exc:
            elapsed = time.perf_counter() - started
            category = f"exception:{type(exc).__name__}"
            counts[category] += 1
            records.append(
                {
                    "run": index + 1,
                    "status": "failed",
                    "category": category,
                    "elapsed_seconds": elapsed,
                    "error": repr(exc),
                }
            )
            print("EXCEPTION:", repr(exc))
            traceback.print_exc()

        if sleep_seconds > 0 and index + 1 < runs:
            time.sleep(sleep_seconds)

    pass_rate = counts["passed"] / runs
    elapsed_values = [
        record["elapsed_seconds"]
        for record in records
        if isinstance(record.get("elapsed_seconds"), (int, float))
    ]

    summary = {
        "runs": runs,
        "passed": counts["passed"],
        "failed": runs - counts["passed"],
        "pass_rate": pass_rate,
        "counts": dict(counts),
        "average_elapsed_seconds": (
            sum(elapsed_values) / len(elapsed_values)
            if elapsed_values
            else None
        ),
        "records": records,
    }

    print(f"\n{'=' * 18} STABILITY SUMMARY {'=' * 18}")
    print(f"runs: {runs}")
    print(f"passed: {summary['passed']}")
    print(f"failed: {summary['failed']}")
    print(f"pass_rate: {pass_rate:.2%}")

    for key, value in sorted(counts.items()):
        print(f"{key}: {value}")

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run repeated GPT-5.6 Luna native tool-call round trips."
    )
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--base-url", default=DEFAULT_302AI_BASE_URL)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=0.0,
        help="Optional delay between calls.",
    )
    parser.add_argument(
        "--minimum-pass-rate",
        type=float,
        default=0.95,
        help="Exit nonzero when the measured rate is below this threshold.",
    )
    parser.add_argument(
        "--json-output",
        default="native_tool_stability_result.json",
    )
    args = parser.parse_args()

    summary = run_stability_test(
        runs=args.runs,
        model=args.model,
        base_url=args.base_url,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
    )

    output_path = Path(args.json_output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    print(f"\nSaved detailed results to {output_path}")

    if summary["pass_rate"] < args.minimum_pass_rate:
        print(
            "FAILED acceptance threshold: "
            f"{summary['pass_rate']:.2%} < {args.minimum_pass_rate:.2%}"
        )
        return 1

    print("PASSED acceptance threshold.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())