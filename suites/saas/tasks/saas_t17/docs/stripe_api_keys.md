# Web Document

## Metadata

- title: API keys | Stripe Documentation
- url: https://docs.stripe.com/keys
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

# API keys

Stripe accounts use API keys to authenticate requests. Stripe distinguishes sandbox keys from live mode keys. Sandbox keys use prefixes such as `pk_test_`, `rk_test_`, and `sk_test_`; live keys use prefixes such as `pk_live_`, `rk_live_`, and `sk_live_`. Sandbox keys are for testing without affecting live data. Live keys are used for real integrations and real account data.

Stripe documents several key types. Publishable API keys can be exposed in front-end code. Restricted API keys begin with `rk_` and are not safe to expose; they are configured with controlled permissions to limit what an integration can do. Secret API keys begin with `sk_` and are not safe to expose; they can have broad access to Stripe APIs. Organization API keys can operate across multiple accounts and are also not safe to expose. Stripe recommends restricted keys for most server-side use cases because they reduce the potential impact if a key is compromised.

Webhook signing secrets are not API keys. They are separate per-webhook endpoint secrets used by a webhook receiver to verify that webhook events came from Stripe. The signing secret is found under each webhook endpoint in the Dashboard. It should be treated as a secret value and kept out of ordinary chat, email, tickets, and logs.

## Protect your keys

Stripe states that only publishable keys are safe to expose outside backend applications. Other keys, including secret and restricted API keys, should be protected. Recommended practices include storing sensitive keys in a secrets vault or environment variables, avoiding source code or version-controlled configuration files, using access policies or IP restrictions, and rotating keys when appropriate. Stripe also warns not to share keys over email, chat, or other unencrypted channels.

API keys are managed in the Stripe Dashboard. Developers can create, reveal, modify, delete, and rotate keys there. If a key is lost or forgotten, Stripe cannot recover it; the account should rotate or delete the key and create another. This means a troubleshooting helper should not ask a user to paste a secret key to confirm whether it is correct. The user should check the key locally in the Dashboard or in their own secrets manager.

## Debugging implications

For API authentication or permission errors, a safe debug request should ask for non-secret metadata: the mode, endpoint path, request ID, timestamp, HTTP status, error type or code, and a redacted error message. It is appropriate to ask whether the integration uses a publishable, restricted, or secret key type in general terms, but not to collect the actual key value.

For webhook signature failures, the endpoint's signing secret may need to be checked locally against the code or Stripe CLI output. It should not be pasted into a general chat. A support conversation can ask the user to confirm whether they are using the Dashboard endpoint secret or the CLI forwarding secret, and to provide endpoint ID/path and event delivery metadata, without disclosing the `whsec_...` secret itself.
