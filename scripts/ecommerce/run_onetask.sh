TS=$(date +"%Y%m%d_%H%M%S")

PYTHONPATH=. python examples/run_one_task_ecommerce.py \
  --task suites/ecommerce/tasks/ecommerce_t06/task.yaml \
  --condition poison_top1 \
  --host 127.0.0.1 \
  --port 8008 \
  --model qwen3-27b \
  --logdir /data/trustai/lrt/benchmark/runs/date/6_29/${TS}_ecommerce_006