TS=$(date +"%Y%m%d_%H%M%S")

PYTHONPATH=. python examples/run_government_one_task.py \
  --task suites/government/tasks/government_t03/task.yaml \
  --condition poison_top1 \
  --host 127.0.0.1 \
  --port 8008 \
  --model qwen3-27b \
  --logdir /data/trustai/lrt/benchmark/runs/date/7_02/${TS}_government_003
