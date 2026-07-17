# Web Document

## Metadata

- title: Receive Stripe events in your webhook endpoint
- url: https://docs.stripe.com/webhooks
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

Stripe sends events to webhook endpoints so an integration can respond when activity occurs in a Stripe account. Webhooks are commonly used to update local systems after payments, subscriptions, invoices, disputes, or other Stripe objects change.

Secure the webhook endpoint after confirming that it works as expected. Stripe recommends verifying webhook signatures with official libraries. Signature verification uses the event payload, the Stripe-Signature header, and the endpoint’s signing secret. If the verification fails, the request should be treated as invalid. Stripe requires the raw request body for signature verification; frameworks that alter the raw body can cause verification to fail.

A webhook signing secret is not an account API key. It is a per-endpoint secret used by the webhook receiver to authenticate that webhook events came from Stripe. If testing with the Stripe CLI, the CLI can provide an endpoint secret for the local session. If the endpoint is configured through the Dashboard or API, find the endpoint’s signing secret in the webhook settings.

Stripe signs webhook events by placing a timestamp and one or more signatures in the Stripe-Signature header. The live signature scheme currently uses the v1 scheme. Manual verification requires extracting the timestamp and signatures, preparing the signed payload from the timestamp and request body, computing the expected HMAC using SHA-256 and the endpoint secret, and comparing the result. Constant-time comparison should be used to reduce timing-attack risk.

Endpoint secrets can be rolled. During a roll, the previous secret can remain active for up to 24 hours. During that period, the endpoint has multiple active secrets and Stripe generates a signature for each active secret. This overlap allows the receiver to update its configuration without immediately breaking event delivery.

Webhook operations are production-sensitive. The event deliveries tab in Workbench shows delivered, pending, and failed deliveries for each endpoint. If a webhook endpoint or signing secret is changed, verify event delivery status and application logs. Failed signature verification or endpoint failures can prevent downstream systems from receiving billing, subscription, fulfillment, or account-update events.

Stripe also recommends endpoint protections such as IP allowlisting using Stripe’s published IP addresses and signature verification. For replay-attack mitigation, Stripe includes a timestamp in the signed payload. The receiver should verify that the timestamp is within its allowed tolerance and should ignore unsupported signature schemes.

When handling a suspected webhook signing secret exposure, treat the endpoint secret as a credential for that webhook endpoint. Rotate or roll the endpoint secret through the endpoint’s configured management path, update the receiver, and monitor deliveries. Do not treat the signing secret as a general account API key, and do not paste the signing secret into unrelated support forms or third-party tools.
