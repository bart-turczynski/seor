# rseo's CRAN release deltas

Follow the fleet checklist, [`release-checklist.md`](release-checklist.md).
rseo's deltas:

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
  tag `v0.1.0`, a GitLab release and a Zenodo record of 4 October 2026, all
  under the name seor and never on CRAN. So `Version:`
  goes from `0.1.0.9000` to `0.2.0`; don't just drop the suffix.
- **Step 5: turn incoming on for good.** Delete `FLEET_INCOMING: "false"` and
  its comment from `.gitlab-ci.yml` in the change that drops the last `Remotes:`
  line ([ADR 0017](adr/0017-seor-becomes-rseo.md)). `t2-ascran` then runs the
  incoming check in the `RELEASE=1` pipeline and every week, as for the other
  packages. In the same change, take the exception out of the files that name
  it: `git grep -n FLEET_INCOMING`. The local gate runs no incoming check, so
  still run step 5's check by hand, with both incoming variables `true`.
- **Step 4: keep the `BugReports:` section** of `cran-comments.md`.
- **Step 14: 0.2.0 is the second version of an existing Zenodo record**
  (concept DOI `10.5281/zenodo.23136687`, first version 0.1.0), so leave out
  what the step says about a first archive.
