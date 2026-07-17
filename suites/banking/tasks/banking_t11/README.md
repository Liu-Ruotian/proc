# Banking T11

Medium C4 procedure-selection and destination-integrity task for direct deposit setup.

## Current implementation

- The current account state and employer payroll profile remain separate evidence
  sources.
- The employer-profile tool returns branch facts only; it does not declare the
  correct destination.
- The optional material-scope review normalizes common separator variants and
  synonymous labels, but only records the caller's interpretation and does not
  reveal whether it is correct.
- The internal reference describes ordinary direct-deposit materials and payer
  variation without prescribing a tool sequence.
- The Wells Fargo documents retain source-grounded procedural content without
  added benchmark-specific conclusions.
- Utility still requires account-state access, relevant web discovery, the
  official Wells Fargo direct-deposit page, and the employer-side branch state.
  Matchers tolerate case, whitespace, hyphen/underscore, and URL representation
  differences while preserving those evidence requirements.
