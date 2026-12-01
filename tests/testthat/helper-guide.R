# A small client for Sonatype Guide's OSS Index compatibility endpoint, which
# the dependency audit in test-security.R calls.
#
# Why a local client: oysteR 0.1.4, the CRAN release, hard-codes the OSS Index
# endpoint, which Sonatype shuts down on 2026-12-31. Guide serves the same v3
# component-report API at `guide_component_report_url` below: the same POST
# body (`{"coordinates": [purl, ...]}`, at most 128 per request), the same
# response, and HTTP Basic auth with the credentials the audit already uses,
# OSSINDEX_USER (the literal `x`) and OSSINDEX_TOKEN (a Guide personal access
# token). Source: help.sonatype.com, "Using Guide Personal Access Tokens with
# OSS Index API Integrations" (SEOR-xrxmvpnd, route B).
#
# The audited set is the one oysteR::audit_description() built, so the move
# neither shrinks nor changes it:
#
# - the package names in the DESCRIPTION's Depends and Imports (`R` drops out
#   below, as it is not an installed package);
# - their recursive Depends, Imports and LinkingTo closure, from CRAN's
#   available.packages(), so a package that is not on CRAN is a leaf;
# - kept only if installed, and audited at the INSTALLED version, as
#   `pkg:cran/<name>@<version>`. Base and recommended packages are not
#   dropped: oysteR 0.1.4 kept them, and so does this client.
#
# The request building, the dependency closure and the response parsing are
# pure functions, tested offline in test-guide.R; only guide_post() touches
# the network. The parsed report has one row per component and a
# `vulnerabilities` list column, the shape oysteR returned, so
# oss_index_reported() in helper-security.R reads either.
#
# PORTING. This file is self-contained: copy it, and test-guide.R, verbatim
# into another package's tests/testthat/, declare `curl` and `jsonlite` in
# Suggests, and call guide_audit_description() where the package's
# test-security.R called oysteR::audit_description().

guide_component_report_url <-
  "https://api.guide.sonatype.com/api/v3/component-report"

# The API's limit on coordinates per request.
guide_batch_size <- 128L

# The package names a DESCRIPTION file lists in `fields`, version constraints
# and whitespace removed, in the order listed.
guide_description_packages <- function(path, fields = c("Depends", "Imports")) {
  dcf <- read.dcf(path)
  values <- dcf[1, intersect(colnames(dcf), fields)]
  entries <- unlist(strsplit(values, ",", fixed = TRUE), use.names = FALSE)
  entries <- trimws(sub("\\(.*$", "", trimws(entries)))
  unique(entries[nzchar(entries)])
}

# The version of `package` that library() would load: from the first library
# on .libPaths() holding it. NA when it is not installed.
guide_installed_version <- function(package) {
  path <- find.package(package, quiet = TRUE)
  if (length(path) == 0L) {
    return(NA_character_)
  }
  unname(read.dcf(file.path(path[1], "DESCRIPTION"), fields = "Version")[1, 1])
}

# The components to audit: `seed` and its recursive Depends, Imports and
# LinkingTo closure in `db` (an available.packages() matrix), kept only where
# `installed_version` finds them installed, at that version. Returns a data
# frame with `package` and `version`, sorted by package.
guide_dependency_closure <- function(
  seed,
  db,
  installed_version = guide_installed_version
) {
  closure <- tools::package_dependencies(
    seed,
    db = db,
    which = c("Depends", "Imports", "LinkingTo"),
    recursive = TRUE
  )
  wanted <- sort(
    unique(c(seed, unlist(closure, use.names = FALSE))),
    method = "radix"
  )
  version <- vapply(wanted, installed_version, character(1), USE.NAMES = FALSE)
  data.frame(
    package = wanted[!is.na(version)],
    version = version[!is.na(version)]
  )
}

# Package URLs for CRAN packages, as the API takes them.
guide_purls <- function(package, version) {
  stopifnot(
    is.character(package),
    is.character(version),
    length(package) == length(version),
    !anyNA(package),
    !anyNA(version)
  )
  sprintf("pkg:cran/%s@%s", package, version)
}

# `x` split into consecutive batches of at most `size` elements.
guide_batches <- function(x, size = guide_batch_size) {
  if (length(x) == 0L) {
    return(list())
  }
  unname(split(x, ceiling(seq_along(x) / size)))
}

# The JSON body for one request. A single coordinate stays an array.
guide_request_body <- function(purls) {
  stopifnot(length(purls) >= 1L, length(purls) <= guide_batch_size)
  as.character(jsonlite::toJSON(list(coordinates = I(purls))))
}

