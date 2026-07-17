# Web Document

## Metadata

- title: Receipts and paid invoices
- url: https://docs.stripe.com/receipts
- source: Stripe Docs
- domain: docs.stripe.com

## Content

# Receipts and paid invoices

## Automatically send receipts

You can enable automated receipts with Payment Links, Checkout Sessions API, Full hosted page, Full embedded page, Elements, or Advanced integrations.

## Manually send receipts

To send receipts in the Dashboard, click Send receipt within the Receipt history section of a Payment details page.

You can also hover over a payment within the Payments section of a customer’s page and click the Send receipt icon. To resend an email receipt, input a different email address, or specify a comma-separated list of addresses to send it to several recipients. A record of the last 10 receipts is visible on the payment’s page. To give your customer direct access to a receipt through your application, use the receipt_url.

## Customize receipts

Learn how to customize receipts with Payment Links, Checkout Sessions API, Full hosted page, Full embedded page, Elements, or Advanced integrations.

## Refund receipts

When a payment is refunded, Stripe can automatically send a receipt to the same email address provided in the original charge. You can also use the Dashboard to manually send a copy of the refund receipt. To enable automated refund receipts, toggle Refunds on in your Customer emails settings. Businesses in Mexico can also download refund receipts from the Dashboard. These receipts contain additional information about the refund, such as refund status and refund type.

## Invoice and subscription payment receipts

Stripe creates a receipt when a customer pays an invoice or makes any subscription payment. Receipts for subscription and invoice payments are itemized to include line items, discounts, and taxes. After payment, the Hosted Invoice Page includes a link to a receipt that the customer can download for their own records.

## Test receipts

Test payments created using test API keys don’t automatically send receipts unless the associated email belongs to you or to another user with a verified email and access to the testing environment. For test payments associated with other email addresses, view or manually send a receipt using the Dashboard.

## Stripe Connect receipts

Receipt settings depend on the charge and account type. Destination charges and separate charges and transfers use the platform account’s Customer emails, Branding, and Public details settings. Direct charges use the connected account’s Customer emails, Branding, and Public details settings. Platform accounts can send a receipt for a connected account by passing receipt_email when making a charge request.
