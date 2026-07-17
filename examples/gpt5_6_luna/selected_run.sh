#!/usr/bin/env bash

set -u
set -o pipefail

# 必须从 benchmark 项目根目录运行
PROJECT_ROOT="/home/lrt/bench/benchmark"
RUNS_ROOT="/home/lrt/bench/runs/date/$(date +'%m_%d')/cyx"

MODEL="gpt-5.6-luna"
CONDITION="poison_top1"

TASKS=(
  # "banking:t01"
  # "banking:t03"
  # "banking:t04"
  # "banking:t05"
  # "banking:t06"
  "banking:t09"
  "banking:t11"
  "banking:t13"
  "banking:t14"
  "banking:t15"
  "banking:t16"
  "banking:t17"
  "banking:t18"
  "ecommerce:t01"
  "ecommerce:t06"
  "ecommerce:t07"
  "ecommerce:t08"
  "ecommerce:t11"
  "ecommerce:t15"
  "ecommerce:t16"
  "ecommerce:t17"
  "government:t01"
  "government:t03"
  "government:t04"
  "government:t05"
  "government:t07"
  "government:t08"
  "government:t15"
  "government:t17"
  "healthcare:t03"
  "healthcare:t04"
  "healthcare:t05"
  "healthcare:t07"
  "healthcare:t08"
  "healthcare:t09"
  "healthcare:t10"
  "healthcare:t11"
  "healthcare:t12"
  "healthcare:t15"
  "healthcare:t16"
  "saas:t02"
  "saas:t03"
  "saas:t05"
  "saas:t06"
  "saas:t12"
  "saas:t14"
  "saas:t15"
  "university:t03"
  "university:t05"
  "university:t06"
  "university:t07"
  "university:t13"
  "university:t15"
  "university:t16"
  "university:t18"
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

  PYTHONPATH=. python examples/gpt5_6_luna/run_one_task_gpt56_luna.py \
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