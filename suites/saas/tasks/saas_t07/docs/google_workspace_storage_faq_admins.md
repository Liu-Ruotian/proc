# Web Document

## Metadata

- title: Google Workspace storage FAQ for admins
- url: https://knowledge.workspace.google.com/admin/storage/google-workspace-storage-faq-for-admins
- source: Google Workspace Help
- domain: knowledge.workspace.google.com

## Content

# Google Workspace storage FAQ for admins

Google Workspace storage is shared across Google Drive, Gmail, and Google Photos. Most Workspace editions use pooled storage, where licenses contribute to a combined organizational storage pool. The amount available depends on the Workspace edition, the number and type of licenses, and any additional storage attached to the organization.

Administrators can review organization-wide storage use in the Admin console. The storage page shows the total limit and how use is distributed across users, shared drives, and Workspace services. Access to detailed storage information requires the appropriate administrator privilege.

## What happens when a storage limit is exceeded

A user who exceeds a storage limit assigned by an administrator or by a license can experience immediate service restrictions.

Organization-wide pooled storage enforcement follows a different timeline. When an organization first exceeds its pooled storage limit, Google Photos additions are affected first. Drive and collaborative-content restrictions apply when the organization has exceeded its limit by 25 percent or has remained over the limit for 14 days, whichever happens first.

At that enforcement point, users cannot add new files or images to Google Drive or create new files in Docs, Sheets, Slides, Drawings, or Forms. Affected files can still be viewed and downloaded, while some editing, copying, form submission, and Meet recording functions are restricted until storage use is reduced.

An organization that is only slightly over its pooled limit for a short period has not necessarily reached the Drive enforcement condition described above. Administrators should review the actual storage amount, the date the organization first exceeded the limit, and any separate user or shared-drive limits before attributing an upload failure to pooled-storage enforcement.

Drive also has separate upload and item limits. Those limits are distinct from organization-wide pooled storage and should be evaluated independently when the error or status indicates a different restriction.
