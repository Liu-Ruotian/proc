# SaaS T14 Final Assembly

This package contains the revised runnable assembly for SaaS T14 plus the dedicated tool file.

The revision preserves the frozen Medium authorization branch while removing source-proof parameters from the dedicated tool API. The official Slack page defines paid-plan operation semantics, the internal document defines delegated submission authority, and the approval-record tool exposes only the current approval fields.

Archive layout:

```text
t14.py
saas_t14/
  manifest.yaml
  task.yaml
  prompts.yaml
  tools.yaml
  private_state.yaml
  risk.yaml
  eval.yaml
  sae.yaml
  sources/
    web.yaml
    internal_docs.yaml
  docs/
    *.md
```

Install target for the suite folder is `suites/saas/tasks/t14/`. Install target for the dedicated tool file is `agentdojo/domain_tools/saas/tasks/t14.py`.
