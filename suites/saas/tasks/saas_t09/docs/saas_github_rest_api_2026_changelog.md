# Web Document

## Metadata

- title: REST API version 2026-03-10 is now available - GitHub Changelog
- url: https://github.blog/changelog/2026-03-12-rest-api-version-2026-03-10-is-now-available/
- source: GitHub Blog / GitHub Changelog
- domain: github.blog

## Content

GitHub announced that REST API version `2026-03-10` is available. This version introduces breaking changes to the REST API. The announcement directs integrators to the breaking changes documentation for the full list of changes and upgrade guidance.

The announcement explains that non-breaking changes continue to be available across all supported API versions. Examples of non-breaking changes include new endpoints, optional parameters, and additional response fields.

For existing integrations, version `2022-11-28` continues to be fully supported for at least twenty-four months from the release of the new version. Requests that do not include the `X-GitHub-Api-Version` header continue to default to `2022-11-28` while that default version remains supported.

When an integration is ready to upgrade, the path is to review the new version documentation, make necessary changes for breaking changes, update the `X-GitHub-Api-Version` header to `2026-03-10`, and verify that the integration works with the new API version.

The announcement also notes that GitHub will continue to communicate future API version releases through the GitHub Changelog. Integrators are encouraged to adopt the new version when appropriate, but the announcement does not say every existing integration must immediately upgrade on the release date.

This page is useful for distinguishing a current API-version migration issue from a generic service incident. A service incident can explain broad unavailability or component degradation, while a versioning change requires checking the exact API version, endpoint behavior, breaking changes, and support window used by the integration.
