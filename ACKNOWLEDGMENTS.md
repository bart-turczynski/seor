# Acknowledgments

`seor` has little code of its own. It rests on the work named here.

## The pattern

- **[tidyverse](https://tidyverse.tidyverse.org)** (Hadley Wickham and Posit):
  the idea of one package that installs a family and attaches it. The start-up
  banner follows it, and `seor_conflicts()` mirrors `tidyverse_conflicts()`.

## The members

`seor` bundles [rurl](https://bart-turczynski.gitlab.io/rurl/),
[punycoder](https://bart-turczynski.gitlab.io/punycoder/),
[pslr](https://bart-turczynski.gitlab.io/pslr/),
[raddr](https://bart-turczynski.gitlab.io/raddr/),
[sitemapr](https://bart-turczynski.gitlab.io/sitemapr/),
[pagerankr](https://bart-turczynski.gitlab.io/pagerankr/),
[robotstxtr](https://bart-turczynski.gitlab.io/robotstxtr/) and
[ssrfr](https://bart-turczynski.gitlab.io/ssrfr/). The libraries, data and
standards behind them are credited in the members' own repositories.

## Tests, documentation and site

- **testthat** runs the tests.
- **rosv** and the [OSV](https://osv.dev) database, and Sonatype Guide, read
  with **curl** and **jsonlite**, serve the dependency audits.
- **knitr** and **rmarkdown** build the vignette and the README, **roxygen2**
  the help pages, and **pkgdown** the site.
- **lintr** and **Air** check and format the code.
- The logo is set in **IBM Plex Mono** (SIL Open Font License 1.1).

## AI assistance

**Claude** (Anthropic) helped write this package and is named as co-author in
the commit history.
