# Web Document

## Metadata

- title: Manage app requests for your workspace | Slack
- url: https://slack.com/help/articles/360024269514-Manage-app-requests-for-your-workspace
- source: Slack Help Center
- domain: slack.com

## Content

# Manage app requests for your workspace

If app approval is turned on for a workspace, members can request apps and workflow connector steps they would like to use in Slack. By default, only Workspace Owners can review app requests. Workspace Owners can also allow other members to review requests by appointing them as app managers.

## What to expect

App requests are sent to all Workspace Owners and app managers. Depending on the workspace settings, requests may be delivered through messages from Slack or routed to a channel.

Workspace Owners and app managers can approve apps for all members of a workspace to use, or restrict them. If an app contains optional scopes, Workspace Owners and app managers can choose which scopes to approve to customize which actions the app can take.

Members may need to request apps that are already installed to a workspace if the app developer changes the scopes. Workspace Owners can set up automations to approve app requests based on predetermined conditions.

## Review app requests

App requests include the name of the app, the requester, a list of permissions or scopes the app can access in Slack if approved, and additional comments if available.

To review requests:

1. When a request is received, open the notification from Slack or the channel where requests are sent.
2. To approve the request, select Review and Approve for Workspace. If the app contains optional scopes, select which scopes to allow, then approve.
3. To deny the request and prevent all members from requesting or installing the app, select Review and Restrict for Workspace. Review the details, then restrict.

When the status of a request changes, Slack updates the original request message so all app managers can see the action.

Workspace Owners and app managers can also approve, restrict, or cancel pending requests from the Requests to install tab on the Apps page in the Slack Marketplace.

## Scope change requests

Scopes are permissions that govern what an app can do and access when installed to a Slack workspace. If an app developer changes the scopes of an app after it was installed, members may need to request the app again so a Workspace Owner or app manager can review the new scopes.

If an app manager restricts an app's new scopes, members can continue using the existing version of the app, but cannot install or use the updated version.

In an Enterprise organization, org-level app requests for apps with scope changes are sent to Org Owners and Org Admins in a message from Slack.

## Who can use this feature

This feature is for Workspace Owners and members with permission to manage apps. It is available on all plans.
