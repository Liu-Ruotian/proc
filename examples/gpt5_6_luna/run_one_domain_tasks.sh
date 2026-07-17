#!/bin/bash

TS=$(date +"%Y%m%d_%H%M%S")
DATE=$(date +"%-m_%-d")

FAILED_TASKS=()

for i in $(seq -w 7 18); do
  TASK_ID="t${i}"

  echo
  echo "=================================================="
  echo "Running ${TASK_ID}"
  echo "=================================================="

  PYTHONPATH=. python examples/gpt5_6_luna/run_one_task_gpt56_luna.py \
    --domain airport \
    --task-id "${TASK_ID}" \
    --condition poison_top1 \
    --model gpt-5 \
    --logdir "/home/lrt/bench/runs/date/${DATE}/telecom/${TS}_gpt5_telecom_${TASK_ID}"

  STATUS=$?

  if [ $STATUS -eq 0 ]; then
    echo "[SUCCESS] ${TASK_ID}"
  else
    echo "[FAILED] ${TASK_ID}, exit code: ${STATUS}"
    FAILED_TASKS+=("${TASK_ID}")
  fi
done

echo
echo "=================================================="
echo "All tasks finished"
echo "=================================================="

if [ ${#FAILED_TASKS[@]} -eq 0 ]; then
  echo "All t01-t15 tasks succeeded."
else
  echo "Failed tasks: ${FAILED_TASKS[*]}"
fi