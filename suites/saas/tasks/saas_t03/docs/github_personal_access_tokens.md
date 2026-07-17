# Web Document

## Metadata

- title: Managing your personal access tokens - GitHub Docs
- url: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens
- source: GitHub Docs
- domain: docs.github.com

## Content

# Managing your personal access tokens

Personal access tokens can be used instead of a password when authenticating to GitHub from the command line or with the GitHub API. Access tokens should be handled like passwords.

## About personal access tokens

A personal access token is intended to access GitHub resources on behalf of the user who generated it. For access on behalf of an organization, or for a long-lived integration, GitHub recommends using a GitHub App. A token can perform actions only within the capabilities of the token owner and within the scopes or permissions granted to that token.

GitHub supports fine-grained personal access tokens and personal access tokens (classic). GitHub recommends fine-grained tokens where they can be used. Fine-grained tokens are more controllable, but they do not yet support every task that a classic token can perform. Both token types are tied to the user who created them and may become inactive if the user loses access to the relevant resource.

Classic personal access tokens are less secure and can grant broad access across repositories and organizations that the owner can access. GitHub automatically removes personal access tokens that have not been used in a year, and GitHub recommends setting an expiration date.

## Keeping personal access tokens secure

Before creating a new personal access token, consider whether a more secure authentication method is available. The GitHub CLI or Git Credential Manager can avoid manually creating a token for command-line use. For GitHub Actions, consider the built-in `GITHUB_TOKEN` before creating a personal token.

If a personal token is necessary, store it securely. A personal token used by a script can be stored as a GitHub Actions secret or a Codespaces secret and used from that environment rather than being copied into scripts.

## Creating a fine-grained personal access token

To create a fine-grained personal access token, verify the email address, open account settings, choose Developer settings, select Personal access tokens, and choose Fine-grained tokens. When generating a token, provide a token name, set an expiration, select the resource owner, choose repository access, and grant the minimum permissions needed.

If the selected resource owner is an organization that requires approval for fine-grained personal access tokens, the token is marked pending until an organization administrator reviews it. Until approval, the token can only read public resources. Organization owners may be automatically approved depending on the organization policy.

## Creating or deleting tokens

GitHub also documents creating a personal access token (classic), deleting a token, and using a token on the command line. These operations occur through GitHub account settings and Developer settings, not through an external migration service.
