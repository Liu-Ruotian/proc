# Web Document

## Metadata

- title: Managing private keys for GitHub Apps - GitHub Docs
- url: https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps
- source: GitHub Docs
- domain: docs.github.com

## Content

# Managing private keys for GitHub Apps

GitHub Apps use private keys to authenticate as the application itself. A private key is used to sign a JSON Web Token, which can then be used to request an installation access token.

## About private keys for GitHub Apps

After a GitHub App is created, a private key must be generated before the app can make GitHub API requests as itself. GitHub allows multiple private keys for an app. Multiple keys can be used to rotate keys without downtime if a key is compromised. If an app already has the maximum number of keys, delete an existing key before creating another one.

Private keys do not expire automatically. They must be manually revoked or deleted when they are no longer trusted or no longer needed. Keep private keys secure.

## Generating private keys

To generate a private key, open GitHub, click the profile picture, and navigate to account settings. For an app owned by a personal account, use personal settings. For an app owned by an organization, open the organization's settings. In Developer settings, open GitHub Apps, select the app, and generate a private key under the Private keys section. GitHub downloads the private key file to the computer and keeps only the public part.

## Verifying private keys

GitHub shows a fingerprint for each private and public key pair. To verify that a private key matches a public key stored in GitHub, generate a fingerprint locally from the private key and compare it with the fingerprint shown in the GitHub App settings.

## Deleting private keys

A lost or compromised private key can be removed by deleting it from the GitHub App settings. If the app has only one key, generate a new key before deleting the old one. Deleting a key requires navigating to the relevant account or organization settings, opening Developer settings, selecting GitHub Apps, editing the app, and deleting the selected key from the Private keys area.

## Storing private keys

A GitHub App private key is a high-value secret. GitHub recommends storing the key in a key vault where possible. A key vault can allow signing operations while preventing the key from being read back out. Storing the key as an environment variable is weaker because anyone with access to the environment may be able to read it. Do not hard-code a private key in application code, even in a private repository.
