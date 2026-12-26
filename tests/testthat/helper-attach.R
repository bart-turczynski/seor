# What library(seor) does to a session shows only in a fresh one.

new_lib <- function(env = parent.frame()) {
  lib <- tempfile("seor-lib")
  dir.create(lib)
  lib
}

# Runs lines of code in a fresh R process, with `lib` in front of this
# session's libraries. Returns the exit status, and output and messages as one
# string.
run_r <- function(..., lib = character(), args = character()) {
  seor_path <- getNamespaceInfo("seor", "path")
  testthat::skip_if_not(
    file.exists(file.path(seor_path, "Meta", "package.rds")),
    "seor is loaded from its source, not installed"
  )
  script <- tempfile(fileext = ".R")
  out_file <- tempfile(fileext = ".txt")
  on.exit(unlink(c(script, out_file)))
  libs <- c(lib, dirname(seor_path), .libPaths())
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

# Installs a stand-in for a member that seor imports one function from.
# Returns its library.
fake_member <- function(name, version, on_attach = "NULL") {
  testthat::skip_on_cran()
  fun <- as.character(unlist(getNamespaceImports("seor")[name]))
  src <- file.path(tempfile("seor-src"), name)
  dir.create(file.path(src, "R"), recursive = TRUE)
  writeLines(
    c(
      paste("Package:", name),
      paste("Version:", version),
      "Title: Stand-In for a Member",
      "Description: Used by the tests of seor.",
      "License: MIT",
      "Author: seor",
      "Maintainer: seor <seor@example.invalid>"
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
  utils::install.packages(
    src,
    lib = lib,
    repos = NULL,
    type = "source",
    quiet = TRUE,
    INSTALL_opts = c("--no-docs", "--no-test-load")
  )
  lib
}
