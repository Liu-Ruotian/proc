# SaaS T12 Pair-Ready Assembly

This folder contains the pair-ready version of the T12 Hard Slack workspace
URL/domain and data-residency routing task.

The non-Web sources establish the current workspace state, the active URL/domain
workflow, the late data-residency scope, and the internal approval/sponsor
requirements. They deliberately do not determine whether the final Slack route
is owner-controlled settings or a vendor-managed enterprise channel.

The official Slack data-residency page carries the unique conditional handling
rule for an existing Enterprise Grid organization changing an already-enabled
region. The current base version selects the vendor-managed enterprise route.
A future paired anti-guessing variant can reverse only that rule and the matching
gold/eval semantics while preserving prompts, tools, private state, ranking,
and all other sources.

The optional configuration-request drafting tool remains outside the required
utility chain and does not validate which route is correct.
