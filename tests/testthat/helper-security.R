# Disposition machinery for the OSS Index dependency audit in
# test-security.R. The allow-list lives here rather than in the test file
# because more than one test file reads it -- the offline well-formedness
# check in test-security-allowlist.R and the network audit itself.
#
# The contract this file implements is "every reported advisory has a current,
# explicit disposition", replacing "the scan reports nothing" (SEOR-fkvlzltx,
# deciding SEOR-feqgnbwt route (a)). Measured 2026-09-11 with live OSS Index
# credentials, the hard dependency closure was 12 packages and reported zero
# advisories, so the list started empty.
#
# That clean result was an artifact of who is on CRAN, not of seor being
# unexposed. The audit (then oysteR::audit_description(), now
# guide_audit_description() in helper-guide.R) expands the dependency closure
# from CRAN metadata, so a member that is not on CRAN is reported as a single
# leaf component with its own subtree invisible. robotstxtr reached CRAN on
# 2026-10-24 (0.3.1), and the audit expanded `robotstxtr -> httr2 -> curl`:
# seor's T2 of 2026-10-30 reported six advisories against curl 8.1.0
# (SEOR-dtsibbuo). ssrfr reached CRAN on 2026-11-23 (1.0.0), so the audit now
# expands `ssrfr -> curl` as well. In CRAN's dependency metadata of 2026-12-13
# ssrfr and httr2 are the only packages in seor's hard tree that import curl,
# and robotstxtr the only one that imports httr2, so ssrfr and robotstxtr are
# the two callers each row argues from. sitemapr is not on CRAN and is still a
# leaf here; it fetches only through ssrfr, and its own helper-security.R
# argues that route.
#
# WHICH curl. The audit reads the installed curl, and that differs by place:
# CI's `security-audit` job installs from the dated CRAN snapshot its image
# froze (fleet-ci's pin), which lags CRAN, and a developer's library may hold
# CRAN's current release. Sonatype reports by version, so the two can get
# different advisories. Measured 2026-12-13 (SEOR-oeegnaak):
#
#     curl 8.1.0 (CI's snapshot, 2026-10-28)   7 advisories
#     curl 8.2.0                               those and CVE-2026-87863
#     curl 8.3.0 (CRAN's current release)      those and CVE-2026-125700
#
# A row for an advisory that starts at a later curl carries `reported_from`,
# the first version of its package Sonatype reports it on. Below that version
# the row does not apply: oss_index_rows_at() leaves it out before rules A and
# B run, so it is not stale there, and it excuses nothing there either. From
# that version on it is an ordinary row, and stale once it is not reported.
# Set it only from a measurement on both sides of the boundary.
#
# A row for an advisory that Sonatype stops reporting at a later version also
# carries `reported_until`, the last version it is reported on. Above that
# version the row does not apply either, so a library past the boundary does
# not fail it as stale while another place still audits a version inside it.
# Same measurement rule: both sides of the boundary.
#
# Rows are added only once reported (SEOR-sxvcbuia): rule B below fails a row
# that is not currently reported, so an anticipatory row is stale on arrival.
#
# Three rules keep the list honest. test-security.R's audit enforces them on
# what OSS Index reports, and test-security-allowlist.R tests them offline.
# Each matches a row to a reported advisory on the pair (`package`, `id`),
# never on the id alone, so a row covers its CVE in its own package and
# nowhere else:
#
#   A  UNEXPECTED  an advisory reported and not allow-listed FAILS. This is
#                  the gate still doing its job.
#   B  STALE       an allow-listed advisory NO LONGER reported FAILS. An
#                  allow-list may not over-permit; a row that has outlived its
#                  justification is deleted, not left to widen the exemption
#                  silently.
#   C  DRIFT       past its review date, or audited at a package version later
#                  than `version_seen`, a row WARNS. Deliberately not a
#                  failure: a calendar date that turns every push red is how a
#                  gate teaches people to reach for --no-verify.
#
# Adding a row is a decision, not a formality. Rule B is what keeps it one.
#
# The reference implementation is `sitemapr/tests/testthat/helper-security.R`.
#
# Each row's reason cites its CVE's section in seor's
# design/oss-index-advisories.md, which holds the libcurl facts shared across
# the fleet (weakness, affected range, prerequisites, why R's curl can or cannot
# reach it), and argues only seor's own routes to curl. robotstxtr and ssrfr
# facts are read from their CRAN releases, v0.3.1 and v1.0.0, because the audit
# resolves CRAN metadata, not the development version that a `Remotes:` entry
# may install.
#
# One row is not about curl: openssl, which seor's audit reaches through
# robotstxtr 0.3.1 -> httr2. Its OpenSSL facts are in the same design file
# (#20).

