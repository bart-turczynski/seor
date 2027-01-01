# rseo (development version)

* `citation("rseo")` gives the year in which the installed version was published or built, not the year in which you call it (#41).
* The package is now called rseo, not seor, because CRAN doesn't accept the old name; its functions are now `rseo_packages()` and `rseo_conflicts()` (seor#25).
* `library(rseo)` attaches all members or none: after a failure nothing stays attached, and the next call tries again (#24).
* `library(rseo)` stops when a member is older than the version rseo asks for, and installing rseo updates such members (#23).
* `library(rseo)` lists the functions that a member and another attached package both export, and `rseo_conflicts()` now prints that list (#24).
* `rseo_conflicts()` reports only functions, and only when they differ; its result has class `rseo_conflicts` (#24).
* `library(rseo)` no longer hides the members' start-up messages, such as the reminder that `pslr::psl_reminder()` turns on (#24).
* Installing rseo from GitLab now takes every member in the version planned for its next release, not from CRAN or a development branch (#26).
* Installing rseo from GitLab with pak no longer stops on a dependency conflict over `ssrfr` (SEOR-speqvpss).
* rseo now installs `robotstxtr` and `ssrfr` too, and `library(rseo)` attaches them, so installing rseo needs libcurl >= 7.73.0; `rseo_packages()` lists them and ignores `include_optional` (SEOR-qhpzspww).
* `citation("rseo")` carries the Zenodo concept DOI, `10.5281/zenodo.23136687` (SEOR-dvbdsvuq).

# seor 0.1.0

* First release. It is not on CRAN: `robotstxtr` and `sitemapr` still install from GitLab, and its Zenodo DOI comes from a Release on the GitHub mirror (SEOR-dvbdsvuq).
* Initial metapackage scaffold.
* seor installs `rurl`, `punycoder`, `pslr`, `sitemapr` and `pagerankr`, and `library(seor)` attaches them, and `robotstxtr` when it is installed.
* Added `seor_packages()` and `seor_conflicts()` helpers.
* `raddr` (IP address parsing and classification) joins the core members.
* `citation("seor")` and `DESCRIPTION` carry the maintainer's ORCID iD (SEOR-dvbdsvuq).
* `DESCRIPTION` has a `BugReports` field that points at the GitLab issue tracker (SEOR-oaqnafzs).
* `BugReports:` uses the `/-/issues` form CRAN's incoming check asks for, and the package help page links it (SEOR-ocbtrrnl).
* `pagerankr` is on CRAN (0.1.0), so only `robotstxtr` and `sitemapr` still install from GitLab (SEOR-wnbjpydq).
* `seor` now requires R 4.1.0 or later, as `pslr`, `punycoder`, `sitemapr` and `robotstxtr` do (SEOR-kqcbgsfc).
* Bart Turczynski is the copyright holder in `DESCRIPTION`, `LICENSE` and `LICENSE.md` (SEOR-kqcbgsfc).
* `remotes::install_gitlab("bart-turczynski/seor")` works in a clean library: `Remotes:` lists every non-CRAN dependency (SEOR-yaqhqkov).
* `remotes::install_gitlab("bart-turczynski/seor")` installs the CRAN releases of `rurl`, `pslr` and `punycoder`, not their development builds (SEOR-hqvzcfnc).
* The documentation site is `https://bart-turczynski.gitlab.io/seor/`; the earlier address `https://seor-272402.gitlab.io` no longer resolves (SEOR-hcmtspmv).
* seor now appears in r-universe search (SEOR-zfamoutf).
