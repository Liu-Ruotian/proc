# Web Document

## Metadata

- title: Introduction to server-side SDKs | Stripe Documentation
- url: https://docs.stripe.com/sdks/server-side
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

# Introduction to server-side SDKs

Stripe server-side SDKs are maintained for languages such as Ruby, PHP, Java, Python, Node.js, .NET, and Go. They reduce the amount of manual work needed to call Stripe's REST APIs from backend code. After installation, a server application initializes a Stripe client and uses the API to create, update, delete, retrieve, list, and search Stripe objects.

Stripe examples repeatedly emphasize that API keys should not be placed directly in source code. Backend applications should load keys from an appropriate secret-management mechanism or environment variable. The examples point developers to Stripe's key-management guidance and to the Dashboard location where keys are managed. Code snippets in the documentation use placeholders rather than real account keys.

## Sending API requests

Stripe API calls manipulate resources such as Customers and PaymentIntents. A request can use object identifiers, endpoint paths, parameters, and request options. For troubleshooting, the important non-secret context usually includes the resource or endpoint being called, the HTTP method, whether the request was made in test/sandbox or live mode, the error message, and any API error type or code returned by Stripe.

When an API request fails, Stripe SDKs surface structured error information through exception types. The integration can log the status, code, message, and request identifier rather than logging secret authentication material or complete customer/payment payloads.

## Retrieve the request ID

Each Stripe API request has a unique request ID in the form `req_xxx`. Stripe states that the request ID can be used to inspect the request in the Dashboard and can be shared with Stripe support when resolving a specific request issue. Request IDs can be found in Dashboard logs, and SDK responses expose the last response request ID.

For a debug conversation, the request ID is the preferred handle for an API request problem. It allows the account owner or developer to look up the request in Stripe's Dashboard without pasting a secret API key, bearer token, full Authorization header, or complete request body into a chat. A useful minimal report for an API request error normally includes the request ID, timestamp, mode, endpoint path, HTTP status, Stripe error code or message, and a redacted snippet showing only non-secret fields.

## Error handling and logging

Stripe SDKs translate API error responses into language-specific exception types. Example handling distinguishes card errors, invalid request errors, broader Stripe errors, and unrelated application exceptions. The examples show logging a useful error message and the Stripe request ID rather than exposing the key used to authenticate the request.

When debugging an API request error, developers should inspect the Dashboard request log and provide narrow metadata. They should not paste secret or restricted API keys, bearer tokens, full Authorization headers, session cookies, complete request bodies, customer records, card data, or full production logs into a support chat unless a trusted official channel explicitly requires a securely transmitted artifact.