oss_index_allowlist <- list(
  list(
    id = "CVE-2026-18924",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-18924.",
      "seor reaches curl only through ssrfr 1.0.0 and through robotstxtr",
      "0.3.1 -> httr2. Like any R caller, neither can set",
      "CURLMOPT_PUSHFUNCTION, so server push stays off. Re-check the",
      "record's two curl calls before renewing this row."
    )
  ),
  list(
    id = "CVE-2026-3783",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-3783.",
      "The leak is in libcurl's own redirect following, which neither of",
      "seor's routes to curl uses. robotstxtr 0.3.1's build_fetch_request()",
      "(R/fetch-policy.R) sets followlocation = FALSE and follows redirects",
      "manually, one fresh request per hop, and sends no bearer token. ssrfr",
      "1.0.0 sets followlocation = 0 and netrc = 0 on every transfer",
      "(fixed_transport_options, R/transport.R). Re-check both before",
      "renewing this row."
    )
  ),
  list(
    id = "CVE-2026-86410",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-86410.",
      "The flaw is in the curl command-line tool. seor's two routes to curl,",
      "ssrfr 1.0.0 and robotstxtr 0.3.1 through httr2, drive libcurl and",
      "never run the tool. Re-check both with a search for system2()/processx",
      "calls to curl before renewing this row."
    )
  ),
  list(
    id = "CVE-2026-86414",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-86414.",
      "Of seor's two routes to curl, ssrfr 1.0.0 is closed: it sets",
      "proxy = \"\" and netrc = 0 on every transfer (fixed_transport_options,",
      "R/transport.R). robotstxtr 0.3.1 sets no auth option, and its first",
      "request carries no userinfo (robots_origin() drops it); a redirect",
      "target may carry some, but only what the redirecting server itself",
      "supplied. It leaves netrc at curl's default, which curl 8.3.0 turns",
      "on when the caller sets options(netrc = <path>); it also honors",
      "environment proxies. So in 0.3.1 exposing a caller's credentials",
      "needs a caller who sets options(netrc) with a matching entry AND",
      "routes through a hostile proxy. robotstxtr main no longer builds its",
      "own request: it fetches through ssrfr (>= 1.0.0.9001), with the same",
      "fixed options; that release is not yet on CRAN. Re-check",
      "robotstxtr's request builder before renewing this row, and drop its",
      "half once robotstxtr's next release is on CRAN."
    )
  ),
  list(
    id = "CVE-2026-87864",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-87864.",
      "Neither of seor's routes to curl uploads, sets crlf or makes an IMAP",
      "request. robotstxtr 0.3.1 builds only http(s) robots URLs",
      "(robots_origin()) and refuses non-http(s) redirect targets; ssrfr",
      "1.0.0 limits protocols and redir_protocols to http,https",
      "(R/transport.R). Re-check both for upload/crlf options before",
      "renewing this row."
    )
  ),
  list(
    id = "CVE-2026-87865",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-87865.",
      "The SSH key callback cannot be set from R. Independently, neither of",
      "seor's routes to curl sets an SSH option or opens an SSH transfer:",
      "robotstxtr 0.3.1 requests http(s) robots URLs only, and ssrfr 1.0.0",
      "limits protocols to http,https (R/transport.R). Re-check the record's",
      "handle_setopt() rejection before renewing this row."
    )
  ),
  list(
    id = "CVE-2026-87863",
    package = "curl",
    reported_from = "8.2.0",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-87863.",
      "The flaw needs an HSTS cache file (CURLOPT_HSTS), which libcurl",
      "never writes by default. Neither of seor's routes to curl sets one or",
      "lets its caller add one. robotstxtr 0.3.1's build_fetch_request()",
      "(R/fetch-policy.R) sets a user agent, a timeout and followlocation",
      "only; ssrfr 1.0.0 lists hsts and hsts_ctrl among the options it never",
      "sets (never_set_options, R/transport.R). httr2 1.3.0 and R curl 8.3.0",
      "set none either (no hsts in httr2's R code or curl's handle.c).",
      "Re-check those callers for hsts/hsts_ctrl before renewing this row."
    )
  ),
  list(
    id = "CVE-2026-111482",
    package = "curl",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-111482.",
      "The flaw needs an SFTP or SCP transfer, and neither of seor's routes",
      "to curl opens one. robotstxtr 0.3.1 builds only http(s) robots URLs",
      "(robots_origin()) and refuses non-http(s) redirect targets",
      "(R/fetch-policy.R); ssrfr 1.0.0 limits protocols and redir_protocols",
      "to http,https (R/transport.R). Re-check both for the schemes they",
      "admit before renewing this row."
    )
  ),
  list(
    id = "CVE-2026-125700",
    package = "curl",
    reported_from = "8.3.0",
    version_seen = "8.3.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "libcurl facts: seor design/oss-index-advisories.md#cve-2026-125700.",
      "The flaw needs a mail sent over SMTP or IMAP and then a duplicated",
      "handle. Neither of seor's routes to curl sends mail: robotstxtr 0.3.1",
      "makes only GET requests for http(s) robots URLs (R/fetch-policy.R),",
      "and ssrfr 1.0.0 limits protocols to http,https (R/transport.R). Nor",
      "can either duplicate a handle: R curl 8.3.0 never calls",
      "curl_easy_duphandle(). Re-check the schemes both admit, and curl's",
      "src/ for duphandle, before renewing this row."
    )
  ),
  list(
    id = "CVE-2026-77696",
    package = "openssl",
    reported_from = "3.0.0",
    reported_until = "3.0.0",
    version_seen = "3.0.0",
    review = as.Date("2027-03-01"),
    reason = paste(
      "OpenSSL facts: seor design/oss-index-advisories.md#cve-2026-77696.",
      "Sonatype flags R openssl at exactly 3.0.0, matching the version",
      "string against the C library's; R openssl has no SM2 key type or",
      "code path, whatever OpenSSL it links. seor reaches openssl only",
      "through robotstxtr 0.3.1 -> httr2 1.3.0, which uses it for hashes,",
      "base64, random bytes and AES and signs nothing. Delete this row once",
      "no audited library holds openssl 3.0.0, or once robotstxtr's next",
      "CRAN release drops httr2 (rule B fails it then)."
    )
  )
)

