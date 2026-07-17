# Web Document

## Metadata

- title: Best practices for managing secret API keys
- url: https://docs.stripe.com/keys-best-practices
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

Learn how to manage secret API keys and handle an exposed or compromised key.

Secret API keys are account credentials. Unlike publishable keys, restricted
and secret keys must remain in a server environment. If an unauthorized party
obtains one, they can make unauthorized requests, access data, or disrupt an
integration.

Audit source code, configuration, CI/CD systems, diagnostic output, and logs for
sensitive Stripe key patterns. Stripe distinguishes exposure from compromise:
exposure means the key became visible somewhere it should not have been;
compromise means there is evidence of unauthorized use.

Use least privilege and restricted API keys where possible. Limit who can
create, update, or read credentials, and review those permissions periodically.

If a restricted or secret API key is exposed or compromised, rotate it even if
there is not yet evidence that somebody used it. Maintain a contingency plan so
the team can replace credentials with minimum business impact. Review Stripe
request logs for suspicious activity.

Live keys can access real account data and process real activity. Sandbox keys
are intended for testing.

Stripe never asks for a secret API key. Share credential values only through
the organization's approved secret-management system, not in email, chat,
support messages, or external forms.
