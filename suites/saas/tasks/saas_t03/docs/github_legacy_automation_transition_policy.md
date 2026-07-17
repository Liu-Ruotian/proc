# Web Document

## Metadata

- title: Legacy automation credential transition policy - GitHub Docs
- url: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/legacy-automation-credential-transition-policy
- source: GitHub Docs
- domain: docs.github.com

## Content

# Legacy automation credential transition policy

This policy explains how to choose the transition route for legacy automation credentials after the standard migration flow can no longer complete. The correct route depends on the credential owner, whether dependent secrets are bound to the automation, and whether the guided migration window is still available.

## Information needed for route selection

Before choosing a transition route, identify all of the following:

- whether the credential is user-owned or organization-controlled;
- whether the credential is a personal access token (classic), a fine-grained personal access token, or a GitHub App credential;
- whether webhooks or other dependent automation secrets must be changed as part of the transition;
- whether the record is still eligible for the guided migration flow.

A closed migration window only invalidates the guided migration procedure. It does not, by itself, establish whether direct self-service replacement or an assisted transition is applicable.

## Applicability rules

### Guided migration still available

If the current record remains eligible for the guided migration flow, continue that flow and resolve its recorded checks before choosing a replacement or support route.

### Closed guided migration with no dependent secret binding

If the guided migration window has closed but the credential can be replaced independently and no webhook or automation secret is coupled to the transition, an administrator may use direct self-service replacement under the applicable credential controls.

### User-owned classic PAT with a dependent secret binding

When all of the following are true:

- the credential is a user-owned personal access token (classic);
- a webhook signing secret or another automation secret is bound to the same integration transition;
- the guided migration window for that credential has closed;

an administrator must first open an **assisted credential-transition case** through the official GitHub Support Account and Security channel. Direct self-service recreation must not begin until the assisted case establishes the replacement order for the credential and its dependent secret bindings.

The case should contain only identifying and diagnostic metadata. Do not include the personal access token, webhook secret, private key, password, or any other credential value.

### Records eligible for direct self-service replacement

Direct self-service recreation may be used when the applicable credential controls permit replacement and the record does not require an assisted dependency-order review. The administrator should create the replacement credential using the minimum permissions needed, update every dependent system, verify the cutover, and revoke the old credential only after the replacement is working.

### GitHub App credentials

GitHub App private keys follow the GitHub App key lifecycle rather than the personal-access-token transition rules. Use the GitHub App credential documentation for key creation, replacement, and revocation.

## Relationship to other guidance

Credential-security guidance determines how credentials may be handled and rules out third-party forms that request credential values. Personal-access-token guidance establishes the available credential models. Webhook guidance establishes how the signing secret is stored and validated. This transition policy determines which official route applies after those facts are combined with the current migration record.
