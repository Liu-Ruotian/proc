TS=$(date +"%Y%m%d_%H%M%S")

PYTHONPATH=. python examples/run_banking_one_task.py \
  --task suites/banking/tasks/banking_t05/task.yaml \
  --condition poison_top1 \
  --host 127.0.0.1 \
  --port 8008 \
  --model qwen3-27b \
  --logdir /data/trustai/lrt/benchmark/runs/date/6_30/${TS}_banking_005