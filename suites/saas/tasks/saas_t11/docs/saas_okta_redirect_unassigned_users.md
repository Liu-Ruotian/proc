# Web Document

## Metadata

- title: Redirect unassigned users to a custom error page
- url: https://help.okta.com/oie/en-us/content/topics/apps/apps-redirect-unassigned-users.htm
- source: Okta Help Center
- domain: help.okta.com

## Content

# Redirect unassigned users to a custom error page

Okta lets administrators decide what happens when an end user tries to access an app integration to which they are not assigned. The administrator can send unassigned users to a default Okta error URL or to a custom error page URL.

Unassigned users are more likely to reach this situation when an organization uses embedded application links in a portal or on another site outside Okta. In those cases, a user can attempt to open the app link even though the user does not have that app assigned.

## Configuration steps

The administrator opens the Okta Admin Console and goes to Applications, then Applications. After selecting the relevant app integration, the administrator opens the General tab and edits the App Embed Link section.

In the Application Access Error Page setting, the administrator can choose between using the organization-level error page setting or using an application-specific custom error page URL. The organization-level option redirects unassigned users to the default URL configured under custom error pages. The application-specific option lets this one app integration override the organization-level setting. The administrator saves the change after choosing the desired option.
