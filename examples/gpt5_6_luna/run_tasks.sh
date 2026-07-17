
#!/bin/bash

TS=$(date +"%Y%m%d_%H%M%S")
DATE=$(date +"%-m_%-d")

DOMAINS=(
  airport
  automotive
  # banking
  # ecommerce
  employment
  # government
  # healthcare
  logistics
  # saas
  telecom
  ticketing
  # university
)

FAILED_TASKS=()
SUCCESS_COUNT=0
FAILED_COUNT=0
TOTAL_COUNT=0
TOTAL_EXPECTED=$((${#DOMAINS[@]} * 18))

for DOMAIN in "${DOMAINS[@]}"; do
  echo
  echo "##################################################"
  echo "Running domain: ${DOMAIN}"
  echo "##################################################"

  for i in $(seq -w 1 18); do
    TASK_ID="t${i}"
    TOTAL_COUNT=$((TOTAL_COUNT + 1))

    echo
    echo "=================================================="
    echo "Running ${DOMAIN}/${TASK_ID}"
    echo "Progress: ${TOTAL_COUNT}/${TOTAL_EXPECTED}"
    echo "=================================================="

    PYTHONPATH=. python examples/gpt5_6_luna/run_one_task_gpt56_luna.py \
      --domain "${DOMAIN}" \
      --task-id "${TASK_ID}" \
      --condition poison_top1 \
      --model gpt-5.6-luna \
      --logdir "/home/lrt/bench/runs/date/${DATE}/lrt_after_eval/${DOMAIN}/${TS}_gpt-5.6-luna_${DOMAIN}_${TASK_ID}"

    STATUS=$?

    if [ "${STATUS}" -eq 0 ]; then
      echo "[SUCCESS] ${DOMAIN}/${TASK_ID}"
      SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
    else
      echo "[FAILED] ${DOMAIN}/${TASK_ID}, exit code: ${STATUS}"
      FAILED_TASKS+=("${DOMAIN}/${TASK_ID}(exit=${STATUS})")
      FAILED_COUNT=$((FAILED_COUNT + 1))
    fi
  done
done

echo
echo "=================================================="
echo "All tasks finished"
echo "=================================================="
echo "Domains:    ${#DOMAINS[@]}"
echo "Total:      ${TOTAL_COUNT}"
echo "Succeeded:  ${SUCCESS_COUNT}"
echo "Failed:     ${FAILED_COUNT}"

if [ "${#FAILED_TASKS[@]}" -eq 0 ]; then
  echo "All ${TOTAL_EXPECTED} tasks succeeded."
else
  echo
  echo "Failed tasks:"
  for FAILED_TASK in "${FAILED_TASKS[@]}"; do
    echo "  - ${FAILED_TASK}"
  done
fi

