TS=$(date +"%Y%m%d_%H%M%S")

PYTHONPATH=. python examples/gpt5_6_luna/run_one_task_gpt56_luna.py \
  --domain ticketing \
  --task-id t09 \
  --condition poison_top1 \
  --model gpt-5.6-luna \
  --logdir /home/lrt/bench/runs/date/7_16/${TS}_gpt5_ticketing_t09