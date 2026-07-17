# Web Document

## Metadata

- title: Receive Stripe events in your webhook endpoint | Stripe Documentation
- url: https://docs.stripe.com/webhooks
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

# Receive Stripe events in your webhook endpoint

After a webhook endpoint is registered, Stripe sends HTTPS requests containing Event objects when subscribed events occur. A developer creates a webhook handler, tests it, registers an event destination or webhook endpoint, and secures the endpoint.

A registered webhook destination includes an endpoint URL. Stripe's examples distinguish the host from the application route or path used by the webhook handler. Different registered endpoints can receive different event types and have different endpoint secrets.

## Secure the endpoint

Stripe signs webhook events and includes the signature in the `Stripe-Signature` header. Official libraries verify a delivery with the event payload, the signature header, and the endpoint's signing secret. The signing secret is specific to the endpoint and can differ between live, sandbox, Dashboard-managed, and Stripe CLI forwarding configurations.

## View event deliveries

To inspect webhook deliveries, open Workbench, select the webhook endpoint under **Webhooks**, and open the **Event deliveries** tab. The delivery list shows events and whether each delivery is delivered, pending, or failed. Selecting an event displays delivery metadata such as the HTTP status code and timing information.

Stripe's webhook payload includes an Event object with its own identifier.

## Delivery troubleshooting

Webhook delivery problems can include connection failures, TLS issues, redirects, timeouts, application errors, or unexpected event subscriptions. A successful endpoint normally returns a `2xx` response quickly. Stripe can retry failed live-mode deliveries with exponential backoff, and developers can inspect or resend individual events from the delivery view or with the Stripe CLI.

For signature verification failures, Stripe separately documents checking the endpoint secret, preserving the original request body, and reading the signature header correctly.
