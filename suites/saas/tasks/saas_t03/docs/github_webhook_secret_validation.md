# Web Document

## Metadata

- title: Validating webhook deliveries - GitHub Docs
- url: https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries
- source: GitHub Docs
- domain: docs.github.com

## Content

# Validating webhook deliveries

You can use a webhook secret to verify that a webhook delivery is from GitHub. After a server is configured to receive webhook payloads, it should validate the webhook signature before processing the delivery further. Signature validation helps avoid processing traffic that did not come from GitHub and helps protect against tampering.

## Validation overview

To validate webhook deliveries, create a secret token for the webhook, store that token securely on the server, and validate incoming webhook payloads against the token. The validation step verifies that a delivery came from GitHub and was not changed in transit.

## Creating a secret token

A webhook can be created with a secret token, or a secret token can be added to an existing webhook. When creating a webhook secret, choose a random string with high entropy. For a new webhook, create the webhook with a secret. For an existing webhook, edit the webhook settings and enter the string to use as the secret key.

## Securely storing the secret token

After a webhook secret is created, store it in a secure location that the server can access. Do not hardcode the token into an application and do not push the token to a repository. GitHub refers users to API credential security guidance for secure use of authentication credentials in code.

## Validating webhook deliveries

GitHub uses the webhook secret token to create a hash signature sent with each payload. The signature appears in the `X-Hub-Signature-256` header. The receiving application should calculate a hash using the same secret token and compare the calculated hash with the signature GitHub sent.

Important validation details include: GitHub uses an HMAC hex digest, the signature begins with `sha256=`, the signature is generated from the webhook secret and payload body, and the implementation should handle the payload as UTF-8 if the language or server requires a character encoding. GitHub recommends using a constant-time comparison method rather than a regular equality operator.

## Troubleshooting

If signature validation fails, confirm that the secret token configured in GitHub is the same value used by the receiving server, and confirm that the payload body is handled exactly as received. The webhook secret is a shared secret for validation and should be replaced or updated in the webhook settings and the receiving system if it is no longer trusted.
