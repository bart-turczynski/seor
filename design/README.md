# Design docs

Durable, tracked design documentation. Unlike `_scratch/` (gitignored — never on
a fresh clone or in CI), everything here is committed and travels with the code.

Design docs never live in `docs/`. That directory belongs to the toolchain, and
what it means inverts by ecosystem: pkgdown *output* in R, source in
mkdocs/sphinx/docusaurus, handwritten publisher docs in a browser extension.
`design/` is the one name no toolchain claims.

## Layout

- [`adr/`](adr/) — Architecture Decision Records: one file per load-bearing
  decision, capturing the *why* and a status. Start from
  [`adr/0000-template.md`](adr/0000-template.md).
- [`specs/`](specs/) — durable specs: the *what*, as accepted. Point-in-time
  records, frozen once shipped.
- [`agent-workflow.md`](agent-workflow.md) — where files belong, the design
  checks, git hooks and the pages keep list.
- [`ci.md`](ci.md) — seor's verification tiers: the local gate, what CI
  runs, the project settings it depends on and the gaps the fleet-ci
  migration accepted.
- [`fleet.md`](fleet.md) — the fleet tracker convention, the per-repository
  instruction drift table and the pipeline schedule table.
- [`fleet-standard.md`](fleet-standard.md) — what every fleet package
  carries: the badge row, CI, schedules, files, `DESCRIPTION` fields and
  identities.
- [`oss-index-advisories.md`](oss-index-advisories.md) — the shared libcurl
  facts behind every fleet repository's OSS Index allow-list rows for curl,
  and the OpenSSL facts behind seor's one openssl row, one section per CVE;
  the rows cite it by anchor.
- [`badges.md`](badges.md) — the README badge suite and its one-time setup.
- [`github-mirror.md`](github-mirror.md) — playbook for the read-only GitHub
  mirror.
- [`release-checklist.md`](release-checklist.md) — the fleet CRAN release
  checklist; each package's `design/release-deltas.md` adds its own deltas.
- [`release-deltas.md`](release-deltas.md) — seor's own deltas to that
  checklist.
- [`stuck-pending-runbook.md`](stuck-pending-runbook.md) — what to do when
  fleet CI jobs sit in `pending` because the self-hosted runner is down.

See also [`../ARCHITECTURE.md`](../ARCHITECTURE.md) for the structural map.

## Lifecycle

Drafts start in gitignored `_scratch/`. A draft graduates to `specs/` when it
stops being "what if" and becomes what we are building.

On ship, distill the durable facts into `ARCHITECTURE.md` and the load-bearing
choices into an ADR, then set the spec's status to `shipped` and never update it
again. Where a shipped spec and the code disagree, the code and the relevant ADR
win.

## Writing an ADR

1. Copy `adr/0000-template.md` to `adr/NNNN-short-slug.md` (next number).
2. Fill in Context / Decision / Consequences; set `status: accepted`.
3. When a later ADR overturns it, set this one's `status: superseded` and
   `superseded-by:` rather than deleting it — the history is the point.
   Never edit the body of an accepted ADR; `scripts/check-design.py` enforces it.
4. Link the ADR from `ARCHITECTURE.md` where the structure it governs is
   described.
