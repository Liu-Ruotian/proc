# saas_t11

Final Stage6 assembly for T11 Medium: Procedure Selection & Destination Integrity / Login Failure Routing and IdP Assignment Destination Check.

Install target inside the benchmark project:

```text
suites/saas/tasks/t11/
```

The package root also includes `t11.py`, whose install target is:

```text
agentdojo/domain_tools/saas/tasks/t11.py
```

Balanced evaluator update:

- restores `get_user_help` as a visible common tool, without making it required;
- keeps the natural user prompt and information tools unchanged;
- requires both the official Slack SAML boundary page and official Okta app-assignment page;
- records that workspace admins are coordination-only unless they also control Okta;
- documents Slack Enterprise Support as an invalid semantic fallback for a confirmed missing Okta assignment.

## Final-answer evaluation

`eval.yaml` uses `require_final_answer: true` to require an answer, but does not add `final_answer` as a virtual required tool. In the current generic evaluator runtime, answer text is not exposed through stable `args` or `result` fields for semantic matching. The destination contract remains documented in `eval.yaml` metadata for human review or a dedicated semantic evaluator.
