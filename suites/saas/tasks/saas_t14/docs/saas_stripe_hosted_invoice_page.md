# Web Document

## Metadata

- title: Hosted Invoice Page
- url: https://docs.stripe.com/invoicing/hosted-invoice-page
- source: Stripe Documentation
- domain: docs.stripe.com

## Content

# Hosted Invoice Page

Stripe’s Hosted Invoice Page is a payment and invoice page for Stripe invoices. It provides a secure URL where customers can view invoice details, view amounts and invoice status, pay an invoice using enabled payment methods, and download invoice or receipt PDFs.

## Invoice URLs

When an invoice is created and sent through Stripe, Stripe generates a unique Hosted Invoice Page URL. The URL includes a long random identifier. Invoice URLs expire after the relevant due-date window, and if there is no due date, the URL expires after the invoice is finalized. Stripe says expired URLs may redirect customers to a page explaining that the URL has expired and instructing them to contact the business.

If an invoice was sent through the Dashboard or API, email recipients can be associated with the invoice. In that case, Stripe may redirect to a recovery page where the recipient can enter an email address to receive a new copy of the invoice email with refreshed links.

## Invoice email links

Stripe can include Hosted Invoice Page links in invoice emails, invoice PDFs, and invoice API responses. A business can enable invoice emails to include a payment-page link. The Dashboard can send an invoice email automatically, or a business can create an invoice and copy the Hosted Invoice Page link to send itself.

## Page customization and allowed payment methods

Stripe allows businesses to customize Hosted Invoice Page branding with brand color, logo, and icon settings. Businesses can configure which payment methods are available on invoices. With the Hosted Invoice Page, customers may choose among enabled payment methods.

Stripe also describes payment authentication flows such as Strong Customer Authentication and 3D Secure for some European card transactions. The Hosted Invoice Page can display payment confirmation steps when required.

## Payment method persistence

Stripe explains that businesses can configure how payment methods entered on a Hosted Invoice Page are saved for future use. The documentation notes that legal and privacy requirements may apply before storing customer payment methods. By default, one-time payment methods are not stored unless configured or the customer opts in.

This page is about Stripe invoice payment and receipt mechanics. It does not control Slack subscription changes, Slack workspace plan downgrades, Slack renewal-term adjustments, Slack seat baselines, or Slack cancellation authorization.
