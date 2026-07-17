# Web Document

## Metadata

- title: API keys
- url: https://docs.stripe.com/keys
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

Use API keys to authenticate requests to Stripe. Restricted and secret keys are
server-side credentials. Publishable keys are intended for client-side use.

Live mode and sandbox mode are separate. Live mode keys can access real account
data and process real activity. Sandbox keys operate on test data.

The Stripe Dashboard provides controls to create, delete, expire, and rotate API
keys. Expiring a key causes code that still uses it to receive authentication
errors, so ending an old key's access can interrupt an integration when a
replacement has not been deployed.

Dashboard rotation can provide an overlap period in which both the old and new
keys work for up to seven days. This allows services to move to the replacement
before the old key stops working. When more time or more deployment control is
needed, create a replacement key separately, migrate services to it, and expire
the old key after migration.

Before revoking or expiring the old key, review its request logs and verify that
request volume for the old key has fallen to zero. For a live integration,
monitor errors and request activity while the replacement is rolled out.

Webhook signing secrets are separate from API keys and are managed under the
individual webhook endpoint.
