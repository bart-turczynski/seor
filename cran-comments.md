## Submission note

Not yet submittable to CRAN: the member package `sitemapr` is not yet on CRAN,
and a metapackage's hard dependencies must all be on CRAN. `Remotes:` pins every
member to the version planned for its next release. Remove the field before the
first CRAN submission.

## Name clash with an archived package

A package called `seoR` (author Daniel Schmeh) was on CRAN from 2018-01-29 to
2018-06-02, when it was archived for uncorrected check problems. This package
is unrelated. CRAN treats `seor` and `seoR` as the same name and does not free
the names of archived packages, so the incoming check reports an ERROR:
"Conflicting package names (submitted: seor, existing: seoR [CRAN archive])".
CRAN has not yet been asked whether `seor` may be used. Quote its answer here
before submitting; without a yes, the package needs another name (seor#25).

## BugReports

`BugReports:` is `https://gitlab.com/bart-turczynski/seor/-/work_items`. The
incoming check suggests an `/issues` path instead ("which should likely
be ..."). On gitlab.com, `/-/issues` answers 404 to a non-browser client,
`tools::check_url_db()` included, while `/-/work_items` answers 200. On
2026-10-23 Uwe Ligges called this NOTE a bug in the check for GitLab and
invited the `/-/work_items` form on the pslr 1.2.2 submission, which CRAN
then published. Quote the local check's wording of the NOTE here when
submitting, and keep this paragraph in the submission comments (ADR 0011).

## R CMD check results

Not measured yet for this submission. Expected: the ERROR about the name (above)
and the NOTE for a new submission. Write down only results that were read from
a check of the submitted tarball.

## Test environments

None yet for this submission. List each system with its R version once the
check has run there.

## Downstream dependencies

None — this is a new package.
