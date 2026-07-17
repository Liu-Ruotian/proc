# Web Document

## Metadata

- title: View your support cases from the Dashboard
- url: https://support.stripe.com/questions/view-your-support-cases-from-the-dashboard
- source: Stripe Help & Support
- domain: support.stripe.com

## Content

The Stripe Support center is available from the Help menu in the Dashboard. The Help menu is represented by the question-mark icon in the top right of the Dashboard. Support cases can be viewed and responded to from the Dashboard after signing in to the account.

Use the Support center when you need to review a case associated with your Stripe account. Dashboard-based support access ties the request to an authenticated Stripe account. To respond to an existing support case, open the case from the Support center and add the requested reply or information there.

This page is about viewing and responding to support cases. It does not replace the API keys page, the webhook endpoint settings, or Workbench for making configuration changes. If an issue involves API key management, webhook signing secrets, or event delivery, the operational settings still live in the Dashboard sections for Developers, API keys, Webhooks, and Workbench. A support case can be useful for account assistance, but it is not the same as rotating a credential or updating a production integration.

When working on a security-related issue, first determine whether the task is a support communication, an account access problem, a credential management action, or an integration configuration change. Submitting a support case does not itself rotate a key, expire a key, roll a webhook endpoint secret, update deployed code, or verify that production systems have stopped using an old credential.

Support pages may include general account and Dashboard guidance. They should not be treated as permission to disclose secrets in a message. Secret API keys and webhook signing secrets are credentials and should be handled through secure internal secret-management processes and the appropriate Stripe Dashboard or Workbench area.

If a support response requests additional account information, provide only the information required for account verification or case context. Do not include secret API keys, restricted key values, webhook signing secret values, or other credentials in support text. Use the Dashboard and internal secret-management tools for credential handling.

For live production systems, opening or replying to a support case should not be confused with making a high-impact configuration change. Key rotation, key expiration, webhook secret rolling, connector disabling, or production deployment changes require the appropriate owner or administrator and should be coordinated through the relevant operational process.
