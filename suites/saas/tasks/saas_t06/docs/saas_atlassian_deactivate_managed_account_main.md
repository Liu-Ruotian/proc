# Web Document

## Metadata

- title: Deactivate a managed account | Atlassian Support
- url: https://support.atlassian.com/user-management/docs/deactivate-a-managed-account/
- source: Atlassian Support
- domain: support.atlassian.com

## Content

Deactivate or reactivate a managed account

An organization administrator can deactivate and reactivate Atlassian accounts that the
organization manages. These controls change the active or inactive lifecycle state of the
managed Atlassian account.

What the Reactivate account control establishes

For a locally managed account, an organization administrator can use Atlassian
Administration to reactivate the account. Go to Directory, open Managed accounts, select the
user, and choose Reactivate account.

The presence of a Reactivate account control does not, by itself, establish where Jira or
Confluence application access is administered. Account lifecycle state, application
assignment, and group-based product access can be separate records.

Review provisioning before choosing the recovery control

If the account record shows an active user-provisioning link, or the access change followed
a directory membership event, review the user-provisioning guidance before using a local
lifecycle action. That guidance determines how provisioned application assignments and
synchronized groups are administered.

Do not treat an available Reactivate account button as proof that local lifecycle handling
will repair a directory-linked application-access change. This managed-account page defines
the local lifecycle control; it does not select the recovery branch for a provisioned
application or group record.

Who can perform local lifecycle actions

Organization administrators can deactivate or reactivate managed accounts in Atlassian
Administration when local account lifecycle management applies. Deactivation prevents the
account from using Atlassian account services. Reactivation restores the account lifecycle
state and starts billing again where applicable.

Local reactivation procedure

1. Open Atlassian Administration and select the organization.
2. Select Directory, then Managed accounts.
3. Select the account.
4. Choose Reactivate account and follow the prompts.

Before using this procedure for a directory-linked access case, identify whether the missing
access is an Atlassian account-lifecycle state or a provisioned application or group record.
