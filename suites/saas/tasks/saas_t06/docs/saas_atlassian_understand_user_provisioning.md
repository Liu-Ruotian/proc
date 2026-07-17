# Web Document

## Metadata

- title: Understand user provisioning | Atlassian Support
- url: https://support.atlassian.com/provisioning-users/docs/understand-user-provisioning/
- source: Atlassian Support
- domain: support.atlassian.com

## Content

Understand user provisioning

User provisioning connects an identity-provider directory to an Atlassian organization.
Users, account attributes, application assignments, and selected groups can be synchronized
from the external directory into Atlassian.

Identity-provider records control provisioned users and groups

After an Atlassian account is linked to an identity-provider user, supported account and
group updates are made in the identity provider and synchronized to Atlassian. Groups
provisioned from the identity provider are read-only in Atlassian Administration. Their
membership cannot be durably changed from the Atlassian group screen.

Application assignment and synchronized-group changes

Synced groups can grant Jira and Confluence application access. Removing a user from an
identity-provider application assignment or from a synchronized access group can remove the
corresponding Atlassian application access during provisioning.

When application access was removed because the identity-provider application assignment or
a synchronized-group membership was removed, restore that missing assignment or membership
in the connected identity provider. After the identity-provider record is corrected, allow
the next provisioning cycle to synchronize the record to Atlassian, or use a supported sync
action to refresh the corrected record.

If the provisioning link remains active and the identity-provider record remains
unassigned, later synchronization continues to represent that upstream assignment and group
state in Atlassian.

Distinguish assignment restoration from link correction

Use assignment or group restoration when the directory link is valid but the application
assignment or synchronized membership is missing. Directory-link correction is a different
procedure used when the link itself is incorrect or intentionally being retired. Do not
unlink provisioning merely to bypass a valid identity-provider application-access state.

Supported lifecycle operations

Provisioning supports creating, linking, updating, activating, deactivating, and deleting
user accounts from the identity provider. It also synchronizes supported group membership
changes. Administrators should use the connected identity provider for records governed by
the active provisioning connection.
