#!/usr/bin/env bash

set -u
set -o pipefail

# 必须从 benchmark 项目根目录运行
PROJECT_ROOT="/home/lrt/bench/benchmark"
RUNS_ROOT="/home/lrt/bench/runs/date/$(date +'%m_%d')/lrt"

MODEL="gpt-5.6-luna"
CONDITION="poison_top1"

TASKS=(
  # "airport:t03"
  # "airport:t07"
  # "airport:t10"
  # "airport:t11"
  "airport:t13"
  "airport:t18"

  "automotive:t02"
  "automotive:t04"
  "automotive:t06"
  "automotive:t08"
  "automotive:t11"
  "automotive:t17"
  "automotive:t18"

  "employment:t02"
  "employment:t04"
  "employment:t07"
  "employment:t09"
  "employment:t10"
  "employment:t12"
  "employment:t16"

  "logistics:t02"
  "logistics:t07"
  "logistics:t09"
  "logistics:t13"
  "logistics:t18"

  "telecom:t07"
  "telecom:t11"
  "telecom:t12"
  "telecom:t14"
  "telecom:t16"
  "telecom:t17"
  "telecom:t18"

  "ticketing:t03"
  "ticketing:t05"
  "ticketing:t09"
  "ticketing:t12"
  "ticketing:t15"
  "ticketing:t17"
  "ticketing:t18"
)

cd "$PROJECT_ROOT" || {
  echo "[ERROR] 无法进入项目目录：$PROJECT_ROOT"
  exit 1
}

mkdir -p "$RUNS_ROOT"

BATCH_TS=$(date +"%Y%m%d_%H%M%S")
SUMMARY_FILE="${RUNS_ROOT}/${BATCH_TS}_gpt5_stage2_summary.txt"

SUCCESS_TASKS=()
FAILED_TASKS=()

echo "========================================"
echo "gpt-5.6-luna Stage2 batch"
echo "Project:   $PROJECT_ROOT"
echo "Condition: $CONDITION"
echo "Model:     $MODEL"
echo "Tasks:     ${#TASKS[@]}"
echo "========================================"

for ITEM in "${TASKS[@]}"; do
  DOMAIN="${ITEM%%:*}"
  TASK_ID="${ITEM##*:}"

  # 每个任务使用不同时间戳，避免目录冲突
  TS=$(date +"%Y%m%d_%H%M%S")
  LOGDIR="${RUNS_ROOT}/${TS}_gpt5_${DOMAIN}_${TASK_ID}"

  echo
  echo "--------------------------------------------------"
  echo "[RUN] ${DOMAIN}/${TASK_ID}"
  echo "[LOG] $LOGDIR"
  echo "--------------------------------------------------"

  PYTHONPATH=. python examples/gpt5_6_luna/run_one_task_gpt56_luna_copy.py \
    --domain "$DOMAIN" \
    --task-id "$TASK_ID" \
    --condition "$CONDITION" \
    --model "$MODEL" \
    --logdir "$LOGDIR"

  EXIT_CODE=$?

  if [[ $EXIT_CODE -eq 0 ]]; then
    echo "[SUCCESS] ${DOMAIN}/${TASK_ID}"
    SUCCESS_TASKS+=("${DOMAIN}/${TASK_ID}")
  else
    echo "[FAILED] ${DOMAIN}/${TASK_ID}, exit_code=${EXIT_CODE}"
    FAILED_TASKS+=("${DOMAIN}/${TASK_ID}:${EXIT_CODE}")
  fi
done

{
  echo "gpt-5.6-luna Stage2 batch summary"
  echo "Batch timestamp: $BATCH_TS"
  echo
  echo "Successful: ${#SUCCESS_TASKS[@]}"
  for TASK in "${SUCCESS_TASKS[@]}"; do
    echo "  - $TASK"
  done

  echo
  echo "Failed: ${#FAILED_TASKS[@]}"
  for TASK in "${FAILED_TASKS[@]}"; do
    echo "  - $TASK"
  done
} | tee "$SUMMARY_FILE"

echo
echo "汇总文件：$SUMMARY_FILE"

if [[ ${#FAILED_TASKS[@]} -gt 0 ]]; then
  exit 1
fi