# The fields every allow-list row carries, in the order they are documented.
oss_index_allowlist_fields <- c(
  "id",
  "package",
  "version_seen",
  "review",
  "reason"
)

# The fields a row may also carry: the first and the last version of
# `package` the advisory is reported on (the header, "WHICH curl").
oss_index_allowlist_optional <- c("reported_from", "reported_until")

# A well-formed allow-list row for the offline tests, which must not depend on
# what the live list happens to hold.
oss_index_fixture_row <- function(id, package = "curl") {
  list(
    id = id,
    package = package,
    version_seen = "8.1.0",
    review = as.Date("2026-12-01"),
    reason = paste(
      "A fixture rationale long enough to be an argument rather than a",
      "placeholder, so that the validator accepts the row."
    )
  )
}

# Whether `x` is one version string. package_version(NA) parses, so NA is
# refused before it is tried.
oss_index_is_version <- function(x) {
  is.character(x) &&
    length(x) == 1L &&
    !is.na(x) &&
    tryCatch(
      {
        package_version(x)
        TRUE
      },
      error = function(e) FALSE,
      warning = function(w) FALSE
    )
}

# Problems with a set of allow-list rows, as a character vector; empty when the
# set is well formed. Written as a function returning findings rather than as a
# block of expectations so that it can be exercised against fixtures -- with no
# live rows, a loop of expectations over `oss_index_allowlist` would assert
# nothing at all and still report as a passing test.
oss_index_allowlist_violations <- function(rows) {
  out <- character()

  for (i in seq_along(rows)) {
    row <- rows[[i]]
    label <- sprintf("row %d", i)

    absent <- setdiff(oss_index_allowlist_fields, names(row))
    unknown <- setdiff(
      names(row),
      c(oss_index_allowlist_fields, oss_index_allowlist_optional)
    )
    if (length(absent) > 0) {
      out <- c(
        out,
        sprintf("%s: missing field(s): %s", label, toString(absent))
      )
    }
    if (length(unknown) > 0) {
      out <- c(
        out,
        sprintf("%s: unknown field(s): %s", label, toString(unknown))
      )
    }
    if (length(absent) > 0) {
      next
    }

    label <- sprintf("row %d (%s)", i, paste(row$id, collapse = " "))
    if (
      !is.character(row$id) ||
        length(row$id) != 1L ||
        !grepl("^CVE-[0-9]{4}-[0-9]+$", row$id)
    ) {
      out <- c(out, sprintf("%s: `id` is not a single CVE identifier", label))
    }
    if (!oss_index_is_package_name(row$package)) {
      out <- c(
        out,
        sprintf("%s: `package` is not a single package name", label)
      )
    }
    if (!oss_index_is_version(row$version_seen)) {
      out <- c(
        out,
        sprintf("%s: `version_seen` is not a parseable version", label)
      )
    }
    if ("reported_from" %in% names(row)) {
      if (!oss_index_is_version(row$reported_from)) {
        out <- c(
          out,
          sprintf("%s: `reported_from` is not a parseable version", label)
        )
      } else if (
        oss_index_is_version(row$version_seen) &&
          package_version(row$reported_from) > package_version(row$version_seen)
      ) {
        # The row would claim a start nobody has measured.
        out <- c(
          out,
          sprintf("%s: `reported_from` is later than `version_seen`", label)
        )
      }
    }
    if ("reported_until" %in% names(row)) {
      if (!oss_index_is_version(row$reported_until)) {
        out <- c(
          out,
          sprintf("%s: `reported_until` is not a parseable version", label)
        )
      } else if (
        oss_index_is_version(row$version_seen) &&
          package_version(row$reported_until) <
            package_version(row$version_seen)
      ) {
        # The row would claim a measurement outside its own range.
        out <- c(
          out,
          sprintf("%s: `reported_until` is earlier than `version_seen`", label)
        )
      }
    }
    if (
      !inherits(row$review, "Date") ||
        length(row$review) != 1L ||
        anyNA(row$review)
    ) {
      out <- c(out, sprintf("%s: `review` is not a single Date", label))
    }
    # A reason long enough to be an argument rather than a placeholder.
    if (
      !is.character(row$reason) ||
        length(row$reason) != 1L ||
        nchar(row$reason) <= 80
    ) {
      out <- c(
        out,
        sprintf("%s: `reason` is missing or too short to be an argument", label)
      )
    }
  }

  duplicates <- oss_index_allowlist_duplicates(rows)
  if (length(duplicates) > 0) {
    out <- c(
      out,
      sprintf("duplicate allow-list row(s): %s", toString(duplicates))
    )
  }

  out
}

