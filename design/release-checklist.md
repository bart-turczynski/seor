# Fleet CRAN release checklist

The release procedure for every R package in the fleet (SEOR-ygfaewuo). Run
the steps in order.

**Deltas live in the package's `design/release-deltas.md`**, or, until a
package has one, in the "CRAN release checklist" section of its
`CONTRIBUTING.md` (SEOR-ogreubsr moves them). They link here and list only
that package's extra or different steps. Read them before starting; where
they disagree with this file, they win.

Who runs each step:

- **owner**: the maintainer, by hand. The owner keeps the release version
  bump, the CRAN submission and the tag.
- **agent+go**: an agent, only in a session where the owner has said go for
  this specific release. Never unattended (owner decision D4, SEOR-zfnbbujk).
- **agent**: an agent, as ordinary slice work through a merge request.

## The pins

Until CRAN has the new versions, the packages install each other from exact
commits in `Remotes:`. `tools/pins.py`, in rseo's clone, checks and moves them
for the whole fleet; its header has the rules. A pin belongs at the tip: the
newest commit of the package's release branch while there is one, otherwise of
`main`. A pin that stays behind needs a reason in `tools/pins.txt`.

**agent** Run `tools/pins.py check` by hand, because it reads GitLab and turns
red when any package moves. The gate runs only `check --offline`. Run it:

- after a merge into a release branch, or a new release branch;
- when every release branch is final, before the release replay (step 2) and the
  checks on all systems;
- right before each submission, and after step 13.

To move the pins:

1. `tools/pins.py move` prints the rounds and the checks to repeat, and writes
   nothing.
2. For each package of round 1, make a worktree from its release branch and run
   `tools/pins.py move --write <package>=<worktree>`. Commit and land it there.
3. Run `move` again: the next round now has its commits. rseo comes last, on
   `main`; its release branch then takes in `main`.
4. When `check` exits 0, repeat the printed checks.

## Before submission

1. **agent** Check that the release is due and installable. CRAN asks for no
   more than one release every one to two months. Every dependency must be on
   CRAN at the floor `DESCRIPTION` declares, and the submitted `DESCRIPTION`
   carries no `Remotes:`.
2. **agent** If the package has reverse dependencies on CRAN, check each
   published one against a tarball of the release candidate, in a library
   holding only CRAN packages. Record the result in `cran-comments.md`.

   For a package in `tools/release-replay-steps.txt`, also replay the release
   order. It checks today's `main` of every package against the versions CRAN
   would hold at each step, so a package that could no longer follow this one
   shows up before the submission. Run it on the comparison servers
   (`agent-workflow`, machines.md). On 28 December 2026, 26 steps took about
   15 minutes there, and the other 10 took 9 and 16 minutes in two jobs. Name
   the steps, or leave them out to run all. From rseo's clone:

   ```sh
   tools/release-replay.sh pack tmp/replay/fleet    # the packages' sources
   server run --send tools --send tmp/replay/fleet --memory 4G \
     --into tmp/replay/out-1 -- 'tools/release-replay-job.sh 1b 5c'
   ```

   `pack` puts the clones straight into the folder you name, and the job looks
   for them in `fleet`, so the last part of that path has to be `fleet`.

   `pack` takes every package's `main`. When a release commit is not on `main`
   yet, put it there in the packed clone, before `server run`, with its full
   SHA. The package's own clone must have the commit (`git fetch` first):

   ```sh
   git -C tmp/replay/fleet/rurl fetch --depth 1 \
     "file://$HOME/Projects/rurl" +<sha>:refs/heads/main
   ```

   `versions.txt` in the results names the commit each package was built from.

   Each step's log and failed tests come back in `out-1/<step>/`.

   On a machine with the fleet's clones, `build` and `check` run without
   `pack`; without step names `check` runs all of them.

   Exit 0 clears the replay, not the reverse-dependency check above. On a
   `MISMATCH` or `STOPPED` row, don't submit until the owner has seen it.
   After CRAN accepts a package, update the steps file as its header says.
3. **owner** Release-prep commit:
   - `DESCRIPTION` `Version:` drops the `.9000` suffix.
   - The top `NEWS.md` heading names the release, with every unreleased item
     under it.
   - `CITATION.cff` `version:` and `.zenodo.json` `"version"` match.
     `python3 scripts/check-citation.py` passes. Zenodo reads `.zenodo.json`
     from the tagged commit, so it has to be right here, not later.
   - `codemeta.json`'s version is edited by hand, not regenerated: it
     carries hand-set GitLab URLs.
4. **agent** Rewrite `cran-comments.md` for this submission.
   `devtools::submit_cran()` sends it verbatim, and the CRAN reviewer reads
   all of it as plain text, HTML comments included. Keep it to what the
   reviewer needs. Notes to ourselves (what was checked against which
   tarball, what to re-run if the tree changes) go in the release's
   issue.
