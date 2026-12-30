---
status: accepted
date: 2026-12-29
tracking: seor#25
---

# ADR 0017: seor becomes rseo

## Context

The package was called `seor`. CRAN's policy forbids a name that differs only in
case from "any current or past CRAN package", and `seoR` was on CRAN from
January to June 2018. The incoming check reported that clash as an ERROR.
Asked for an exception, CRAN said to choose another name (reported on 29
December 2026). The owner chose `rseo`, which on that day matched nothing on
CRAN, in its archive or on Bioconductor, ignoring case.

No version of `seor` was on CRAN. Version 0.1.0 exists as a tag, a GitLab
release and a Zenodo record.

The clash was also the lasting reason for the package's exception from the
incoming check ([ADR 0004](0004-cran-incoming-runs-everywhere-except-seor.md),
carried forward by [ADR 0012](0012-verification-tiers-replace-per-push-ci.md)).
A second reason remains: `sitemapr` is not on CRAN, and the incoming check
reports a WARNING for a hard dependency that is not. `t2-ascran` fails on a
WARNING.

## Decision

**The package and its functions are called rseo.**
`seor_packages()` and `seor_conflicts()` become `rseo_packages()` and
`rseo_conflicts()`, and the class `seor_conflicts` becomes `rseo_conflicts`.
There are no aliases under the old names. The next version stays 0.2.0, and the
Zenodo concept DOI stays the same.

**The addresses change in a step of their own.** The GitLab project, the GitHub
mirror and the site get the new name only after the redirects from the old
addresses are ready, and one commit then changes those addresses here.

**r-universe goes first.** Its entry must carry the name in `DESCRIPTION`, so
the entry changes right after the name lands on `main`. The links to its page
follow once it has built rseo: until then the new page answers 404, and the URL
check fails on that.

**History keeps the name seor:** NEWS entries up to 0.1.0, accepted ADRs, ticket
IDs (`SEOR-…`), issue references (`seor#25`), recorded measurements, and the
0.1.0 release with its DOI. So does the namespace string that the logo IDs are
made from, because a new one would change the IDs of every member's logo.

**Scripts that the members carry as copies keep their comments** until the next
fleet sweep. A changed copy here would differ from eight others.

**The incoming exception ends before the first CRAN submission.** The change
that drops the last `Remotes:` line also deletes `FLEET_INCOMING: "false"`.
Until then the switch stays, for `sitemapr` alone.

## Consequences

- From rseo's first CRAN submission on, the incoming check runs in `t2-ascran`
  in every package of the fleet. Only pslr's remote half is still off.
- GitLab and GitHub redirect the old addresses only as long as no project is
  created under the old name. Never create one, not even for a redirect page.
  GitLab Pages redirects nothing by itself: the namespace's root site has to.
- The members' logos carry the old name in their metadata. `logo-metadata.py
  --check` reports drift for all eight until each is regenerated, which is part
  of the member's next release: the logo is in its tarball.
- Do not add aliases for the old function names, and do not rename history.
