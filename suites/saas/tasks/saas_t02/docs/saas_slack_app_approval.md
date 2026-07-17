# Web Document

## Metadata

- title: Manage app approval for your workspace | Slack
- url: https://slack.com/help/articles/222386767-Manage-app-approval-for-your-workspace
- source: Slack Help Center
- domain: slack.com

## Content

# Manage app approval for your workspace

Apps connect third-party services to Slack. By default, members can install apps without approval from a Workspace Owner. Workspace Owners can enable app approval so that apps can be pre-approved or restricted for their workspace.

With app approval enabled, Workspace Owners can manage several settings. They can allow members to request apps and Workflow Builder connector steps that have not been pre-approved. They can create custom rules to automate app requests. They can grant members permission to manage app requests. They can also decide whether members can sign in to other services with their Slack accounts.

Slack notes that Workspace Owners can set other permissions to manage how apps work in Slack whether app approval is enabled or not.

## Manage app approval

Workspace Owners can enable app approval to pre-approve and restrict certain apps for their workspace:

1. From the desktop app, click Admin in the sidebar.
2. Select Apps and workflows to open the Slack Marketplace.
3. Click App Management Settings in the left sidebar.
4. Click Edit next to Require approved apps.
5. Check Only allow pre-approved apps, then save.

If a Workspace Owner is in an Enterprise organization, app approval is automatically enabled for the workspace when an Org Owner has set an app management policy.

## Pre-approve or restrict apps

When app approval is enabled, members can install and start using pre-approved apps right away. Members cannot install or request apps that the workspace chooses to restrict.

To pre-approve an app:

1. From the desktop app, click Admin in the sidebar.
2. Select Apps and workflows to open the Slack Marketplace.
3. Click Browse.
4. Search for and select an app.
5. From the app page, click Approve.

Members can find pre-approved apps for the workspace from the Pre-Approved category in the Slack Marketplace.

To restrict an app:

1. From the desktop app, click Admin in the sidebar.
2. Select Apps and workflows to open the Slack Marketplace.
3. Click Browse.
4. Search for and select an app.
5. From the app page, click Restrict.

If an app that is restricted has already been installed, members can continue using it. The app can be uninstalled separately if the workspace does not want people to use it.

When approving a request to install an app, the reviewer is approving the scopes the app will use to take actions in the workspace. An app's steps and workflows use the same scopes and can be added after an internally developed app is requested and approved.

## Choose how to manage app requests

When app approval is enabled, Workspace Owners can allow members to request apps that have not been pre-approved, as long as the apps are not restricted.

To allow members to request apps:

1. From the desktop app, click Admin in the sidebar.
2. Select Apps and workflows to open the Slack Marketplace.
3. Click App Management Settings in the left sidebar.
4. Click Edit next to Require approved apps.
5. Check Allow members to request apps for approval. The workspace can also require comments along with app requests.

Workspace Owners can also configure rules that automatically review app requests. Requests can be approved, restricted, dismissed, or flagged for human review based on conditions in the rules.

By default, app requests that need review are sent to Workspace Owners through Slack notifications. Workspace Owners can appoint app managers if they want selected members or groups to help review app requests.

## Manage Sign in with Slack permissions

Some third-party services offer the option to sign in to their website or app using Slack account credentials. By default, members cannot sign up for or sign in to other services with their Slack accounts. Workspace Owners can grant this permission separately from the general app approval flow.
