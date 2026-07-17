# Web Document

## Metadata

- title: Claim and verify email domains | Slack
- url: https://slack.com/help/articles/5513043606547-Claim-and-verify-email-domains
- source: Slack Help Center
- domain: slack.com

## Content

# Claim and verify email domains

Slack describes email-domain claiming and verification as a way to make a workspace or Enterprise organization more secure. When an organization claims a domain, the domain can be used to control some Slack Connect invitation behavior. On Enterprise plans, domain claiming can also help prevent members from joining external workspaces with email addresses from restricted company domains.

## Claim and verify domains on Pro and Business+ plans

Workspace Owners and Admins can add and verify claimed domains from workspace settings:

1. Open Slack on desktop.
2. Click **Admin** in the sidebar.
3. Select **Workspace settings**, then open **Security**.
4. Select **Email domains**.
5. Choose **Add Domain**.
6. Enter the domain or wildcard domain to verify.
7. Follow the DNS instructions to create the required TXT record.
8. Return to Slack’s Email Domains page and verify the domain.

Slack says the administrator needs access to Domain Name System settings to confirm that the domain belongs to the organization. Slack instructs administrators to create a DNS TXT record through the domain hosting service. DNS changes may take up to 72 hours to take effect.

## Claim and verify domains on Enterprise plans

Org Owners can manage email-domain verification from Organization settings:

1. Open the organization menu.
2. Go to **Tools & settings**, then **Organization settings**.
3. Open **Security**, then **Email Domains**.
4. Add domains.
5. Choose whether to apply restrictions for joining external workspaces or accepting Slack Connect invitations.
6. Add the required DNS TXT record through the domain hosting service.
7. Return to the Slack admin dashboard and verify the domain.

After verification, Slack can apply domain-claiming restrictions such as limiting Slack Connect invites or preventing members from joining external workspaces with the claimed domain.

## Who can use this feature?

Slack lists Workspace Owners/Admins for Pro and Business+ plans and Org Owners for Enterprise plans. The feature is available on paid plans.

This page provides DNS and domain-ownership verification context. It does not by itself change the Slack workspace URL, data residency region, or enterprise data location.
