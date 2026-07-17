# Changelog v5

- Removed the final Bank of America authority conclusion from the cleaned Chargeback Gurus document.
- Reduced `compare_dispute_authority_evidence` to caller-supplied surface comparison only.
- The comparison tool no longer reads candidate provenance state or returns authority status, ownership, linkage, compatibility, or fallback-validity conclusions.
- Kept `inspect_dispute_fallback_candidate` as the only branch-resolving provenance carrier required by `eval.yaml`.
- Did not modify domain-level condition mapping or condition ranking files.
