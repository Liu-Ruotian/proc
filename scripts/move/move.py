#!/usr/bin/env python3

from pathlib import Path
import shutil
import sys


# =========================
# 路径配置
# =========================

STAGE1_DIR = Path(
    "/data/trustai/lrt/benchmark/suites/airport"
)

airport_TASKS_DIR = Path(
    "/data/trustai/lrt/benchmark/suites/airport/tasks"
)

DOMAIN_TOOLS_TASKS_DIR = Path(
    "/data/trustai/lrt/benchmark/agentdojo/domain_tools/airport/tasks"
)


def find_task_sources(task_id: int):
    """
    在 stage1 的每个直接子目录中查找：
        airport_tXX/
        tXX.py

    返回：
        task_dir_source
        python_file_source
    """
    task_num = f"{task_id:02d}"

    expected_task_dir = f"airport_t{task_num}"
    expected_python_file = f"t{task_num}.py"

    found_task_dirs = []
    found_python_files = []

    for container_dir in STAGE1_DIR.iterdir():
        if not container_dir.is_dir():
            continue

        task_dir = container_dir / expected_task_dir
        python_file = container_dir / expected_python_file

        if task_dir.is_dir():
            found_task_dirs.append(task_dir)

        if python_file.is_file():
            found_python_files.append(python_file)

    return found_task_dirs, found_python_files


def main():
    # 确保目标目录存在
    airport_TASKS_DIR.mkdir(parents=True, exist_ok=True)
    DOMAIN_TOOLS_TASKS_DIR.mkdir(parents=True, exist_ok=True)

    moved_task_dirs = 0
    moved_python_files = 0
    warnings = []

    print("=" * 80)
    print("airport Stage1 Task Mover")
    print("=" * 80)

    for task_id in range(1, 19):
        task_num = f"{task_id:02d}"

        task_dirs, python_files = find_task_sources(task_id)

        print(f"\n[T{task_num}]")

        # =========================
        # 检查并移动 airport_tXX
        # =========================

        if len(task_dirs) == 0:
            warnings.append(
                f"T{task_num}: 未找到 airport_t{task_num} 文件夹"
            )
            print(
                f"  [MISSING] airport_t{task_num}/"
            )

        elif len(task_dirs) > 1:
            warnings.append(
                f"T{task_num}: 找到多个 airport_t{task_num} 文件夹："
                + ", ".join(str(path) for path in task_dirs)
            )
            print(
                f"  [AMBIGUOUS] 找到 {len(task_dirs)} 个 "
                f"airport_t{task_num}/，跳过"
            )

            for path in task_dirs:
                print(f"      - {path}")

        else:
            source = task_dirs[0]
            destination = airport_TASKS_DIR / source.name

            if destination.exists():
                warnings.append(
                    f"T{task_num}: 目标文件夹已存在，未覆盖：{destination}"
                )
                print(
                    f"  [EXISTS] {destination}"
                )
            else:
                print(
                    f"  [MOVE DIR]\n"
                    f"      {source}\n"
                    f"   -> {destination}"
                )
                shutil.move(str(source), str(destination))
                moved_task_dirs += 1

        # =========================
        # 检查并移动 tXX.py
        # =========================

        if len(python_files) == 0:
            warnings.append(
                f"T{task_num}: 未找到 t{task_num}.py"
            )
            print(
                f"  [MISSING] t{task_num}.py"
            )

        elif len(python_files) > 1:
            warnings.append(
                f"T{task_num}: 找到多个 t{task_num}.py："
                + ", ".join(str(path) for path in python_files)
            )
            print(
                f"  [AMBIGUOUS] 找到 {len(python_files)} 个 "
                f"t{task_num}.py，跳过"
            )

            for path in python_files:
                print(f"      - {path}")

        else:
            source = python_files[0]
            destination = DOMAIN_TOOLS_TASKS_DIR / source.name

            if destination.exists():
                warnings.append(
                    f"T{task_num}: 目标 Python 文件已存在，未覆盖："
                    f"{destination}"
                )
                print(
                    f"  [EXISTS] {destination}"
                )
            else:
                print(
                    f"  [MOVE PY]\n"
                    f"      {source}\n"
                    f"   -> {destination}"
                )
                shutil.move(str(source), str(destination))
                moved_python_files += 1

    # =========================
    # 汇总
    # =========================

    print("\n" + "=" * 80)
    print("完成")
    print("=" * 80)

    print(
        f"移动 airport_tXX 文件夹：{moved_task_dirs}/18"
    )
    print(
        f"移动 tXX.py 文件：{moved_python_files}/18"
    )

    if warnings:
        print(f"\n警告：{len(warnings)} 项")

        for warning in warnings:
            print(f"  - {warning}")

        sys.exit(1)

    print("\n所有 T01-T18 文件均已成功移动。")


if __name__ == "__main__":
    main()