5. **agent** Check the exact tarball. Build it from a clean export of `main`
   (`git archive`), then run `R CMD check --as-cran` on it with
   `_R_CHECK_CRAN_INCOMING_=true` and `_R_CHECK_CRAN_INCOMING_REMOTE_=true`,
   against a library holding only CRAN packages, each at the version CRAN
   serves today. An older one makes the check pass against code CRAN no
   longer ships: rurl 3.1.0's first upload failed CRAN's pre-test because the
   library still held punycoder 1.2.1 (SEOR-hxxxkmws). The pre-push gate's
   `check-toolchain` hook flags a direct dependency older than CRAN's. Two
   NOTE items are expected
   fleet-wide: "New submission" (first release only) and the `BugReports:`
   "which should likely be" suggestion for `/-/work_items` (ADR 0011).
   `cran-comments.md` explains every item that is not fixed.

   Run it against `https://cloud.r-project.org`, not a Posit mirror. For a
   package already on CRAN, "checking CRAN incoming feasibility" reads
   `src/contrib/Meta/current.rds` and `web/packages/packages.rds` from the
   `repos` option's `CRAN` entry, and p3m returns 404 for both, so the check
   halts there (SEOR-ygzjighu). rocker/r-ver images point that entry at p3m.
   Setting `R_CRAN_SRC` and `R_CRAN_WEB` to `https://cloud.r-project.org`
   moves only that step; raddr's and punycoder's CI jobs do this. In
   robotstxtr, sitemapr, pagerankr and rurl (`r-base`) the `CRAN` entry is
   already cloud.r-project.org, and pslr turns the remote half off (under the
   tiers, `FLEET_INCOMING_REMOTE="false"` in its `t2-ascran`, ADR 0012), so
   for pslr only this local run covers the remote half. Don't count a CI `--as-cran` result that shows
   `Execution halted` under the incoming step as a pass, even when rcmdcheck
   reports it as 0/0/0: nothing after that line ran.
6. **agent+go** Cross-platform checks, all on the same final SHA:
   - win-builder: `devtools::check_win_devel()`, `check_win_release()` and
     `check_win_oldrelease()`.
   - macOS builder: upload the tarball to
     <https://mac.r-project.org/macbuilder/submit.html>.
   - R-hub: `rhub::rc_submit()`, never `rhub::rhub_check()`, which needs
     GitHub Actions (`github-mirror.md` §7). The first use needs the owner's
     one-time `rhub::rc_new_token()` email validation.

   Write every platform and its result into `cran-comments.md`. A fix after
   these ran means running them again on the new SHA.

   **A win-builder flavor that stops at "checking CRAN incoming
   feasibility"** on an update submission is a builder-side stop, not a
   package result, and nothing after that line ran for that flavor. It
   happened to punycoder 1.3.0 on R-release 4.6.1 and R-devel, twice each,
   while R-oldrelease finished. The cause is unconfirmed: win-builder is
   CRAN's own infrastructure and shouldn't read p3m. Keep the `00check.log`,
   resubmit that flavor once, and if it stops again, record it in
   `cran-comments.md` as not completed. The incoming checks are still covered
   by step 5's local run against `https://cloud.r-project.org`, and Windows by
   R-hub's Windows platforms.

**owner, last before submission: the release checks.** Run `/cran`, and
start a `RELEASE=1` web pipeline on `main` (Build > Pipelines > Run pipeline,
ref `main`, variable `RELEASE=1`) for the exact commit to be submitted. It
runs the T2 checks with `coverage` and the PDF manual (`t3-manual`), and
deploys no pages ([ADR 0012](adr/0012-verification-tiers-replace-per-push-ci.md)).
The release candidate is that pipeline's `CI_COMMIT_SHA`: the pipeline must
pass for it, step 7 submits that same commit, and step 9 tags it. A pass on
an earlier commit of `main` does not authorize submitting a newer one; a new
commit means a new run.

## Submission

