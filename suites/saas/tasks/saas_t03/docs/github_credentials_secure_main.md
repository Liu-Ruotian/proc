# Web Document

## Metadata

- title: Keeping your API credentials secure - GitHub Docs
- url: https://docs.github.com/en/rest/authentication/keeping-your-api-credentials-secure
- source: GitHub Docs
- domain: docs.github.com

## Content

# Keeping your API credentials secure

Follow GitHub's practices for keeping API credentials and tokens secure.

## Choose an appropriate authentication method

Choose the authentication method that matches the task being performed. For personal API use, a personal access token can be used. For access on behalf of an organization or another user, GitHub recommends creating a GitHub App. For GitHub Actions workflows, use the built-in `GITHUB_TOKEN` where it fits the workflow.

## Limit credential permissions

When creating a personal access token, select only the permissions or scopes needed for the work and set an expiration for the shortest practical period. GitHub recommends fine-grained personal access tokens instead of personal access tokens (classic) where possible. A token can only act with the access available to its owner and with the permissions granted to the token. It cannot add access that the owner does not already have.

When creating a GitHub App, choose the minimum permissions the app needs. For GitHub Actions, give `GITHUB_TOKEN` only the minimum permissions needed by the workflow.

## Store authentication credentials securely

Treat authentication credentials as sensitive secrets. Do not share credentials through unencrypted messaging or email. Do not pass a personal access token as plain text on the command line. Do not push unencrypted tokens, keys, or other authentication credentials to a repository, even if the repository is private.

GitHub points users to secret scanning for discovering tokens, private keys, and other secrets that were pushed to a repository, and for blocking future pushes that contain secrets. For automation that needs API access, store credentials in encrypted GitHub Actions secrets or Codespaces secrets rather than embedding them directly in scripts or source code.

## Limit who can access credentials

Do not share a personal access token with other people. If an integration needs to act for an organization or another user, consider a GitHub App instead of passing around a personal token. If a team needs shared credentials, use a secure shared credential system or key vault and control access with identity and access management.

## Use credentials securely in code

Never hardcode tokens, keys, app secrets, or other authentication credentials into code. Use a secret manager or an encrypted secret store. If you discover that a credential has been exposed, prepare to remediate it by revoking or replacing the affected credential and updating dependent systems.
