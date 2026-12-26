# Puts lists of functions on the search path as if they were packages, runs
# `code`, and takes them off again. The last one is in front.
with_fake_packages <- function(fakes, code) {
  before <- search()
  on.exit(detach_all(setdiff(search(), before)))
  for (pkg in names(fakes)) {
    # nolint next: attach_detach_linter.
    attach(
      fakes[[pkg]],
      name = paste0("package:", pkg),
      warn.conflicts = FALSE
    )
  }
  force(code)
}

member_function <- "puny_encode"

test_that("a session without conflicts says so", {
  none <- structure(list(), class = "seor_conflicts")
  expect_output(
    print(none),
    "No conflicts between seor packages and other attached packages.",
    fixed = TRUE
  )
})

test_that("seor_conflicts() names the winner first, whoever it is", {
  masking <- list(fakepkg = list(puny_encode = function(x) "other"))
  found <- with_fake_packages(masking, seor_conflicts())
  expect_s3_class(found, "seor_conflicts")
  expect_identical(found[[member_function]], c("fakepkg", "punycoder"))
})

test_that("each conflict prints as one line", {
  conflicts <- structure(
    list(
      problems = c("sitemapr", "readr"),
      cli = c("cli", "pagerankr", "other")
    ),
    class = "seor_conflicts"
  )
  expect_identical(
    utils::capture.output(print(conflicts)),
    c(
      "-- Conflicts ------------------ seor_conflicts() --",
      "  x sitemapr::problems() masks readr::problems()",
      "  x cli::cli()           masks pagerankr::cli(), other::cli()"
    )
  )
})

test_that("only different functions count", {
  same <- list(fakepkg = list(puny_encode = punycoder::puny_encode))
  expect_null(with_fake_packages(same, seor_conflicts())[[member_function]])

  data <- list(fakepkg = list(puny_encode = 1:3))
  expect_null(with_fake_packages(data, seor_conflicts())[[member_function]])
})

test_that("a package that passes a member's function on is not the winner", {
  fakes <- list(
    fakepkg1 = list(puny_encode = function(x) "other"),
    fakepkg2 = list(puny_encode = punycoder::puny_encode)
  )
  found <- with_fake_packages(fakes, seor_conflicts())
  expect_identical(found[[member_function]], c("punycoder", "fakepkg1"))
})

test_that("conflicts among other packages are not reported", {
  fakes <- list(
    fakepkg1 = list(seor_test_only = function() 1),
    fakepkg2 = list(seor_test_only = function() 2)
  )
  found <- with_fake_packages(fakes, seor_conflicts())
  expect_null(found[["seor_test_only"]])
})

test_that("library(seor) shows the conflicts, and only when there are any", {
  line <- "x punycoder::puny_encode() masks fakepkg::puny_encode()"
  out <- run_r(
    "attach(list(puny_encode = identity), name = 'package:fakepkg')",
    "library(seor)"
  )
  expect_match(out$text, line, fixed = TRUE)

  # Another package's new function can end this; that is no fault of seor's.
  skip_on_cran()
  out <- run_r("library(seor)")
  expect_no_match(out$text, "Conflicts")
})

test_that("library(seor) leaves the list to the conflicted package", {
  out <- run_r(
    "attach(list(puny_encode = identity), name = 'package:fakepkg')",
    "attach(list(), name = 'package:conflicted')",
    "library(seor)"
  )
  expect_match(out$text, "Attaching seor packages")
  expect_no_match(out$text, "Conflicts")
})

test_that("an error in the conflict report leaves nothing attached", {
  out <- run_r(
    "attach(list(), name = 'package:fakepkg')",
    "fake <- as.environment('package:fakepkg')",
    "makeActiveBinding('puny_encode', function() stop('fake failure'), fake)",
    "before <- search()",
    "try(library(seor))",
    "cat('attached nothing:', identical(search(), before), '\\n')"
  )
  expect_match(out$text, "fake failure")
  expect_match(out$text, "attached nothing: TRUE")
})
