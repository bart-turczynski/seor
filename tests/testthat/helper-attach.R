# What library(rseo) does to a session shows only in a fresh one.

new_lib <- function(env = parent.frame()) {
  lib <- tempfile("rseo-lib")
  dir.create(lib)
  lib
}

# Runs lines of code in a fresh R process, with `lib` in front of this
# session's libraries. Returns the exit status, and output and messages as one
# string.
run_r <- function(..., lib = character(), args = character()) {
  rseo_path <- getNamespaceInfo("rseo", "path")
  testthat::skip_if_not(
    file.exists(file.path(rseo_path, "Meta", "package.rds")),
    "rseo is loaded from its source, not installed"
  )
  script <- tempfile(fileext = ".R")
  out_file <- tempfile(fileext = ".txt")
  on.exit(unlink(c(script, out_file)))
  libs <- c(lib, dirname(rseo_path), .libPaths())
  writeLines(
    c(
      sprintf(".libPaths(%s)", deparse1(libs)),
      ...
    ),
    script
  )
  status <- suppressWarnings(system2(
    file.path(R.home("bin"), "R"),
    c("--vanilla", "--no-echo", args),
    stdin = script,
    stdout = out_file,
    stderr = out_file
  ))
  list(
    status = as.integer(status),
    text = paste(readLines(out_file, warn = FALSE), collapse = "\n")
  )
}

# Installs a stand-in for a member that rseo imports one function from.
# Returns its library.
fake_member <- function(name, version, on_attach = "NULL") {
  testthat::skip_on_cran()
  fun <- as.character(unlist(getNamespaceImports("rseo")[name]))
  src <- file.path(tempfile("rseo-src"), name)
  dir.create(file.path(src, "R"), recursive = TRUE)
  writeLines(
    c(
      paste("Package:", name),
      paste("Version:", version),
      "Title: Stand-In for a Member",
      "Description: Used by the tests of rseo.",
      "License: MIT",
      "Author: rseo",
      "Maintainer: rseo <rseo@example.invalid>"
    ),
    file.path(src, "DESCRIPTION")
  )
  writeLines(sprintf("export(%s)", fun), file.path(src, "NAMESPACE"))
  writeLines(
    c(
      sprintf("%s <- function(...) NULL", fun),
      sprintf(".onAttach <- function(libname, pkgname) {\n  %s\n}", on_attach)
    ),
    file.path(src, "R", "code.R")
  )
  lib <- new_lib()
  # Not install.packages(): on Windows it skips a package that is attached here.
  log <- tempfile(fileext = ".txt")
  status <- system2(
    file.path(R.home("bin"), "R"),
    c(
      "CMD",
      "INSTALL",
      "--no-docs",
      "--no-test-load",
      paste0("--library=", shQuote(lib)),
      shQuote(src)
    ),
    stdout = log,
    stderr = log
  )
  if (status != 0L) {
    stop(
      "could not install the stand-in:\n",
      paste(readLines(log), collapse = "\n")
    )
  }
  lib
}
