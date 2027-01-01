# The members of the rseo suite. These are attached when a user runs
# library(rseo). Keep this list in sync with Imports: in DESCRIPTION.
core <- c(
  "rurl", # URL parsing and manipulation
  "punycoder", # punycode / internationalized-domain conversion
  "pslr", # public suffix list lookups
  "raddr", # IP address parsing and classification
  "sitemapr", # XML sitemap parsing
  "pagerankr", # PageRank estimation
  "robotstxtr", # robots.txt parsing
  "ssrfr" # server-side request forgery guard for outbound requests
)

#' The member packages of the rseo suite
#'
#' The packages that `library(rseo)` attaches, in that order.
#'
#' @param include_optional Ignored. Every member is a hard dependency, so
#'   there are no optional members left to include; the argument stays so
#'   existing calls keep working.
#'
#' @return A character vector of package names.
#'
#' @examples
#' rseo_packages()
#'
#' @export
rseo_packages <- function(include_optional = FALSE) {
  core
}

# One import per member makes R load all eight, each at the version DESCRIPTION
# asks for, before .onAttach() runs. A member that is missing, broken or too
# old therefore stops library(rseo) before anything is attached. tidyverse
# loads its members only while it attaches them.
#' @importFrom pagerankr pagerank
#' @importFrom pslr public_suffix
#' @importFrom punycoder puny_encode
#' @importFrom raddr addr_parse
#' @importFrom robotstxtr robots_fetch
#' @importFrom rurl safe_parse_url
#' @importFrom sitemapr read_sitemap
#' @importFrom ssrfr ssrf_fetch
NULL

# Members whose start-up message is only a greeting. Every other member's
# message reaches the user, such as the reminder that pslr::psl_reminder()
# turns on. tidyverse silences all of its members.
greeters <- "punycoder"

.onAttach <- function(libname, pkgname) {
  # When .onAttach() fails, R detaches whatever is second on the search path
  # and takes it to be rseo. So take off again what was added on top of rseo:
  # otherwise rseo stays attached, and the next library(rseo) does nothing and
  # reports nothing.
  before <- search()
  attached <- FALSE
  on.exit(if (!attached) detach_all(setdiff(search(), before)))

  lapply(core[!is_attached(core)], attach_member)
  packageStartupMessage(rseo_attach_message(core))
  # The conflicted package makes every conflict an error, so a list is no use.
  if (!is_attached("conflicted")) {
    conflicts <- rseo_conflicts()
    if (length(conflicts) > 0L) {
      packageStartupMessage(rseo_conflict_message(conflicts))
    }
  }
  attached <- TRUE
  invisible()
}

is_attached <- function(pkg) {
  paste0("package:", pkg) %in% search()
}

# warn.conflicts is off because .onAttach() prints one list for all members.
# lib.loc is where the member was loaded from, so that library() can't meet
# another copy of it.
attach_member <- function(pkg) {
  put_on <- function() {
    # package_hooks_linter forbids altering the search path from .onAttach(),
    # which is sound for an ordinary package and is the one thing a metapackage
    # exists to do. tidyverse attaches its members the same way.
    library(
      pkg,
      character.only = TRUE,
      lib.loc = dirname(getNamespaceInfo(pkg, "path")),
      warn.conflicts = FALSE
    )
  }
  if (pkg %in% greeters) suppressPackageStartupMessages(put_on()) else put_on()
}

detach_all <- function(entries) {
  for (entry in entries) {
    # Undoing our own library() calls is the one place that needs detach().
    detach(entry, character.only = TRUE) # nolint: attach_detach_linter.
  }
}

# Build the tidyverse-style attach banner: one line per member with its version.
rseo_attach_message <- function(pkgs) {
  versions <- vapply(
    pkgs,
    function(p) as.character(packageVersion(p)),
    character(1)
  )
  entries <- paste0("  v ", format(pkgs), " ", versions)
  paste(c("-- Attaching rseo packages --", entries), collapse = "\n")
}
