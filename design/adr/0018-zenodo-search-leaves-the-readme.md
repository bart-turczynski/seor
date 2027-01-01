---
status: accepted
date: 2027-01-01
tracking: seor#40
---

# ADR 0018: the Zenodo search badge leaves the README

## Context

[ADR 0007](0007-one-fleet-standard-for-badges-and-checks.md) fixed seventeen
badge slots, the same in the README and as GitLab project badges, and
[ADR 0012](0012-verification-tiers-replace-per-push-ci.md) kept them. Slot 12,
"Zenodo: all software", links to a search page. CRAN checks every link in the
README of a submitted package. On 1 January 2027 that page answered 429 to three
such requests in the audit of raddr, and it has turned the local gate's URL
check red before.

## Decision

The badge of slot 12 is not in any package's README. The website links to the
same page under "All software on Zenodo", in `_pkgdown.yml`. The GitLab project
badges keep it, and the other slots keep their numbers.

This amends ADR 0007, as kept by ADR 0012, in that one respect. It supersedes
neither.

## Consequences

- The README and the GitLab project badges differ by this one badge.
- The link stays on the website, which CRAN doesn't check.
- The DOI badge (slot 11) stays in the README: doi.org answers such requests.
- Do not put a link into a README that refuses automated requests.
- Revisit if Zenodo's search answers them reliably.
