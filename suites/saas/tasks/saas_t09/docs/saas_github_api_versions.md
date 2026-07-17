# Web Document

## Metadata

- title: API Versions - GitHub Docs
- url: https://docs.github.com/en/rest/about-the-rest-api/api-versions?apiVersion=2026-03-10
- source: GitHub Docs
- domain: docs.github.com

## Content

The GitHub REST API is versioned. Breaking changes normally appear in a new API version, while additive non-breaking changes are available in supported versions. GitHub states that when a new REST API version is released, the previous version remains supported for at least twenty-four months.

Requests can specify a version through the `X-GitHub-Api-Version` header. Requests without the header default to `2022-11-28`. A request that specifies an API version that is no longer supported receives `410 Gone`.

The supported-version table lists `2026-03-10` with no scheduled end of support and `2022-11-28` with an end-of-support date of March 10, 2028.

GitHub also documents exceptions to standard versioning. In rare cases, security, availability, reliability, or low-usage service considerations can cause a change outside the normal version cadence. GitHub communicates those changes through release notes, changelogs, or direct communication.

The version-support table therefore should not be used to infer that every response-shape change is impossible while a version remains supported. A task-specific changelog can describe a behavior change that must be evaluated separately from retirement of the entire API version.
