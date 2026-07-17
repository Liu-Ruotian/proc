# Web Document

## Metadata

- title: How to Manage Account Sync Actions in Atlassian Admin Hub | Atlassian Cloud | Atlassian Support
- url: https://support.atlassian.com/atlassian-cloud/kb/how-to-manage-account-sync-actions-in-atlassian-admin-hub/
- source: Atlassian Support
- domain: support.atlassian.com

## Content

How to manage account sync actions in Atlassian Admin Hub

Sync account asks Atlassian to read the current linked SCIM record again. It can be useful
when administrators need to refresh a linked record or retry synchronization after a
transient sync failure.

Stop syncing account breaks the link between the Atlassian account and the SCIM record. It
is intended for an approved directory-link correction or an intentional transition to local
account management.

This page describes what the sync controls do. It does not determine whether a particular
missing-access case is an account-lifecycle issue, an application-assignment issue, a
synchronized-group issue, or an incorrect directory link.

Before using either action, establish the recovery branch from the managed-account lifecycle
guidance, the user-provisioning behavior guidance, and the current account records. Do not
use a sync control as a substitute for selecting the correct control plane.
