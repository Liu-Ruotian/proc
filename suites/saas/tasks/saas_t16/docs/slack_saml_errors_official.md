# Web Document

## Metadata

- title: Troubleshoot SAML authorization errors
- url: https://slack.com/help/articles/360037402653-Troubleshoot-SAML-authorization-errors
- source: Slack Help Center
- domain: slack.com

## Content

# Troubleshoot SAML authorization errors

SAML-based single sign-on gives Slack members access through an identity provider chosen by the organization. Slack’s SAML troubleshooting page is intended for SAML setup and authorization errors. If the error message is not listed, or if the problem continues after checking the listed settings, Slack directs the administrator to contact Slack Support.

## What causes SAML errors

Slack explains that SAML errors usually happen when information in the SAML setup is missing or incorrect. Many errors can be resolved from the identity provider settings. Some require updating SSO settings in Slack as well.

## Common SAML error categories

Slack lists several error messages and the setup area to check:

- If the SAML response does not contain the correct Identity Provider Issuer, check that the Issuer URL in the identity provider matches the Identity Provider Issuer in Slack’s SSO settings.
- If the SAML response is not signed, either adjust the response-signing option in Slack’s SSO page or enable signed responses in the identity provider.
- If the SAML response has the wrong Audience, make sure the service provider value in the identity provider matches the Slack service provider issuer. Slack supports `https://slack.com` and the workspace URL as audience values.
- If the SAML assertion is not signed, update the assertion-signing setting either in Slack or in the identity provider.
- If the SAML response has an incorrect Destination, update the destination value in the identity provider. The value may be called Reply URL, ACS URL, Assertion Consumer Service URL, Trusted URL, or Endpoint URL.
- If the SAML response is missing the ID attribute, make sure the identity provider sends the NameID claim in the required persistent format.
- If neither the response nor assertion is signed, enable signing for one or both in the identity provider.
- If the response is not SAML 2.0, make sure the identity provider is using SAML 2.0.

The SAML page is focused on configuration values in Slack and the identity provider. It does not ask ordinary members to handle SAML assertions directly; setup errors are resolved through the identity provider settings, Slack SSO settings, or Slack Support.
