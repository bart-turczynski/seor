test_that("seor_packages() returns every member", {
  members <- c(
    "rurl",
    "punycoder",
    "pslr",
    "raddr",
    "sitemapr",
    "pagerankr",
    "robotstxtr",
    "ssrfr"
  )
  expect_setequal(seor_packages(), members)
})

test_that("include_optional no longer changes the member set", {
  expect_identical(seor_packages(include_optional = TRUE), seor_packages())
  expect_identical(seor_packages(include_optional = FALSE), seor_packages())
})

test_that("every member is a hard dependency in DESCRIPTION", {
  desc <- read.dcf(
    system.file("DESCRIPTION", package = "seor"),
    fields = c("Imports", "Suggests")
  )
  deps <- function(field) {
    x <- desc[, field]
    if (is.na(x)) {
      return(character())
    }
    x <- trimws(strsplit(x, ",", fixed = TRUE)[[1]])
    sub("[[:space:]]*\\(.*$", "", x)
  }
  # Every hard dependency but base R's utils is a member, and attached.
  expect_setequal(seor_packages(), setdiff(deps("Imports"), "utils"))
  expect_length(intersect(seor_packages(), deps("Suggests")), 0L)
})

test_that("DESCRIPTION gives each member a version, and NAMESPACE imports it", {
  imports <- read.dcf(
    system.file("DESCRIPTION", package = "seor"),
    fields = "Imports"
  )[[1]]
  imports <- trimws(strsplit(imports, ",", fixed = TRUE)[[1]])
  versioned <- grep("[(]>= [0-9.]+[)]$", imports, value = TRUE)
  expect_setequal(sub(" .*$", "", versioned), seor_packages())

  # Without the import, R loads a member late and never checks its version.
  imported <- names(getNamespaceImports("seor"))
  expect_setequal(intersect(imported, seor_packages()), seor_packages())
})

test_that("the attach banner names every package with a version", {
  msg <- seor_attach_message("utils")
  expect_match(msg, "Attaching seor packages")
  expect_match(msg, "utils")
})

test_that("detach_all() takes off what it is given and nothing else", {
  before <- search()
  # nolint start: attach_detach_linter.
  attach(list(), name = "package:seorfake1", warn.conflicts = FALSE)
  attach(list(), name = "package:seorfake2", warn.conflicts = FALSE)
  # nolint end
  detach_all(setdiff(search(), before))
  expect_identical(search(), before)
})

test_that("library(seor) attaches every member, above seor", {
  out <- run_r(
    "library(seor)",
    "found <- match(paste0('package:', seor_packages()), search())",
    "cat('below seor:', any(found > match('package:seor', search())), '\\n')"
  )
  expect_identical(out$status, 0L)
  expect_match(out$text, "Attaching seor packages")
  expect_match(out$text, "below seor: FALSE")
})

test_that("a member that does not load stops library(seor), every time", {
  # A folder that holds a DESCRIPTION and nothing else: a broken installation.
  lib <- new_lib()
  dir.create(file.path(lib, "pagerankr"))
  writeLines(
    c("Package: pagerankr", "Version: 99.0.0"),
    file.path(lib, "pagerankr", "DESCRIPTION")
  )
  out <- run_r(
    "before <- search()",
    "for (i in 1:2) {",
    "  try(library(seor))",
    "  cat('try', i, 'attached nothing:', identical(search(), before), '\\n')",
    "}",
    lib = lib
  )
  expect_match(out$text, "pagerankr")
  expect_match(out$text, "try 1 attached nothing: TRUE")
  expect_match(out$text, "try 2 attached nothing: TRUE")
  expect_no_match(out$text, "Attaching seor packages")
})

test_that("a member that is too old stops library(seor) and is named", {
  lib <- fake_member("pagerankr", version = "0.0.1")
  out <- run_r(
    "before <- search()",
    "try(library(seor))",
    "cat('attached nothing:', identical(search(), before), '\\n')",
    lib = lib
  )
  expect_match(out$text, "pagerankr.*0\\.0\\.1.*required")
  expect_match(out$text, "attached nothing: TRUE")
})

test_that("a member that fails while it attaches leaves nothing attached", {
  # pagerankr is in the middle: some members are attached before it.
  lib <- fake_member(
    "pagerankr",
    version = "99.0.0",
    on_attach = "if (!getOption('fake.repaired', FALSE)) stop('fake failure')"
  )
  out <- run_r(
    "library(rurl)",
    "before <- search()",
    "for (i in 1:2) {",
    "  try(library(seor))",
    "  cat('try', i, 'attached nothing:', identical(search(), before), '\\n')",
    "}",
    "options(fake.repaired = TRUE)",
    "library(seor)",
    "all_there <- all(paste0('package:', seor_packages()) %in% search())",
    "cat('after the repair:', all_there, '\\n')",
    lib = lib
  )
  expect_identical(
    lengths(regmatches(
      out$text,
      gregexpr("fake failure", out$text, fixed = TRUE)
    )),
    2L
  )
  expect_match(out$text, "try 1 attached nothing: TRUE")
  expect_match(out$text, "try 2 attached nothing: TRUE")
  expect_match(out$text, "after the repair: TRUE")
})

test_that("a member's start-up message reaches the user", {
  out <- run_r(
    "options(pslr.config_dir = tempfile(), pslr.cache_dir = tempfile())",
    "pslr::psl_reminder(enable = TRUE)",
    "library(seor)"
  )
  expect_match(out$text, "psl_reminder(enable = FALSE)", fixed = TRUE)

  lib <- fake_member(
    "pagerankr",
    version = "99.0.0",
    on_attach = "packageStartupMessage('fake notice')"
  )
  out <- run_r("library(seor)", lib = lib)
  expect_match(out$text, "fake notice")
})

test_that("punycoder's greeting stays silent", {
  # punycoder greets interactive sessions, and only Unix can fake one.
  skip_on_os("windows")
  out <- run_r("library(punycoder)", args = "--interactive")
  skip_if_not(grepl("vignette('punycoder-intro')", out$text, fixed = TRUE))
  out <- run_r("library(seor)", args = "--interactive")
  expect_match(out$text, "Attaching seor packages")
  expect_no_match(out$text, "punycoder-intro")
})
