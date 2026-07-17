# Web Document

## Metadata

- title: Upcoming changes to GitHub Events API payloads - GitHub Changelog
- url: https://github.blog/changelog/2025-08-08-upcoming-changes-to-github-events-api-payloads/
- source: GitHub Blog / GitHub Changelog
- domain: github.blog

## Content

GitHub announced changes to the Activity Events API intended to reduce payload size and improve freshness and scalability.

The change removes selected details from event payloads while retaining identifiers that applications can use to retrieve detailed information from the standard REST API. Pull request events no longer include several expensive-to-generate details. Push events no longer include some commit summaries and counts. The `author_association` field is removed from multiple event types, including pull request, pull request review, pull request review comment, issue, issue comment, commit comment, and discussion events.

GitHub scheduled an initial brownout test for September 8, 2025 and implementation of the changes for October 7, 2025.

Applications that rely on fields no longer included in Activity Events API payloads should review their integration. The removed information remains available through the corresponding standard REST API endpoints when an application needs those details.

This announcement concerns the shape of Activity Events API responses. It does not say that REST API version `2022-11-28` was retired, and it does not by itself establish whether a separate GitHub service incident caused a particular failed request.
