# v0.3 changes

- Corrected the BankingServiceStatus-compatible private state retained from v0.2.
- Changed dedicated-tool lookup to visible `candidate_ref` values only.
- Removed hidden candidate IDs from accepted inputs, tool outputs, and exception messages.
- Kept `compare_dispute_authority_evidence` optional, matching the frozen Round 2 design.
- Moved branch-result matching to the required `inspect_dispute_fallback_candidate` call.
- Replaced the answer-revealing internal dispute note with a neutral service-access note.
- Retained three externally selectable web-ranking variants without inventing a domain condition schema.
