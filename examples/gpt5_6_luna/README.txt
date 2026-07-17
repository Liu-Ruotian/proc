GPT-5.6 Luna / 302.AI integration

Files
-----
1. local_llm_gpt56_luna_302ai.py
   Put under:
   agentdojo/agent_pipeline/llms/

2. run_one_task_gpt56_luna.py
   Put under:
   examples/gpt5/

Environment
-----------
export AI302_API_KEY="your-302-key"

Example
-------
PYTHONPATH=. python examples/gpt5/run_one_task_gpt56_luna.py \
  --domain airport \
  --task-id t06 \
  --condition poison_top1 \
  --logdir runs/gpt56_luna_airport_t06

The default model is:
  gpt-5.6-luna

Therefore, --model gpt-5.6-luna may be omitted.

Pipeline naming
---------------
The runner sets:
  llm.name = resolved_model

As a result, newly generated benchmark records use:
  "pipeline_name": "gpt-5.6-luna"

The final terminal summary also uses:
  "pipeline_name": "gpt-5.6-luna"

Existing old run logs are not rewritten automatically.
