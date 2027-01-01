# rseo architecture

The living map of how this project is put together: directories, responsibilities,
seams, and invariants. Unlike a spec, this file must be true *right now* — it
describes the current structure, not a plan or a history.

Keep it coarse. Name directories and what they own; do not cite line numbers or
function signatures, which rot on the first refactor. Update it when the
structure changes, not when code changes.

For *why* a load-bearing choice was made, see the Architecture Decision Records
in [`design/adr/`](design/adr/). For *what* was built and to which requirements,
see [`design/specs/`](design/specs/).

## Overview

`rseo` is a **metapackage** in the style of `tidyverse`. It defines no analysis
functions of its own. Its job is to (1) install the member packages as
dependencies and (2) attach them all on `library(rseo)`.

- `Imports:` in `DESCRIPTION` is what makes the member packages get *installed*
  with `rseo`. `Remotes:` supplies a GitLab source for members not on CRAN yet
  and any deliberate pinned-member exceptions, today all eight (see "Membership
  and CRAN status" below). A missing entry breaks the direct-from-GitLab
  install; an unintended leftover entry for a published member silently
  overrides CRAN and hands every user a development build.
- `NAMESPACE` imports one function from each member. That makes R load all eight
  before anything is attached, and check each against the version `Imports:`
  asks for, so a missing, broken or old member stops `library(rseo)` early.
- `.onAttach()` in `R/attach.R` is what makes them get *attached* (put on the
  search path). It calls `library()` on each member, then prints a banner and
  the conflicts. If one fails, it takes off again what it had attached.

## Layout

- `R/` — the package source. `attach.R` owns membership and the attach banner;
  `conflicts.R` owns search-path collision reporting; `rseo-package.R` is the
  package-level roxygen block.
- `man/`, `NAMESPACE` — roxygen2 output. Never edited by hand; regenerate with
  `devtools::document()`.
- `tests/testthat/` — testthat tests, run inside the normal `R CMD check` pass.
- `vignettes/` — long-form documentation.
- `inst/` — files that ship inside the installed package (`CITATION`, `WORDLIST`).
- `design/`, `ARCHITECTURE.md` — durable project context. Kept out of the CRAN
  tarball via `.Rbuildignore`. Two documents here are fleet-wide rather than
  rseo-specific, because rseo is where fleet decisions are recorded:
  [`design/github-mirror.md`](design/github-mirror.md), the procedure for
  mirroring a GitLab repo to GitHub as proven on the eight R packages, and
  [`design/badges.md`](design/badges.md). What every member carries (badges,
  CI, schedules, files, `DESCRIPTION` fields) is `design/fleet-standard.md`;
  [ADR 0012](design/adr/0012-verification-tiers-replace-per-push-ci.md),
  which supersedes ADR 0007, records its load-bearing choices: verification
  tiers instead of per-push CI, with each package's CI moving to fleet-ci's
  shared template, pinned by SHA.
  [ADR 0013](design/adr/0013-fleet-ci-is-private.md) amends it: fleet-ci is
  private, so its template and images need authenticated reads.
  [ADR 0018](design/adr/0018-zenodo-search-leaves-the-readme.md) takes the
  Zenodo search badge out of the READMEs.
- `.gitlab-ci.yml`, `.fleet-ci.yml`, `.fleet-ci/` — CI and the local gate
  ([`design/ci.md`](design/ci.md)). `.gitlab-ci.yml` includes fleet-ci's
  template at a pinned SHA and sets only rseo's switches and its `x-*` jobs;
  `.fleet-ci.yml` holds the local gate's settings; `.fleet-ci/` is fleet-ci's
  vendored gate, rewritten only by fleet-ci's `bin/vendor`.
- `scripts/` — repository hygiene checks that run from the pre-push hooks and
  the local gate, and the fleet's shared tooling.
  `check-design.py` owns design-doc hygiene; `check-citation.py` owns the
  agreement between `CITATION.cff`, `.zenodo.json` and `DESCRIPTION`. Both are
  offline and stdlib-only pre-push hooks, and T2's `citation-version` job runs
  `check-citation.py` too.
  `check-bugreports.py`, also offline and stdlib-only, holds `BugReports:`,
  the package help page and every tracker link on `/-/work_items`, and
  `check-urls.R` fetches every declared URL with no exemption
  ([ADR 0011](design/adr/0011-bugreports-names-work-items.md)).
  `check-docs-drift.R` fails when `man/`, `NAMESPACE` or `DESCRIPTION` differ
  from what the pinned roxygen2 regenerates; the local gate runs it, with
  `check-urls.R`, `check-readme-drift.sh` and `check-news-version.sh`, on
  its export of the pushed commit. `check-fleet-hook.sh` refuses a push
  when a clone's pre-push hook is not fleet-ci's.
  `bestpractices-url.py` is a maintainer tool, not a check. It turns
  `.bestpractices.json` into bestpractices.dev edit links and verifies the live
  entry against the file. It reads the network, and only its offline
  `--self-test` runs from the hook. Like `check-citation.py`, it is vendored
  into the member packages, and its `IMPLEMENTATION_DIGEST` catches a copy
  that drifts. `tools/badge-pages.py` compares the pages of all packages with
  their files, and only reads
  ([`design/badges.md`](design/badges.md#all-packages-at-once)).
  `check-citation-nonr.py` is the citation gate for the non-R repositories
  (cc-cream, cf-crawl, linklint, unbreak). rseo holds the reference copy
  they vendor, with a digest of its own, and runs only its offline
  `--self-test`, from the hook, when the script changes. Each repository
  declares where its release version lives (`--source package-json` or
  `--source git-tag`); see
  [ADR 0006](design/adr/0006-non-r-citation-metadata-has-its-own-gate.md)
  for why it is not part of `check-citation.py`.
  `check-fleet-standard.py` is not stdlib-only: it reads CI with PyYAML
  ([ADR 0008](design/adr/0008-fleet-checker-reads-ci-with-pyyaml.md)). It
  follows one include, fleet-ci's template at a `v*`-tagged SHA, expanded
  locally from a fleet-ci clone, and no other; every package includes it,
  and a file without it is a gap
  ([ADR 0015](design/adr/0015-every-package-includes-fleet-ci.md),
  superseding ADR 0014 and amending ADR 0008).
  `check-toolchain.R`, which every member vendors, is not base R only either:
  it reads the pandoc pin in `.gitlab-ci.yml` with the yaml package
  ([ADR 0009](design/adr/0009-check-toolchain-reads-the-ci-pin-with-yaml.md)),
  and refuses any shell mention of it that is not a pin, a use, a bare
  `export` or `readonly`, or a comment
  ([ADR 0010](design/adr/0010-check-toolchain-allows-shell-mentions-it-reads.md)).
  `logo-metadata.py` writes every member's logo metadata, keywords copied
  from `DESCRIPTION`. Its `--self-test` and `--check rseo man/figures`, which
  fails when rseo's own logo has drifted from `DESCRIPTION`, run from the
  pre-push hooks.
- `CITATION.cff`, `.zenodo.json` — publication metadata, kept out of the CRAN
  tarball via `.Rbuildignore`. The version they carry is governed by
  [ADR 0002](design/adr/0002-citation-urls-are-the-ones-about-this-package.md),
  which supersedes ADR 0001: they name the release the `DESCRIPTION` version
  names, except before a package's first release, when they mirror the
  development version and claim no release date and no DOI. The URLs they
  declare *about this package* must appear in `DESCRIPTION`'s `URL:`; a
  `.zenodo.json` related identifier pointing at a dependency or an upstream
  source is not one of those and is not cross-checked.

## Invariants

- **The `core` vector in `R/attach.R` is the single source of truth for
  membership, and must stay in sync with `Imports:` in `DESCRIPTION` and with
  the `@importFrom` lines below it.** A member missing from `Imports:` fails to
  install, one missing from `core` fails to attach, and one without an import
  is loaded late and at any version. A new member must also be named in
  `Description:`, with a word on what it is for; CRAN shows that text, and so
  do `CITATION.cff`, `.zenodo.json` and `codemeta.json`. `test-attach.R`
  compares `DESCRIPTION`, `NAMESPACE` and `core`.
- **Members are attached, never re-exported.** `rseo` puts each member on the
  search path rather than re-exporting its functions, so every member stays a
  fully independent, standalone package usable without the umbrella. This
  matches `tidyverse`.
- **ssrfr, robotstxtr and sitemapr share one fetch-safety model.** The caller's
  safety settings follow the call into whichever member makes the request, a
  login stays with its site, a refusal carries ssrfr's reason code, and no
  member has an off switch
  ([ADR 0016](design/adr/0016-one-fetch-safety-model.md)). The packages adopt it
  before robotstxtr 0.4.0 and sitemapr 0.1.0.
- **`library(rseo)` attaches all members or none.** After a failure nothing of
  rseo's stays on the search path, so the next call tries again. A member's
  start-up message reaches the user, except punycoder's greeting.
- **rseo's `t2-ascran` runs with CRAN incoming feasibility off, and only
  rseo's, until every member is on CRAN.** Incoming reports a WARNING for a
  member that is off CRAN, so `FLEET_INCOMING: "false"` in `.gitlab-ci.yml` is
  deliberate. It goes with the last `Remotes:` line, before the first
  submission. Every other repository in the fleet
  runs the check there, because it is what surfaces dead `URL:`/`BugReports:`
  links; for rseo, the local gate's `check-urls.R` is the only URL check until
  then. [ADR 0017](design/adr/0017-seor-becomes-rseo.md) says when the exception
  ends; it came from
  [ADR 0004](design/adr/0004-cran-incoming-runs-everywhere-except-seor.md) by way
  of [ADR 0012](design/adr/0012-verification-tiers-replace-per-push-ci.md). The
  local gate runs no incoming check for any package.
- **CI is fleet-ci's template, not jobs of rseo's own.** A push to `main`, a
  branch push and a merge request create no pipeline; the merge gate is the
  local gate, and CI runs only T2 (the weekly `deep-check` schedule) and T3
  (release runs). rseo adds only `x-floor` and `x-fossa`, and never writes
  `rules`, `when` or `workflow` (ADR 0012). ADR 0005's rule that a job
  carrying its own `image:` cannot be folded into one that does not still
  holds for those two.

## Membership and CRAN status

The `On CRAN` column normally governs the `Declared in` column: a member on CRAN
is declared in `Imports:` only, and a member off CRAN is additionally declared
in `Remotes:`. Exceptions stay in `Remotes:` while `rseo` pins a member's coming
release or follows a member's pin (below). Every member is core: installing
`rseo` installs all of them, and `library(rseo)` attaches them (owner,
2026-10-21; `ssrfr` joined on 2026-10-22).

**Every member has a floor in `Imports:`: the version CRAN serves.** For
`sitemapr`, which is not on CRAN, it is the version r-universe serves; `ssrfr`'s
is already 1.1.0, which r-universe serves too and `sitemapr` and `robotstxtr`
need. The pins in `Remotes:` don't raise a floor: r-universe builds the members'
`main`, and most of those versions are still below the coming releases. Without
floors,
`install.packages("rseo")` keeps whatever old members a user already has
(seor#23). Never write a version that the source doesn't serve yet: rseo would
no longer install. The floor moves in the change that follows the member's
release (release checklist, step 13), so when rseo itself is released, last, its
floors are the set that was tested together
([`design/release-deltas.md`](design/release-deltas.md), step 1).

rseo follows its members' pins (owner, 2026-11-18, SEOR-speqvpss). When a
member's `Remotes:` pins a package it takes through `Imports`, `Depends` or
`LinkingTo`, and rseo's `Remotes:` names that package too, rseo names the same
ref, and the change that moves the member's pin moves rseo's in the same sweep
(release checklist, step 13). Two refs for one package make pak stop at
dependency resolution ("dependency conflict"), and rseo's gate with it, whatever
version either ref carries. A pin on a `Suggests` dependency is not copied: pak
does not follow a dependency's `Suggests`.

**Today `Remotes:` pins all eight members to the versions planned for their next
releases** (seor#26), so that rseo is tested with the set that goes to CRAN. A
member's line goes when CRAN has published that release.

| Package      | Release | Commit |
|--------------|---------|--------|
| `rurl`       | 4.0.0   | `42c5f19a` |
| `punycoder`  | 1.4.0   | `59214bc6` |
| `pslr`       | 1.3.0   | `cdf053ec` |
| `raddr`      | 0.2.0   | `4d21eea9` |
| `sitemapr`   | 0.1.0   | `07d00601` |
| `pagerankr`  | 0.2.0   | `2ecce3d1` |
| `robotstxtr` | 0.4.0   | `9f93f594` |
| `ssrfr`      | 1.1.0   | `3411897a` |

`tools/pins.py check` says whether all pins fit together, here and in the
members, and `tools/pins.py move` plans and writes their next commits
([`design/release-checklist.md`](design/release-checklist.md), "The pins"). A
pin that is behind its release branch on purpose has its reason in
`tools/pins.txt`. The local gate checks only that `Remotes:` and this table
agree.

The weekly `x-floor` job doesn't use these pins: it installs every member from
r-universe, which builds their default branches.

| Package      | Role | On CRAN | Declared in       |
|--------------|------|:-------:|-------------------|
| `rurl`       | core |   yes   | Imports + Remotes |
| `punycoder`  | core |   yes   | Imports + Remotes |
| `pslr`       | core |   yes   | Imports + Remotes |
| `raddr`      | core |   yes   | Imports + Remotes |
| `sitemapr`   | core |   no    | Imports + Remotes |
| `pagerankr`  | core |   yes   | Imports + Remotes |
| `robotstxtr` | core |   yes   | Imports + Remotes |
| `ssrfr`      | core |   yes   | Imports + Remotes |

**Key constraint:** a metapackage cannot be submitted to CRAN while any hard
dependency is off CRAN. Until `sitemapr` is published, and the other members'
coming releases with it, `rseo` stays forge-only.
`Remotes:` must be absent from a CRAN tarball, so the last entries go at the
first submission.

## Name history

The package was called `seor` until 0.1.0, which was never on CRAN. CRAN counts
that name as taken: `seoR`, archived in 2018, differs from it only in case.
Asked for an exception, CRAN said to choose another name, and on 29 December
2026 the owner chose `rseo`
([seor#25](https://gitlab.com/bart-turczynski/seor/-/work_items/25)).
[ADR 0017](design/adr/0017-seor-becomes-rseo.md) says what changed its name and
what keeps the old one.
