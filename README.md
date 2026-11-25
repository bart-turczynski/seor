
<!-- README.md is generated from README.Rmd. Please edit that file -->

# seor <img src="man/figures/logo.png" align="right" height="139" alt="hex logo, white on black" />

<!-- badges: start -->

<!-- The row follows design/fleet-standard.md, "Badge row". seor is off CRAN,
     so r-universe takes slot 1 and the CRAN and dependencies badges are left
     out until it is accepted (design/release-checklist.md). The FOSSA pair
     is slot 17: seor is one of the three FOSSA packages, and its project is
     created by the first `fossa analyze` run on main. Setup for OpenSSF Best
     Practices: design/badges.md. -->

[![r-universe](https://bart-turczynski.r-universe.dev/seor/badges/version)](https://bart-turczynski.r-universe.dev/seor)
[![Pipeline](https://gitlab.com/bart-turczynski/seor/badges/main/pipeline.svg)](https://gitlab.com/bart-turczynski/seor/-/pipelines)
[![Coverage](https://gitlab.com/bart-turczynski/seor/badges/main/coverage.svg)](https://gitlab.com/bart-turczynski/seor/-/pipelines)
[![Docs](https://img.shields.io/website?url=https%3A%2F%2Fbart-turczynski.gitlab.io%2Fseor%2F&label=docs&logo=gitlab&logoColor=white&up_message=pkgdown&up_color=1f75cb)](https://bart-turczynski.gitlab.io/seor/)
[![Latest
release](https://img.shields.io/gitlab/v/release/bart-turczynski%2Fseor)](https://gitlab.com/bart-turczynski/seor/-/releases)
[![Lifecycle:
experimental](https://img.shields.io/badge/lifecycle-experimental-orange.svg)](https://lifecycle.r-lib.org/articles/stages.html#experimental)
[![Project Status:
Active](https://www.repostatus.org/badges/latest/active.svg)](https://www.repostatus.org/#active)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23136687.svg)](https://doi.org/10.5281/zenodo.23136687)
[![Zenodo](https://img.shields.io/badge/Zenodo-all_software-1682D4?logo=zenodo&logoColor=white)](https://zenodo.org/search?q=metadata.creators.person_or_org.identifiers.identifier:0000-0002-8788-7980)
[![OpenSSF Best
Practices](https://www.bestpractices.dev/projects/14932/badge)](https://www.bestpractices.dev/projects/14932)
[![License](https://img.shields.io/gitlab/license/bart-turczynski%2Fseor)](https://gitlab.com/bart-turczynski/seor/-/blob/main/LICENSE.md)
[![Last
commit](https://img.shields.io/gitlab/last-commit/bart-turczynski%2Fseor)](https://gitlab.com/bart-turczynski/seor/-/commits/main)
[![FOSSA
license](https://app.fossa.com/api/projects/custom%2B62973%2Fgit%2Bgitlab.com%2Fbart-turczynski%2Fseor.svg?type=shield&issueType=license)](https://app.fossa.com/projects/custom%2B62973%2Fgit%2Bgitlab.com%2Fbart-turczynski%2Fseor?ref=badge_shield&issueType=license)
[![FOSSA
security](https://app.fossa.com/api/projects/custom%2B62973%2Fgit%2Bgitlab.com%2Fbart-turczynski%2Fseor.svg?type=shield&issueType=security)](https://app.fossa.com/projects/custom%2B62973%2Fgit%2Bgitlab.com%2Fbart-turczynski%2Fseor?ref=badge_shield&issueType=security)
<!-- badges: end -->

`seor` bundles a suite of focused R packages for SEO and web-developer
workflows into a single metapackage. Installing `seor` installs every
member; `library(seor)` attaches them all at once, in the style of the
`tidyverse` metapackage.

## Installation

`seor` is not on CRAN yet: a metapackage can go there only once all of
its hard dependencies have. Install it, with every member, from
r-universe:

``` r
install.packages(
  "seor",
  repos = c("https://bart-turczynski.r-universe.dev", "https://cloud.r-project.org")
)
```

Or the development version from GitLab. `pak` reads the `Remotes:` field
in `DESCRIPTION`, so members tracked from GitLab (including those not
yet on CRAN) are fetched too:

``` r
# install.packages("pak")
pak::pak("gitlab::bart-turczynski/seor")
```

Some members compile C or C++ code from source. `punycoder` uses
`libidn2` when it is present at build time, and `robotstxtr` needs a
C++17 compiler. `ssrfr` needs `libcurl` 7.73.0 or later.

## Usage

``` r
library(seor)
#> -- Attaching seor packages --
#>   v rurl      ...
#>   v punycoder ...
#>   ...

seor_packages()    # the member packages
seor_conflicts()   # name collisions among attached packages
```

## Members

Each member has its own site, and an `llms.txt` there for agents.

| Package | Purpose | On CRAN | Site | llms.txt |
|----|----|:--:|----|----|
| `rurl` | URL parsing and manipulation | yes | [site](https://bart-turczynski.gitlab.io/rurl/) | [llms.txt](https://bart-turczynski.gitlab.io/rurl/llms.txt) |
| `punycoder` | Punycode / internationalized-domain conversion | yes | [site](https://bart-turczynski.gitlab.io/punycoder/) | [llms.txt](https://bart-turczynski.gitlab.io/punycoder/llms.txt) |
| `pslr` | Public Suffix List lookups | yes | [site](https://bart-turczynski.gitlab.io/pslr/) | [llms.txt](https://bart-turczynski.gitlab.io/pslr/llms.txt) |
| `raddr` | IP address parsing and classification | yes | [site](https://bart-turczynski.gitlab.io/raddr/) | [llms.txt](https://bart-turczynski.gitlab.io/raddr/llms.txt) |
| `sitemapr` | XML sitemap parsing | no | [site](https://bart-turczynski.gitlab.io/sitemapr/) | [llms.txt](https://bart-turczynski.gitlab.io/sitemapr/llms.txt) |
| `pagerankr` | PageRank estimation | yes | [site](https://bart-turczynski.gitlab.io/pagerankr/) | [llms.txt](https://bart-turczynski.gitlab.io/pagerankr/llms.txt) |
| `robotstxtr` | `robots.txt` parsing | yes | [site](https://bart-turczynski.gitlab.io/robotstxtr/) | [llms.txt](https://bart-turczynski.gitlab.io/robotstxtr/llms.txt) |
| `ssrfr` | Server-side request forgery guard for fetches | yes | [site](https://bart-turczynski.gitlab.io/ssrfr/) | [llms.txt](https://bart-turczynski.gitlab.io/ssrfr/llms.txt) |

## Learn more

- The site: <https://bart-turczynski.gitlab.io/seor/>
- Getting started: `vignette("introduction", package = "seor")`
- Contributing, including the development setup and the local gate:
  [`CONTRIBUTING.md`](https://gitlab.com/bart-turczynski/seor/-/blob/main/CONTRIBUTING.md)
