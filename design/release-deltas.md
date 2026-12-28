# seor's CRAN release deltas

Follow the fleet checklist, [`release-checklist.md`](release-checklist.md).
seor's deltas:

- **Step 1: every member is on CRAN first.** A metapackage cannot be
  submitted while any member it declares is off CRAN. When a member is
  published, its `Remotes:` line goes and the "Membership and CRAN status"
  table in `ARCHITECTURE.md` changes with it. The first submission drops
  `Remotes:` entirely.
- **Step 1: every member's floor is the version CRAN serves that day**
  (`ARCHITECTURE.md`, "Membership and CRAN status"). Step 13 of each member's
  release has kept them there; this checks it. Raise any floor that this prints,
  then run the gate again:

  ```sh
  Rscript -e 'x <- strsplit(read.dcf("DESCRIPTION", "Imports"), ",")[[1]]
    x <- x[grepl(">=", x)]
    pkg <- trimws(sub("[(].*", "", x)); floor <- gsub(".*>= *|[)].*", "", x)
    cran <- available.packages(repos = "https://cloud.r-project.org")[, "Version"]
    subset(data.frame(pkg, floor, cran = unname(cran[pkg])), is.na(cran) | floor != cran)'
  ```
- **Step 3: the first CRAN release is 0.2.0.** The number 0.1.0 is taken: the
  tag `v0.1.0`, a GitLab release and a Zenodo record of 4 October 2026, never
  on CRAN. So `Version:` goes from `0.1.0.9000` to `0.2.0`; don't just drop the
  suffix.
- **Step 5: turn incoming on.** The local gate runs its check with incoming
  off, as for every package, and seor's `t2-ascran` sets
  `FLEET_INCOMING: "false"` on purpose
  ([ADR 0004](adr/0004-cran-incoming-runs-everywhere-except-seor.md), carried
  forward by [ADR 0012](adr/0012-verification-tiers-replace-per-push-ci.md)),
  so neither a green gate nor a green `RELEASE=1` pipeline says anything
  about incoming feasibility. Run step 5's check, with both incoming
  variables `true`, by hand. Leave `FLEET_INCOMING` alone: dropping it is
  ADR 0004's revisit condition, not a release step.
- **Step 4: keep the name-clash and `BugReports:` sections** of
  `cran-comments.md`. CRAN treats `seor` and the archived `seoR` as the same
  name, and its check calls that an ERROR. Don't submit without CRAN's answer
  (seor#25).
- **Step 14: 0.2.0 is the second version of an existing Zenodo record**
  (concept DOI `10.5281/zenodo.23136687`, first version 0.1.0), so leave out
  what the step says about a first archive.
