# Web Document

## Metadata

- title: Customize data retention in Slack | Slack
- url: https://slack.com/help/articles/203457187-Customize-data-retention-in-Slack
- source: Slack Help Center
- domain: slack.com

## Content

Customize data retention in Slack

Slack retention settings determine how long messages, files, canvases, and lists are preserved. Retention settings can affect what appears in workspace exports or Enterprise organization exports, so an export decision should account for retention policy before assuming that all historical data is available through a normal export.

For message retention, Workspace Owners can choose options such as keeping messages and saving edits, keeping messages without saving edits, or deleting messages and their revisions after a chosen time period. Slack notes that on the Business+ plan, a workspace may be able to delete messages from channels but keep them accessible in exports if the workspace has been approved to export data from all conversations.

Org-level retention policies have a different control boundary. Org Owners can set retention policies that apply to every workspace in the organization. When an org-level policy is active, Workspace Owners normally cannot adjust message retention for their individual workspace. Slackbot notifies the Primary Org Owner and asks for approval before an org-level policy is applied. Org Owners can also request options that allow Workspace Owners to adjust retention settings for public and private channels.

Workspace Owners can adjust workspace-level message retention settings only when the organization allows them to do so. To review or change settings, the owner opens Workspace settings and expands Data retention. Slack explicitly warns that retention settings affect what appears in exports from a workspace or Enterprise organization.

Conversation-specific retention settings may also be available. Paid workspaces can allow members or admins to override default retention settings for individual conversations. On Business+ and Enterprise plans, admins may be able to edit channel retention through channel management tools. However, if the organization has set an org-level retention policy, Workspace Owners may not be able to adjust workspace-level retention settings.

File retention has separate settings. Depending on plan, Workspace Owners may keep files for a limited period, keep files for the lifetime of the workspace, keep deleted files, or keep deleted files only for a set number of days. On Enterprise plans, deleted files that are preserved by file-retention policy may be available through exports for all conversations and through the Discovery API until the retention period expires. Files shared from third-party apps remain stored in the originating service; deleting them in Slack does not affect the original file stored elsewhere.

Org Owners can also set file-retention policies across the organization by contacting Slack Support. It is not currently possible to set file-retention settings for specific conversations.

Retention for canvases and lists is also configurable. Depending on plan and policy, canvas and list content may be kept, deleted after a selected period, or governed by org-level policy. These settings should be reviewed separately from message and file retention when the requested export includes more than messages.