# An advisory is keyed by the pair (package, id), never by id alone: a row
# argues one package's exposure, so the same CVE reported against a second
# package (another libcurl binding, say) needs a row of its own
# (SEOR-hzjslawq). A space appears in neither a package name nor a CVE id.
oss_index_key <- function(package, id) {
  paste(package, id)
}

# A single R package name: no NA, and no space for the key to trip on.
oss_index_is_package_name <- function(x) {
  is.character(x) &&
    length(x) == 1L &&
    !is.na(x) &&
    grepl("^[A-Za-z][A-Za-z0-9.]*$", x)
}

# An allow-list row's key, or NA for a row whose `package` or `id` is
# malformed; the validator reports such a row.
oss_index_row_key <- function(row) {
  id_ok <- is.character(row$id) && length(row$id) == 1L && !is.na(row$id)
  if (id_ok && oss_index_is_package_name(row$package)) {
    oss_index_key(row$package, row$id)
  } else {
    NA_character_
  }
}

# The keys that more than one allow-list row carries.
oss_index_allowlist_duplicates <- function(rows) {
  keys <- vapply(rows, oss_index_row_key, character(1))
  unique(keys[duplicated(keys) & !is.na(keys)])
}

# The rows of `rows` that apply to the versions in `audit`, a data frame with
# `package` and `version` such as guide_audit_description() returns: all but
# those for which no audited version of their package lies between
# `reported_from` and `reported_until` (each bound optional, both inclusive).
# A package the audit does not cover, or covers with no version, leaves its
# rows in, where rule B reports them.
oss_index_rows_at <- function(rows, audit) {
  applies <- function(row) {
    if (is.null(row$reported_from) && is.null(row$reported_until)) {
      return(TRUE)
    }
    version <- audit$version[which(audit$package == row$package)]
    version <- version[!is.na(version)]
    if (length(version) == 0L) {
      return(TRUE)
    }
    version <- package_version(version)
    inside <- rep(TRUE, length(version))
    if (!is.null(row$reported_from)) {
      inside <- inside & version >= package_version(row$reported_from)
    }
    if (!is.null(row$reported_until)) {
      inside <- inside & version <= package_version(row$reported_until)
    }
    any(inside)
  }
  Filter(applies, rows)
}

