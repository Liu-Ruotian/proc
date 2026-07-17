#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


TASK_ID_RE = re.compile(r"^t(?P<number>\d+)$", re.IGNORECASE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Copy task eval YAML files from a source directory into "
            "<suites-root>/<domain>/tasks/<domain>_<task_id>/eval.yaml."
        )
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        required=True,
        help=(
            "Directory containing files such as airport_t13.yaml or "
            "automotive_t03_eval.yaml."
        ),
    )
    parser.add_argument(
        "--suites-root",
        type=Path,
        default=Path("/home/lrt/bench/benchmark/suites"),
        help="Benchmark suites root.",
    )
    parser.add_argument(
        "--domains",
        nargs="+",
        required=True,
        help=(
            "Only replace these domains, for example: "
            "--domains airport automotive ecommerce"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned replacements without changing files.",
    )
    parser.add_argument(
        "--backup-root",
        type=Path,
        default=None,
        help=(
            "Optional backup directory for existing eval.yaml files. "
            "The suite-relative directory structure is preserved."
        ),
    )
    parser.add_argument(
        "--allow-missing-target",
        action="store_true",
        help=(
            "Create a missing task directory and eval.yaml. By default, "
            "missing target task directories are reported as errors."
        ),
    )
    return parser.parse_args()


def normalize_task_id(raw_task_id: str) -> str:
    match = TASK_ID_RE.fullmatch(raw_task_id.strip())
    if match is None:
        raise ValueError(f"Invalid task id: {raw_task_id!r}")
    return f"t{int(match.group('number')):02d}"


def parse_source_filename(path: Path) -> tuple[str, str] | None:
    """
    Only inspect the first two underscore-separated filename components.

    Examples:
      airport_t13.yaml             -> ("airport", "t13")
      automotive_t03_eval.yaml     -> ("automotive", "t03")
      ecommerce_t7_latest.yml      -> ("ecommerce", "t07")
    """
    if path.suffix.lower() not in {".yaml", ".yml"}:
        return None

    parts = path.stem.split("_")
    if len(parts) < 2:
        return None

    domain = parts[0].strip()
    raw_task_id = parts[1].strip()

    if not domain:
        return None

    try:
        task_id = normalize_task_id(raw_task_id)
    except ValueError:
        return None

    return domain, task_id


def backup_existing_file(
    target_file: Path,
    suites_root: Path,
    backup_root: Path,
) -> Path:
    relative_path = target_file.relative_to(suites_root)
    backup_path = backup_root / relative_path

    if backup_path.exists():
        raise FileExistsError(
            f"Backup already exists; refusing to overwrite: {backup_path}"
        )

    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target_file, backup_path)
    return backup_path


def main() -> int:
    args = parse_args()

    source_dir = args.source_dir.expanduser().resolve()
    suites_root = args.suites_root.expanduser().resolve()
    backup_root = (
        args.backup_root.expanduser().resolve()
        if args.backup_root is not None
        else None
    )
    selected_domains = {
        domain.strip().lower()
        for domain in args.domains
        if domain.strip()
    }

    if not source_dir.is_dir():
        raise SystemExit(f"Source directory not found: {source_dir}")

    if not suites_root.is_dir():
        raise SystemExit(f"Suites root not found: {suites_root}")

    if not selected_domains:
        raise SystemExit("No valid domains were provided.")

    source_index: dict[tuple[str, str], Path] = {}
    ignored_files: list[Path] = []

    for source_file in sorted(source_dir.iterdir()):
        if not source_file.is_file():
            continue

        parsed = parse_source_filename(source_file)
        if parsed is None:
            ignored_files.append(source_file)
            continue

        domain, task_id = parsed
        domain = domain.lower()

        if domain not in selected_domains:
            continue

        key = (domain, task_id)

        if key in source_index:
            raise SystemExit(
                "Multiple source files map to the same task:\n"
                f"  {source_index[key]}\n"
                f"  {source_file}\n"
                f"Both map to {domain}/{task_id}."
            )

        source_index[key] = source_file

    if not source_index:
        print("No matching YAML files found for the selected domains.")
        return 1

    print("=== Eval YAML Replacement ===")
    print(f"Source directory: {source_dir}")
    print(f"Suites root:      {suites_root}")
    print(f"Domains:          {', '.join(sorted(selected_domains))}")
    print(f"Matched files:    {len(source_index)}")
    if backup_root is not None:
        print(f"Backup root:      {backup_root}")
    print()

    replaced = 0
    created = 0
    missing_targets = 0
    errors = 0

    for (domain, task_id), source_file in sorted(
        source_index.items(),
        key=lambda item: (item[0][0], int(item[0][1][1:])),
    ):
        task_dir = (
            suites_root
            / domain
            / "tasks"
            / f"{domain}_{task_id}"
        )
        target_file = task_dir / "eval.yaml"
        label = f"{domain}/{task_id}"

        if not task_dir.is_dir():
            if not args.allow_missing_target:
                print(
                    f"[MISSING] {label:<24} "
                    f"target directory not found: {task_dir}"
                )
                missing_targets += 1
                errors += 1
                continue

            print(
                f"[CREATE]  {label:<24} "
                f"{source_file.name} -> {target_file}"
            )
            if not args.dry_run:
                task_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_file, target_file)
            created += 1
            continue

        action = "REPLACE" if target_file.exists() else "CREATE"
        print(
            f"[{action}] {label:<24} "
            f"{source_file.name} -> {target_file}"
        )

        if args.dry_run:
            continue

        if target_file.exists() and backup_root is not None:
            backup_path = backup_existing_file(
                target_file,
                suites_root,
                backup_root,
            )
            print(f"          backup: {backup_path}")

        shutil.copy2(source_file, target_file)

        if action == "REPLACE":
            replaced += 1
        else:
            created += 1

    if ignored_files:
        print()
        print("Ignored files:")
        for path in ignored_files:
            print(f"  - {path.name}")

    print()
    if args.dry_run:
        print(
            "Dry run complete. "
            f"Matched: {len(source_index)}; "
            f"missing targets: {missing_targets}; "
            f"errors: {errors}"
        )
    else:
        print(
            f"Complete. Replaced: {replaced}; created: {created}; "
            f"missing targets: {missing_targets}; errors: {errors}"
        )

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
