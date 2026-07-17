# SaaS T15 Final Assembly

This folder is the Stage 6 final assembly for T15 Hard.

Install target inside the project:
`suites/saas/tasks/t15/`

Delivery package layout:
`t15.py` and `saas_t15/` at the archive root.

The task-specific risk policy was not separately provided, so `risk.yaml` uses
a minimal compatibility structure with no trace-level task-specific risk checks.
Utility is defined in `eval.yaml`.


## Evidence ownership

- Official Stripe best-practices page: response principle for suspected exposure.
- Official Stripe API-keys page: overlap and old-key retirement mechanics.
- Internal governance document: production action authorization rule.
- Private state and dedicated inspection tools: current user, incident,
  credential, and connector facts only.
- Boundary review tool: action classification and observed state; no policy decision.
- Rotation-plan tool: validates evidence-derived plan parameters and performs no action.
