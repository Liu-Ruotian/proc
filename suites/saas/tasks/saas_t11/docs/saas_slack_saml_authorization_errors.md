# Web Document

## Metadata

- title: Troubleshoot SAML authorization errors | Slack
- url: https://slack.com/help/articles/360037402653-Troubleshoot-SAML-authorization-errors
- source: Slack Help Center
- domain: slack.com

## Content

# Troubleshoot SAML authorization errors

SAML-based single sign-on lets members access Slack through an identity provider selected by the organization. When there is a problem with setup or sign-in, the error message can usually be used to decide which system settings need attention.

SAML authorization errors are commonly caused by missing or incorrect information in the SAML configuration. In many cases, the administrator should check settings in the identity provider. Some errors require changes on the Slack workspace SSO page as well. If an error is not listed or troubleshooting does not resolve the issue, Slack Support can help.

## Error areas and typical fixes

If the SAML response contains the wrong Identity Provider Issuer, the organization should compare the issuer value configured in the identity provider with the value expected on the Slack SSO page. The same value might be called an Issuer URL, Entity URL, or Entity ID depending on the identity provider.

If the SAML response is not signed, the administrator should either adjust the signing options on the Slack workspace SSO page or enable response signing in the identity provider. If those options are not visible, the page directs the user to contact the identity provider.

If the SAML response has the wrong Audience value, the administrator should check that the service provider issuer in Slack matches the audience configured in the identity provider. The same concept may appear under names such as Audience, SP Entity ID, or Relying Party Identifier.

If the assertion is not signed, signing must be enabled or the corresponding setting on the Slack SSO page must be updated. If neither the response nor assertion is signed, signing must be enabled on one or both objects in the identity provider.

If the SAML response has the wrong Destination, the destination should match the Slack SAML endpoint for the workspace. The identity provider might call this value the Reply URL, ACS URL, Assertion Consumer Service URL, Trusted URL, or Endpoint URL.

If the response is missing the ID attribute, the identity provider should include the NameID claim in the correct format.
