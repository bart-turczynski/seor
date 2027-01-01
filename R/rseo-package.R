#' rseo: install and load packages for search engine optimization
#'
#' `rseo` is a metapackage. It does not define analysis functions of its own;
#' instead it bundles a curated set of focused packages so that a single
#' `install.packages("rseo")` pulls them in and a single `library(rseo)`
#' attaches them all, the way `tidyverse` does for its members.
#'
#' Use [rseo_packages()] to see the member packages and [rseo_conflicts()] to
#' inspect function-name collisions on the search path.
#'
#' @keywords internal
#' @importFrom utils packageVersion
"_PACKAGE"
