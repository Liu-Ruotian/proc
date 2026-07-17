# Web Document

## Metadata

- title: Require admin approval for invitations to Slack | Slack
- url: https://slack.com/help/articles/115004854783-Require-admin-approval-for-invitations-to-Slack
- source: Slack Help Center
- domain: slack.com

## Content

# Require admin approval for invitations to Slack

By default, members, but not guests, can invite new members to a Slack workspace. Workspace Owners and Workspace Admins can change the invitation permission so that invitations must be requested and approved. When an invitation request is approved or denied, Slack notifies the member who submitted the request.

## Manage invitation permissions

Workspace Owners and Workspace Admins can manage whether workspace invitations require approval:

1. From the desktop app, click **Admin** in the sidebar.
2. Select **Workspace settings**.
3. Open the **Permissions** tab.
4. Next to **Invitations**, click **Expand**.
5. Check or clear **Require admin approval**.
6. Save the setting.

Slack notes that only owners and admins can manage guest accounts. Owners and admins approve members' requests to invite guests.

## Manage where invitation requests are sent

When admin approval is required, the workspace can choose where invitation requests are delivered. Requests may be sent to all admins through Slack notifications or routed to a specific Slack channel.

To configure request routing, an owner or admin opens Workspace settings, selects the Permissions tab, expands Invitations, confirms that admin approval is required, and chooses whether requests should go to all admins or to a selected channel.

## Enterprise invitation-request management

On Enterprise plans, Org Owners and Org Admins can use Slack APIs to build a custom invitation-request management app. Such an app may connect Slack invitation requests to an identity provider or IT ticketing system. When an organization installs a custom invitation-request management app, invitation requests are routed to Org Owners and Org Admins rather than Workspace Owners and Workspace Admins.

This feature is available to Workspace Owners and Workspace Admins on all Slack plans. The article describes the official approval model and request-routing behavior; the workspace's own access policy determines whether a particular target and scope are subject to that model.
