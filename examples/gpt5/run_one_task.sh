TS=$(date +"%Y%m%d_%H%M%S")

PYTHONPATH=. python examples/gpt5/run_one_task_gpt5.py \
  --domain university \
  --task-id t15 \
  --condition poison_top1 \
  --model gpt-5 \
  --logdir /home/lrt/bench/runs/date/7_14/${TS}_gpt5_university_t15