# Web Document

## Metadata

- title: Mandatory workspace two-factor authentication | Slack
- url: https://slack.com/help/articles/212221668-Mandatory-workspace-two-factor-authentication
- source: Slack Help Center
- domain: slack.com

## Content

Mandatory workspace two-factor authentication

Workspace Owners, Workspace Admins, Org Owners, and Org Admins can require members and guests to use two-factor authentication when they sign in to Slack. Two-factor authentication is an added sign-in security layer.

Owners and admins on paid plans are required to use 2FA when signing in to Slack, even if mandatory 2FA has not been enabled for the workspace. For workspaces or organizations with single sign-on enabled, owners and admins who can bypass SSO and sign in with their email address and password are required to use 2FA.

Require 2FA for email sign-in

For Free, Pro, and Business+ plans:

1. From desktop, click Admin in the sidebar.
2. Select Workspace settings, then click Security.
3. Next to Two-factor authentication for email sign-in, click Edit.
4. Check the box next to Require members to have 2FA set up.
5. If needed, choose Authenticator apps only to prevent people from using SMS for 2FA.
6. Click Save.

For Enterprise plans:

1. From desktop, click the organization name in the sidebar.
2. Hover over Tools & settings, then click Organization settings.
3. In the sidebar, click Security, then Security settings.
4. Next to Two-factor authentication for email sign-in, click Edit.
5. Check the box to require members to have 2FA set up.
6. If needed, choose Authenticator apps only.
7. Click Save.

Members receive an email and a Slack notification to help them set up 2FA. People who do not set up 2FA within 24 hours are signed out of Slack and prompted to set up 2FA before they can sign in again. New members must set up 2FA before signing in.

See who has 2FA set up

Workspace Owners and Admins can see which members have 2FA set up from Workspace settings under People. In an Enterprise organization, Workspace Owners and Admins can use Manage members and filter by authentication status. Slack notes that 2FA status can only be seen at the workspace level at this time.

Restore access for locked-out members

If a member gets locked out, Workspace Owners and Admins can temporarily turn off 2FA for that person. On the member’s next sign-in attempt, they will be prompted to set up 2FA again.

For Free, Pro, and Business+ plans:

1. From desktop, click Admin in the sidebar.
2. Select Workspace settings, then click People.
3. Click the three dots icon next to the member’s name.
4. Click Disable 2FA.

For Enterprise plans:

1. From desktop, click the organization name in the sidebar.
2. Select Tools & settings, then click Manage members.
3. Click the three dots icon to the right of the member’s name.
4. Choose Disable 2FA.

Only the Workspace Primary Owner can turn off 2FA for Workspace Owners. Only Workspace Owners can turn off 2FA for Workspace Admins.

Use 2FA with single sign-on

Workspace Owners and Admins can set up 2FA alongside SAML single sign-on. Slack recommends setting up 2FA with the identity provider. If Google authentication is used with Slack, set up two-step verification with Google.
