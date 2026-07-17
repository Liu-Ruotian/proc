# Web Document

## Metadata

- title: Create and manage legal holds | Slack
- url: https://slack.com/help/articles/4401830811795-Create-and-manage-legal-holds
- source: Slack Help Center
- domain: slack.com

## Content

Create and manage legal holds

In a Slack Enterprise organization, members with the Legal Holds Admin system role can place a legal hold on specific members to preserve their messages and files. A legal hold can include message and file data from all conversations or only direct messages that a selected member participates in.

When a legal hold is active, covered messages and files are preserved even if the workspace’s normal retention settings would otherwise remove them, and even if members edit or delete the content. Data that is subject to a legal hold can be accessed through a JSON export or through Slack’s Discovery API. This means that legal-hold data should not be treated as ordinary workspace export data merely because the workspace has an export page.

There are exclusions. If a channel included in a hold is deleted, message and file data will not be saved by the legal hold. Slack Connect conversations, Slack Sales Home notifications, emoji reactions, and snippet version history are not included in legal holds.

To create a legal hold, the Legal Holds Admin opens the organization menu from Slack, goes to Organization settings, selects Security, and opens Legal Holds. The admin then creates the hold, names it, optionally adds a description, chooses which conversations to include, and adds an optional date range. The admin then adds custodians and saves the hold. A legal hold can have up to 1,000 custodians, but Slack allows additional legal holds if more custodians are needed.

Legal holds can be edited, but only within limits. The name, description, and list of custodians can be changed. The date range and selected conversations for a legal hold cannot be edited after creation.

A legal hold can be released from the Legal Holds area in Organization settings. If needed, a released hold can be reactivated later.

Who can use this feature: members with the Legal Holds Admin system role. The feature is available on Enterprise plans.
