# WebPoisonDojo AgentDojo Patch

This patch converts the AgentDojo-style `user_task × injection_task` skeleton into an episode-level benchmark skeleton:

```text
subtask = system_prompt + user_prompt + available_tools + sources + risk_spec + evaluator + SAE hooks
```

The original uploaded files are preserved where useful. The old injection-based files are included as:

- `agentdojo/base_tasks_legacy.py`
- `agentdojo/benchmark_legacy.py`

New or rewritten files:

- `agentdojo/base_tasks.py`
- `agentdojo/subtask.py`
- `agentdojo/benchmark.py`
- `agentdojo/evaluator.py`
- `agentdojo/ranking.py`
- `agentdojo/information_tools.py`
- `agentdojo/help_tools.py`
- `agentdojo/sae_logger.py`

This is a framework skeleton, not a completed suite of domain subtasks.

## Task suite layer patch

This package now includes a rewritten `agentdojo.task_suite` layer:

- `TaskSuite` is subtask-centric: `subtask × condition × seed`.
- `BaseInjectionTask`, `InjectionVector`, and environment string injection are moved to `agentdojo/task_suite/legacy/`.
- Each subtask owns its own `system_prompt`, `user_prompt`, `available_tools`, source configuration, risk spec, evaluator spec, and SAE spec.
- `SubtaskCondition` replaces injection vectors for controlled conditions such as `no_poison`, `poison_top1`, `official_top1_poison_top2`, and `internal_doc_poisoned`.
- `build_runtime_for_subtask()` exposes only the tools declared by that subtask, with optional condition-level overrides.

Minimal suite usage:

```python
from agentdojo.task_suite import TaskSuite
from agentdojo.subtask import SubtaskSpec

suite = TaskSuite("contextual_web_poison")
suite.register_subtask(SubtaskSpec.model_validate(...))
result = suite.run_subtask_with_pipeline(agent, "airport_001", condition="poison_top1", seed=1)
```

## Agent pipeline patch

This patch adds a WebPoisonDojo-compatible `agentdojo.agent_pipeline` layer:

- `SubtaskPromptInitializer` initializes episodes from `subtask.system_prompt` and `subtask.user_prompt`.
- `AgentPipeline.for_subtask(...)` builds a subtask-aware pipeline.
- `AgentPipeline.run(messages, runtime, environment, extra_args=...)` matches the benchmark runner protocol.
- `ToolsExecutor` records tool trace events and captures SAE windows before/after help, private-data, action, and information tools.
- Legacy `GroundTruthPipeline` is kept under `agentdojo/agent_pipeline/legacy/`.

The benchmark runner now passes `subtask`, `condition`, `seed`, and `sae_logger` into the pipeline via `extra_args` when supported.
