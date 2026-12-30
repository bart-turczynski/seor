R metapackage, tidyverse-style: installs member packages and attaches them on `library(rseo)`; no analysis functions of its own.

Gate: local
Verify: .fleet-ci/gate auto

- Issues: [rseo GitLab Issues](https://gitlab.com/bart-turczynski/seor/-/work_items) for rseo and cross-repository work; each member package has its own tracker.
- New issue: `confidential=true`; one status label, `status-todo` or `status-in-progress`.
- fp: read-only archive; moved issues carry their fp ID.
- Git follows the `agent-workflow` skill.
- Branch pushes, MRs and pushes to `main` start no pipeline; an empty pipeline list is not a pass.
- `FLEET_INCOMING: "false"` in `.gitlab-ci.yml` stays until every member is on CRAN (ADR 0017).
- The package was called seor until 0.1.0. Ticket IDs (`SEOR-…`), `seor#N` and other history keep that name (ADR 0017).
- `_scratch/`, `tmp/`, `.fp/` stay uncommitted. `.fleet-ci/`: vendored by fleet-ci, re-vendored, never edited.

For R style, tests, lints, roxygen, NEWS and a red gate on an untouched tree, see AGENTS_LANG.md.
For specs, ADRs and the design/ lifecycle, see design/README.md.
For the tiers and the gaps the fleet-ci migration accepted, see design/ci.md.
For the hooks, the pages keep list and what `docs/` holds, see design/agent-workflow.md.
For the fleet tracker convention, the per-repo drift table and the pipeline schedules, see design/fleet.md.
For members, invariants and CRAN status, see ARCHITECTURE.md.