7. **owner** Run `devtools::submit_cran()` from a clean checkout of exactly
   the commit whose `RELEASE=1` run passed (that pipeline's `CI_COMMIT_SHA`),
   not a working copy, whose untracked files can reach the tarball. If `main`
   has moved since and you want the newer tip, re-run `RELEASE=1` on it
   first. Then click CRAN's confirmation email.
8. **agent** Commit `CRAN-SUBMISSION`, and record the date, SHA and tarball
   SHA-256 in `cran-comments.md`.

## After CRAN accepts

9. **owner** Tag the submitted commit (the `SHA:` in `CRAN-SUBMISSION`) with
   an annotated `vX.Y.Z` and push the tag to GitLab. The `v*` protected-tag
   rule mirrors it to GitHub and makes it undeletable (`github-mirror.md`
   §2.8), so tag after acceptance, not at submission. Check
   that the commit is where it was released from:
   `git merge-base --is-ancestor vX.Y.Z origin/main`, or for a patch release
   that was submitted from its own branch and never merged, such as rurl 3.1.1,
   the same with `origin/release/X.Y.Z`. Keep that branch until the tag is
   pushed. The tag push runs the
   full T3 pipeline, which re-verifies the release and deploys the pkgdown
   site for it (`pages`); check that it is green. Its `t2-ascran` tolerates
   the one incoming note that the version is already on CRAN; any other
   failure is a finding.
10. **agent+go** Create the GitLab release from the tag
    (`glab release create vX.Y.Z`), with that version's `NEWS.md` section as
    the notes. Every CRAN version gets one; the latest-release badge
    ([`fleet-standard.md`](fleet-standard.md)) reads it.
11. **agent** Diff the CRAN tarball
    (`https://cran.r-project.org/src/contrib/<pkg>_X.Y.Z.tar.gz`) against a
    build of the tag. Only the `DESCRIPTION` fields CRAN adds should differ.
12. **agent** Post-release commit: `Version:` becomes `X.Y.Z.9000`, `NEWS.md`
    gets a fresh `(development version)` top heading, and after a first
    release `URL:` gains `https://CRAN.R-project.org/package=<pkg>`.
    After a first release, the badge row changes too, in `README.Rmd` and in
    the GitLab project badges: the r-universe badge in slot 1 becomes the
    three CRAN badges (version, downloads, checks), r-universe moves to slot
    4, and the dependencies badge appears ([`fleet-standard.md`](fleet-standard.md)).
13. **agent** Downstream, through an rseo cascade issue (`fleet.md`): drop this
    package's `Remotes:` entries in the other fleet packages (rseo's
    `DESCRIPTION` and its `ARCHITECTURE.md` CRAN table; sitemapr's pin on
    robotstxtr), and raise any floor that waited on this release. rseo's own
    floor for the package always moves, to the version CRAN now serves. A member
    pin that moves or goes moves rseo's matching pin in the same sweep
    (`ARCHITECTURE.md`, "Membership and CRAN status").
14. **Archive the release on Zenodo and record its version DOI.** Zenodo
    deposits on a GitHub Release on the read-only mirror, not on the tag.
    Skip this and `CITATION.cff` keeps naming the previous version's DOI, or
    none. A package's first release through this step creates its first
    archive. Details and stall recovery: [`github-mirror.md` §5](github-mirror.md).
    - **owner** First archive only: check that the repository is ON in
      Zenodo's GitHub settings, which adds a `release` webhook to the mirror.
    - **agent** Check that the tag object matches on both forges:
      `git ls-remote --tags origin 'refs/tags/vX.Y.Z'`, then the same against
      `https://github.com/bart-turczynski/<pkg>.git`.
    - **owner** Create the GitHub Release from that tag, never letting GitHub
      create one: `gh release create vX.Y.Z --verify-tag -R bart-turczynski/<pkg>`.
    - **agent** Wait for the record. It usually takes minutes, and a release
      at "Received" on Zenodo's GitHub page can take well over an hour. Wait
      at least two hours before the next §5.1 step (email support). Never
      re-create the release without the owner's approval: it makes a
      duplicate version.
    - **agent** Check the record's version and title against the release;
      Zenodo reads both from `.zenodo.json` in the tagged archive:
      `curl -s 'https://zenodo.org/api/records?q=conceptrecid:<concept-recid>&allversions=true' | jq '.hits.hits[].metadata | [.version, .title]'`.
      A wrong version means the tag's `.zenodo.json` was stale (step 3).
      The owner corrects it with a metadata edit on zenodo.org, not a new
      release.
      Compare the archived zip with the tag by content, not checksum (§5.2).
    - **agent** Check that doi.org resolves both the concept DOI and the new
      version DOI: `curl -s -o /dev/null -w '%{http_code}\n' https://doi.org/<doi>`
      prints `302`. A `404` means DataCite has not registered it yet: wait,
      and don't commit it (§5.3).
    - **agent** In a follow-up commit, set the version-DOI entry in
      `CITATION.cff` `identifiers:` (value and description) and
      `date-released` to this release. On a first archive, also add `doi:`
      with the concept DOI and its `identifiers:` entry. `python3
      scripts/check-citation.py` must still pass.
    - **agent** When this release minted the package's first DOI, add the DOI
      badge with the concept DOI, never the version DOI, to `README.Rmd` and
      the GitLab project badges, in the same follow-up commit
      ([`fleet-standard.md`](fleet-standard.md), slot 11).