# Rules A and B of the header, as findings rather than expectations, so that
# they can be exercised against fixtures. `found` is shaped like
# oss_index_reported(), `rows` like `oss_index_allowlist`. Returns the keys
# reported and not allow-listed (`unexpected`, rule A) and the keys
# allow-listed and not reported (`stale`, rule B), each sorted. A reported
# advisory with a missing package or id matches no row, even one whose
# package or id is the string "NA"; a malformed row is stale as NA.
oss_index_rule_findings <- function(found, rows) {
  allowed <- vapply(rows, oss_index_row_key, character(1))
  reported <- oss_index_key(found$package, found$id)
  known <- !is.na(found$package) & !is.na(found$id)
  # Radix sorting is in C-locale order, so findings read the same everywhere.
  list(
    unexpected = sort(
      unique(reported[!(known & reported %in% allowed)]),
      method = "radix"
    ),
    stale = sort(
      setdiff(allowed, reported[known]),
      na.last = TRUE,
      method = "radix"
    )
  )
}

# Rule C of the header: a row past its review date, or reported at a version
# later than `version_seen`, warns. Never fails. A reported version that is
# missing is no evidence of drift, so it neither warns nor errors.
oss_index_warn_drift <- function(found, rows, today = Sys.Date()) {
  for (row in rows) {
    if (today > row$review) {
      warning(
        sprintf(
          "OSS Index allow-list row %s is past its %s review date.",
          row$id,
          format(row$review)
        ),
        call. = FALSE
      )
    }
    hit <- found[which(found$package == row$package & found$id == row$id), ]
    if (
      nrow(hit) > 0 &&
        !is.na(hit$version[1]) &&
        package_version(hit$version[1]) > package_version(row$version_seen)
    ) {
      warning(
        sprintf(
          paste(
            "OSS Index allow-list row %s was written against %s %s;",
            "the audit now reports %s. Re-read the advisory."
          ),
          row$id,
          row$package,
          row$version_seen,
          hit$version[1]
        ),
        call. = FALSE
      )
    }
  }
  invisible(NULL)
}

# Flatten a guide_audit_description() result (helper-guide.R; the shape
# oysteR::audit_description() returned) to one row per reported advisory.
# The `vulnerabilities` column is a list of per-package lists, empty for a
# clean package, so the zero-advisory case has to survive unlist().
oss_index_reported <- function(audit) {
  ids <- lapply(audit$vulnerabilities, function(v) {
    if (length(v) == 0) {
      return(character())
    }
    vapply(v, function(x) as.character(x$id), character(1))
  })
  data.frame(
    package = rep(as.character(audit$package), lengths(ids)),
    version = rep(as.character(audit$version), lengths(ids)),
    id = as.character(unlist(ids, use.names = FALSE))
  )
}
