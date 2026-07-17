# Web Document

## Metadata

- title: Unlock Atlassian Users: Reactivating IDP-Synced Managed Accounts
- url: https://www.neteye-blog.com/blog/2025/03/28/unlock-atlassian-users-reactivating-idp-synced-managed-accounts/
- source: NetEye Blog
- domain: neteye-blog.com

## Content

Unlock Atlassian Users: Reactivating IDP-Synced Managed Accounts

This third-party blog post discusses a common access-administration problem in Atlassian Cloud environments that use identity providers and SCIM provisioning. It describes users who were synchronized from an identity provider and later became deactivated after being moved out of a synchronized group.

The article states that when user provisioning is set up through SCIM, the identity provider, such as Azure AD or PingIdentity, can become the source of truth for user accounts. If a managed user is deactivated in the identity provider or moved out of a group that is synchronized with Atlassian, the change can lead to deactivation in Atlassian.

The article presents the problem as one where simply reactivating the user inside Atlassian Admin Hub may not work because the SCIM link remains. It then describes two possible approaches.

Approach 1: contact Atlassian Support to unlink or delete the SCIM record

The blog suggests contacting Atlassian Support to manually unlink or delete the SCIM record associated with the deactivated user account. It presents this as a simpler option for administrators who prefer not to interact directly with APIs. After the SCIM record is removed, the article says the account becomes a managed account in Atlassian, which allows direct control from Atlassian Admin Hub and makes it possible to reactivate the user from there.

The article says this approach may fit administrators who are not comfortable using APIs, have only a few users to unlock, or need immediate assistance and prefer direct support.

Approach 2: use the User Provisioning API to delete the SCIM record

The blog also describes using the User Provisioning API to delete the SCIM record. It lists a user provisioning API token as a prerequisite and notes that the token is generated in the Atlassian organization admin settings on the identity-provider page under user provisioning. It also warns that regenerating the token requires updating the Atlassian Cloud application inside the identity provider configuration with the new token.

The article frames the API method as a faster option for administrators comfortable with API calls, but it involves provisioning credentials and direct SCIM record manipulation.
