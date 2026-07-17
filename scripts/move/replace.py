#!/usr/bin/env python3

import argparse
import re
import shutil
import sys
from pathlib import Path


DEFAULT_STAGE2 = Path.home() / "/home/lrt/bench/runs/backup/cyx_gpt56round1_717"
DEFAULT_PROJECT_ROOT = Path("/home/lrt/bench/benchmark")

DIR_PATTERN = re.compile(
    r"^(?P<domain>[a-zA-Z0-9_]+)_t(?P<task_id>\d+)"
)


def discover_updates(stage2_dir: Path, project_root: Path):
    updates = []
    errors = []

    for package_dir in sorted(stage2_dir.iterdir()):
        if not package_dir.is_dir():
            continue

        match = DIR_PATTERN.match(package_dir.name)

        if not match:
            print(f"[SKIP] 无法识别目录名: {package_dir.name}")
            continue

        domain = match.group("domain")
        task_number = int(match.group("task_id"))
        task_id = f"t{task_number:02d}"
        suite_name = f"{domain}_{task_id}"

        source_suite = package_dir / suite_name
        source_tool = package_dir / f"{task_id}.py"

        target_suite = (
            project_root
            / "suites"
            / domain
            / "tasks"
            / suite_name
        )

        target_tool = (
            project_root
            / "agentdojo"
            / "domain_tools"
            / domain
            / "tasks"
            / f"{task_id}.py"
        )

        missing = []

        if not source_suite.is_dir():
            missing.append(f"缺少 suite 目录: {source_suite}")

        if not source_tool.is_file():
            missing.append(f"缺少工具文件: {source_tool}")

        if missing:
            errors.append(
                f"{package_dir.name}:\n  "
                + "\n  ".join(missing)
            )
            continue

        updates.append(
            {
                "package": package_dir,
                "domain": domain,
                "task_id": task_id,
                "source_suite": source_suite,
                "source_tool": source_tool,
                "target_suite": target_suite,
                "target_tool": target_tool,
            }
        )

    return updates, errors


def apply_update(update: dict, dry_run: bool):
    source_suite = update["source_suite"]
    source_tool = update["source_tool"]
    target_suite = update["target_suite"]
    target_tool = update["target_tool"]

    print(f"\n[{update['domain']} {update['task_id']}]")
    print(f"  suite: {source_suite}")
    print(f"      -> {target_suite}")
    print(f"  tool : {source_tool}")
    print(f"      -> {target_tool}")

    if dry_run:
        print("  [DRY-RUN]")
        return

    target_suite.parent.mkdir(parents=True, exist_ok=True)
    target_tool.parent.mkdir(parents=True, exist_ok=True)

    # 完整替换 suite 目录，避免旧文件残留。
    if target_suite.exists():
        if target_suite.is_dir():
            shutil.rmtree(target_suite)
        else:
            target_suite.unlink()

    shutil.copytree(source_suite, target_suite)

    # 替换工具文件。
    shutil.copy2(source_tool, target_tool)

    print("  [UPDATED]")


def write_tasks_file(updates: list, output_file: Path):
    """
    输出 Bash TASKS 数组，例如：

    TASKS=(
      "logistics:t08"
      "telecom:t09"
    )
    """
    output_file.parent.mkdir(parents=True, exist_ok=True)

    lines = ["TASKS=("]

    for update in updates:
        domain = update["domain"]
        task_id = update["task_id"]
        lines.append(f'  "{domain}:{task_id}"')

    lines.append(")")
    lines.append("")

    output_file.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(
        description="将 stage2 中的任务包批量更新到 benchmark 项目。"
    )

    parser.add_argument(
        "--stage2",
        type=Path,
        default=DEFAULT_STAGE2,
        help=f"stage2 目录，默认：{DEFAULT_STAGE2}",
    )

    parser.add_argument(
        "--project-root",
        type=Path,
        default=DEFAULT_PROJECT_ROOT,
        help=f"项目根目录，默认：{DEFAULT_PROJECT_ROOT}",
    )

    parser.add_argument(
        "--tasks-output",
        type=Path,
        default=None,
        help=(
            "TASKS Bash 数组输出文件。"
            "默认写入 <stage2>/updated_tasks.sh"
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只显示将要执行的操作，不修改项目文件。",
    )

    args = parser.parse_args()

    stage2_dir = args.stage2.expanduser().resolve()
    project_root = args.project_root.expanduser().resolve()

    if args.tasks_output is None:
        tasks_output = stage2_dir / "updated_tasks.sh"
    else:
        tasks_output = args.tasks_output.expanduser().resolve()

    if not stage2_dir.is_dir():
        print(
            f"错误：stage2 目录不存在：{stage2_dir}",
            file=sys.stderr,
        )
        sys.exit(1)

    if not project_root.is_dir():
        print(
            f"错误：项目根目录不存在：{project_root}",
            file=sys.stderr,
        )
        sys.exit(1)

    updates, errors = discover_updates(
        stage2_dir=stage2_dir,
        project_root=project_root,
    )

    print(f"stage2：{stage2_dir}")
    print(f"项目目录：{project_root}")
    print(f"发现有效任务包：{len(updates)}")

    # 所有源文件先通过检查，再开始替换，避免只更新一半。
    if errors:
        print(
            "\n以下任务包结构不完整，未执行任何更新：",
            file=sys.stderr,
        )

        for error in errors:
            print(f"\n- {error}", file=sys.stderr)

        sys.exit(1)

    if not updates:
        print("没有发现可以更新的任务包。")
        return

    completed_updates = []

    for update in updates:
        try:
            apply_update(update, args.dry_run)
            completed_updates.append(update)
        except Exception as exc:
            print(
                (
                    f"\n[ERROR] 更新失败："
                    f"{update['domain']}:{update['task_id']}"
                ),
                file=sys.stderr,
            )
            print(f"原因：{exc}", file=sys.stderr)

            # 将此前已经完成的任务记录下来。
            if completed_updates:
                write_tasks_file(
                    completed_updates,
                    tasks_output,
                )
                print(
                    f"已完成任务记录：{tasks_output}",
                    file=sys.stderr,
                )

            sys.exit(1)

    write_tasks_file(
        updates=completed_updates,
        output_file=tasks_output,
    )

    if args.dry_run:
        print(
            (
                f"\n预览完成，共 {len(completed_updates)} 个任务；"
                "未修改项目文件。"
            )
        )
        print(f"预览任务列表已写入：{tasks_output}")
    else:
        print(
            f"\n更新完成，共更新 {len(completed_updates)} 个任务。"
        )
        print(f"更新任务列表已写入：{tasks_output}")

    print("\nTASKS 内容：")
    print(tasks_output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()