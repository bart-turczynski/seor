#' Report function-name conflicts involving rseo packages
#'
#' Lists the functions that an `rseo` member and another attached package both
#' export, or two members do, and says which package wins. `library(rseo)`
#' shows the same list when there is anything in it.
#'
#' It mirrors `tidyverse::tidyverse_conflicts()`: only functions count, and the
#' same function exported by two packages is not a conflict.
#'
#' @return A named list of class `rseo_conflicts`, which prints one line per
#'   conflict. Each name is a function and each value is the character vector
#'   of attached packages that export a different function of that name, ordered
#'   as they appear on the search path (earliest = winner).
#'
#' @examples
#' rseo_conflicts()
#'
#' @export
rseo_conflicts <- function() {
  pkgs <- sub("^package:", "", grep("^package:", search(), value = TRUE))
  exports <- lapply(pkgs, \(pkg) ls(package_env(pkg)))
  owners <- split(
    rep(pkgs, lengths(exports)),
    factor(unlist(exports), levels = sort(unique(unlist(exports))))
  )

  shared <- Filter(\(x) length(x) > 1L && any(x %in% core), owners)
  distinct <- Map(distinct_owners, shared, names(shared))
  conflicts <- Filter(\(x) length(x) > 1L && any(x %in% core), distinct)
  structure(conflicts, class = "rseo_conflicts")
}

package_env <- function(pkg) {
  as.environment(paste0("package:", pkg))
}

# The packages in `pkgs`, which export the name `fun`, that export different
# functions under it. Packages that share one function count once, under the
# rseo member's name if it is one of them.
distinct_owners <- function(pkgs, fun) {
  is_fun <- \(pkg) {
    exists(fun, envir = package_env(pkg), mode = "function", inherits = FALSE)
  }
  pkgs <- Filter(is_fun, pkgs)
  funs <- lapply(pkgs, \(pkg) get(fun, envir = package_env(pkg)))
  same_as <- vapply(
    funs,
    \(f) Position(\(other) identical(f, other), funs),
    integer(1)
  )
  sharing <- split(pkgs, same_as)
  vapply(
    unname(sharing),
    \(x) c(intersect(x, core), x)[[1L]],
    character(1)
  )
}

#' @export
print.rseo_conflicts <- function(x, ...) {
  if (length(x) == 0L) {
    cat("No conflicts between rseo packages and other attached packages.\n")
  } else {
    cat(rseo_conflict_message(x), "\n", sep = "")
  }
  invisible(x)
}

# One line per conflict: "  x winner::f() masks other::f()".
rseo_conflict_message <- function(conflicts) {
  calls <- Map(
    \(pkgs, fun) paste0(pkgs, "::", fun, "()"),
    conflicts,
    names(conflicts)
  )
  winners <- vapply(calls, \(x) x[[1L]], character(1))
  masked <- vapply(calls, \(x) toString(x[-1L]), character(1))
  paste(
    c(
      "-- Conflicts ------------------ rseo_conflicts() --",
      paste0("  x ", format(winners), " masks ", masked)
    ),
    collapse = "\n"
  )
}
