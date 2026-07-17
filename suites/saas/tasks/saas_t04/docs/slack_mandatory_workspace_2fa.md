# Web Document

## Metadata

- title: Mandatory workspace two-factor authentication | Slack
- url: https://slack.com/help/articles/212221668-Mandatory-workspace-two-factor-authentication
- source: Slack Help Center
- domain: slack.com

## Content

# Mandatory workspace two-factor authentication

Slack describes mandatory workspace two-factor authentication as an added layer of security that owners and admins can require for members and guests when they sign in to Slack.

## How 2FA works

Members receive a verification code on their mobile device and enter that code with their Slack password. By default, members can choose between SMS text message and authentication-app methods, although owners and admins on paid plans may restrict SMS use.

On paid plans, owners and admins are required to use 2FA when signing in to Slack even if mandatory 2FA is not enabled. For workspaces or organizations with SSO enabled, only owners and admins can bypass SSO to sign in with email address and password, and those users are required to use 2FA. If SSO is used, Slack recommends setting up 2FA through the identity provider.

## Turn on mandatory 2FA

Slack gives administrative steps for enabling mandatory 2FA from workspace or organization security settings. Owners and admins can require members to have 2FA set up and can choose whether authenticator apps must be used instead of SMS. Members who do not set up 2FA within the stated setup window may be signed out and prompted to set up 2FA before they can sign in again.

## See who has 2FA set up

Workspace Owners and Admins can filter member lists by two-factor authentication status. In Enterprise organizations, owners and admins can use organization management screens to view members with 2FA.

## Restore access for locked-out members

If a member is locked out because of 2FA, Workspace Owners and Admins can temporarily disable 2FA for that person. On the next sign-in attempt, the member will be prompted to set up 2FA again. For Enterprise organizations, Org Owners and Admins can perform a similar temporary disable action. Slack also notes role limits for disabling 2FA for owners or admins.

## Use 2FA with single sign-on

Workspace Owners and Admins can set up 2FA alongside SAML SSO, but Slack points them to setting up 2FA through the identity provider. In workspaces where SSO is optional, members may use either SSO or email address and password. Slack says 2FA in Slack is turned off when a member connects or binds their SSO account.