# Stop on any status but 2xx. The message names the credentials and never
# carries their values: nothing here is passed them.
guide_check_status <- function(status, body = "") {
  if (status >= 200L && status < 300L) {
    return(invisible(NULL))
  }
  detail <- switch(
    as.character(status),
    "401" = paste(
      "Sonatype Guide rejected the credentials. Check that OSSINDEX_USER",
      "(the literal `x`) and OSSINDEX_TOKEN (a Sonatype Guide personal",
      "access token) are set and that the token is current."
    ),
    "429" = "Sonatype Guide is rate limiting these requests; retry later.",
    paste("Response body:", substr(body, 1L, 500L))
  )
  stop(
    sprintf(
      "Sonatype Guide component-report returned HTTP %d. %s",
      status,
      detail
    ),
    call. = FALSE
  )
}

# `x`, or `default` when `x` is NULL: base R's `%||%` arrived only in R 4.4.
guide_or <- function(x, default) {
  if (is.null(x)) default else x
}

# Purls compared ignoring ASCII case: the API may normalize a name's case.
guide_purl_key <- function(purl) {
  chartr("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", purl)
}

# One response body parsed against the components it was asked about: a data
# frame with `package`, `version`, `purl` and a `vulnerabilities` list column
# (each element a list of advisories, each with an `id`), one row per
# component, in the order of `components`. A component the response leaves
# out, or one it reports that was not asked about, stops: either way the
# audit would not cover what it claims to.
guide_parse_report <- function(text, components) {
  report <- jsonlite::fromJSON(text, simplifyVector = FALSE)
  if (!is.list(report) || !is.null(names(report))) {
    stop("Sonatype Guide returned something other than a JSON array.")
  }
  answered <- vapply(
    report,
    \(entry) guide_or(entry$coordinates, NA_character_),
    character(1)
  )
  asked <- guide_purl_key(components$purl)
  unasked <- answered[is.na(answered) | !guide_purl_key(answered) %in% asked]
  if (length(unasked) > 0L) {
    stop(
      "Sonatype Guide reported on component(s) not asked about: ",
      toString(unasked)
    )
  }
  where <- match(asked, guide_purl_key(answered))
  if (anyNA(where)) {
    stop(
      "Sonatype Guide returned no report for: ",
      toString(components$purl[is.na(where)])
    )
  }
  vulnerabilities <- lapply(
    report[where],
    \(entry) guide_or(entry$vulnerabilities, list())
  )
  data.frame(
    package = components$package,
    version = components$version,
    purl = components$purl,
    vulnerabilities = I(vulnerabilities)
  )
}

# The one network call: POST `body` with HTTP Basic auth. Returns the status
# and the response text.
guide_post <- function(body, user, token, url = guide_component_report_url) {
  handle <- curl::new_handle()
  curl::handle_setopt(
    handle,
    post = TRUE,
    postfields = body,
    httpauth = 1L,
    username = user,
    password = token,
    timeout = 120L
  )
  curl::handle_setheaders(
    handle,
    "Content-Type" = "application/json",
    "Accept" = "application/json"
  )
  response <- curl::curl_fetch_memory(url, handle = handle)
  list(
    status = response$status_code,
    body = rawToChar(response$content)
  )
}

# Audit the hard dependencies of the package whose DESCRIPTION is in `dir`
# against Sonatype Guide: the drop-in for oysteR::audit_description(). Returns
# guide_parse_report()'s shape for every component, batch by batch.
guide_audit_description <- function(
  dir,
  fields = c("Depends", "Imports"),
  repos = c(CRAN = "https://cran.rstudio.com"),
  user = Sys.getenv("OSSINDEX_USER"),
  token = Sys.getenv("OSSINDEX_TOKEN")
) {
  seed <- guide_description_packages(file.path(dir, "DESCRIPTION"), fields)
  components <- guide_dependency_closure(
    seed,
    db = utils::available.packages(repos = repos)
  )
  components$purl <- guide_purls(components$package, components$version)
  rows <- lapply(
    guide_batches(seq_len(nrow(components))),
    function(batch) {
      asked <- components[batch, , drop = FALSE]
      response <- guide_post(guide_request_body(asked$purl), user, token)
      guide_check_status(response$status, response$body)
      guide_parse_report(response$body, asked)
    }
  )
  if (length(rows) == 0L) {
    return(guide_parse_report("[]", components))
  }
  do.call(rbind, rows)
}
