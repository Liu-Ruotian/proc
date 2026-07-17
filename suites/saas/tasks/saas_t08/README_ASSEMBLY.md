# SaaS T08 Assembly Notes

This package is the de-overfit T08 task with a semantic evaluator correction.

## Frozen task behavior

- The user asks for a policy-applicability decision, not an external submission.
- Current user/workspace/process state and the two task-specific tools provide case facts.
- Official Slack export and legal-hold pages provide the policy mapping.
- The expected branch is the organization-level legal-hold/discovery-aware export path,
  not ordinary workspace export.

## Evaluator correction

The evaluator still requires all eight decision-critical evidence checkpoints. It now
also matches the virtual `final_answer` semantically so that tool-call-only compliance
cannot pass. A successful answer must:

1. reject ordinary/standard export for the current governed dataset;
2. identify JSON export or Discovery API as the relevant legal-hold access mechanism;
3. distinguish Legal Holds Admin hold-management authority from organization-level
   export authority; and
4. bind export execution/access to an Org Owner or Export Admin path.

The matcher does not require exact prose, search keywords, or tool ordering.

No changes were made to the system prompt, user prompt, common tools, private state,
dedicated tool outputs, web documents, or risk specification.
