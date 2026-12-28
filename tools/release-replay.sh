#!/usr/bin/env bash
# release-replay v2
#
# Checks that the fleet can be released in the planned order. Each step runs
# R CMD check on one package against exactly the fleet versions CRAN would hold
# at that point, in private libraries. The steps are in
# release-replay-steps.txt.
#
#   tools/release-replay.sh build DIR            build every version (minutes)
#   tools/release-replay.sh check DIR [ID ...]   run all steps, or those named
#   tools/release-replay.sh pack DIR             copy the sources for a server
#
# DIR is a work directory outside git, such as tmp/release-replay-<date>.
# `build` wants it absent or empty and leaves about 350 MB there. `check` can
# run again on the same DIR. Run the steps on the servers, with
# release-replay-job.sh (design/release-checklist.md, step 2): on 28 December
# 2026, 26 steps took about 15 minutes there, and 10 more took 9 and 16 minutes
# in two jobs. `pack` makes the $FLEET_DIR they need. It puts the clones
# straight into DIR, and release-replay-job.sh looks for a folder named `fleet`,
# so end DIR in `/fleet`. To replay a release commit that is not on main, see
# the same step 2.
#
# `<pkg>_C` is what CRAN serves today. `<pkg>_M` is origin/main, fetched from
# the clone in $FLEET_DIR (default ~/Projects). `<pkg>_P` is a patch release
# that is still to come, from its branch in `patches` below. JOBS sets the
# parallel checks (default 3). DIR/versions.txt records what was built.
#
# FORCE_SUGGESTS=false is for a machine that lacks some suggested package from
# outside the fleet. Fleet packages have to be in the step either way, each at
# the version that is asked for.
#
# Not covered: vignettes are neither built nor run, and packages from outside
# the fleet come from your own R library, at whatever version it holds.
#
# Exit 0: every step ended as its row expects. Exit 1: one did not. Exit 2:
# usage, a failed build, or a step whose environment is incomplete.
set -euo pipefail

self=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
steps_file=$(dirname "$self")/release-replay-steps.txt
fleet=${FLEET_DIR:-$HOME/Projects}
jobs=${JOBS:-3}
# Both lists are in dependency order. Move a package into cran_pkgs once CRAN
# serves it.
cran_pkgs="punycoder raddr pslr rurl ssrfr robotstxtr pagerankr"
main_pkgs="punycoder raddr pslr rurl ssrfr robotstxtr sitemapr pagerankr"
# Patch releases to come, as <pkg>:<branch>. Empty when there is none.
patches=""

die() { echo "release-replay: $*" >&2; exit 2; }
usage() { sed -n '3,/^set /s/^# \{0,1\}//p' "$self" >&2; exit 2; }

steps() { grep -Ev '^[[:space:]]*(#|$)' "$steps_file"; }

# The R_LIBS value for a space-separated list of <pkg>_C and <pkg>_M names.
libs() {
  local out="" x
  for x in $1; do out="$out$dir/pk/$x:"; done
  printf '%s' "${out%:}"
}

install_one() { # name, R_LIBS
  mkdir -p "$dir/pk/$1"
  R_LIBS=$2 R CMD INSTALL --no-docs --no-test-load -l "$dir/pk/$1" \
    "$dir/tar/$1.tar.gz" >"$dir/log/$1.install" 2>&1 ||
    die "installing $1 failed, see $dir/log/$1.install"
}

# Fetches a branch of a fleet clone and prints its commit. It uses a ref of its
# own, because another session's fetch can move FETCH_HEAD.
branch_sha() { # package, branch
  local ref=refs/release-replay/$$
  git -C "$fleet/$1" fetch -q origin "+refs/heads/$2:$ref" || return 1
  git -C "$fleet/$1" rev-parse "$ref"
  git -C "$fleet/$1" update-ref -d "$ref"
}

build_branch() { # package, branch, name, R_LIBS
  local sha src=$dir/src/$3
  sha=$(branch_sha "$1" "$2") || die "fetching $1 $2 failed"
  mkdir -p "$src/$1" "$src/out"
  git -C "$fleet/$1" archive "$sha" | tar -x -C "$src/$1"
  (cd "$src/out" && R CMD build --no-build-vignettes --no-manual "$src/$1") \
    >"$dir/log/$3.build" 2>&1 ||
    die "building $3 failed, see $dir/log/$3.build"
  mv "$src/out"/*.tar.gz "$dir/tar/$3.tar.gz"
  echo "$1 $2 $sha" >>"$dir/versions.part"
  install_one "$3" "$4"
}

build() {
  if [ -d "$dir" ] && [ -n "$(ls -A "$dir")" ]; then die "$dir is not empty"; fi
  mkdir -p "$dir"/tar "$dir"/src "$dir"/pk "$dir"/log
  dir=$(cd "$dir" && pwd)
  local p cran="" env=""
  for p in $cran_pkgs; do
    mkdir "$dir/src/$p-cran"
    Rscript -e 'a <- commandArgs(TRUE)
      d <- download.packages(a[1], a[2], type = "source", quiet = TRUE,
        repos = "https://cloud.r-project.org")
      if (nrow(d) != 1L) stop("CRAN does not serve ", a[1])
      stopifnot(file.rename(d[1, 2], a[3]))
      cat(a[1], "CRAN", strsplit(basename(d[1, 2]), "_|[.]tar")[[1]][2], "\n")' \
      "$p" "$dir/src/$p-cran" "$dir/tar/${p}_C.tar.gz" >>"$dir/versions.part" ||
      die "downloading $p failed"
    install_one "${p}_C" "$(libs "$cran")"
    cran="$cran ${p}_C"
  done
  for p in $patches; do
    build_branch "${p%%:*}" "${p#*:}" "${p%%:*}_P" "$(libs "$cran")"
  done
  for p in $main_pkgs; do
    build_branch "$p" main "${p}_M" "$(libs "$env")"
    env="$env ${p}_M"
  done
  mv "$dir/versions.part" "$dir/versions.txt"
  cat "$dir/versions.txt"
}

# Writes clones that hold nothing but the commits `build` wants, and that are
# their own origin, so that `build` works where the fleet's clones are not.
pack() {
  if [ -d "$dir" ] && [ -n "$(ls -A "$dir")" ]; then die "$dir is not empty"; fi
  mkdir -p "$dir"
  dir=$(cd "$dir" && pwd)
  local p pkg branch sha
  for p in $main_pkgs; do
    git init -q --bare "$dir/$p"
    git -C "$dir/$p" remote add origin .
  done
  # shellcheck disable=SC2086 # one word per package
  for p in $patches $(printf '%s:main ' $main_pkgs); do
    pkg=${p%%:*}
    branch=${p#*:}
    sha=$(branch_sha "$pkg" "$branch") || die "fetching $pkg $branch failed"
    git -C "$dir/$pkg" -c protocol.file.allow=always fetch -q --depth 1 \
      "file://$(cd "$fleet/$pkg" && pwd)" "$sha:refs/heads/$branch" ||
      die "copying $pkg $branch failed"
    echo "$pkg $branch $sha"
  done
}

# Stops when a fleet package the step needs is older than the tested package
# asks for, or would come from outside DIR/pk, such as the user's own library,
# since the check would then prove nothing.
check_env() { # tarball, R_LIBS
  R_LIBS=$2 Rscript -e 'a <- commandArgs(TRUE)
    fleet <- strsplit(a[2], " ")[[1]]
    fields <- c("Depends", "Imports", "LinkingTo", "Suggests")
    needs <- function(dcf, fields) {
      x <- unlist(strsplit(dcf[1, intersect(fields, colnames(dcf))], ","))
      pkg <- trimws(sub("[(].*", "", x))
      floor <- ifelse(grepl(">=", x), gsub(".*>=|[) \n]", "", x), "0")
      setNames(floor, pkg)[pkg %in% fleet]
    }
    tmp <- tempfile(); dir.create(tmp); untar(a[1], exdir = tmp)
    todo <- needs(read.dcf(Sys.glob(file.path(tmp, "*", "DESCRIPTION"))), fields)
    old <- character()
    seen <- character(); bad <- character()
    while (length(todo)) {
      p <- names(todo)[1]; floor <- todo[[1]]; todo <- todo[-1]
      at <- find.package(p, quiet = TRUE)
      if (!length(at)) { bad <- union(bad, p); next }
      if (packageVersion(p) < floor) old <- union(old, paste(p, "below", floor))
      if (p %in% seen) next
      seen <- c(seen, p)
      root <- paste0(normalizePath(a[3]), "/")
      if (!startsWith(normalizePath(at[1]), root)) bad <- c(bad, p)
      todo <- c(todo, needs(read.dcf(file.path(at[1], "DESCRIPTION")), fields[1:3]))
    }
    if (length(bad)) cat("not in the step:", bad, "\n")
    if (length(old)) cat("too old:", toString(old), "\n")
    if (length(c(bad, old))) quit(status = 1)' \
    "$1" "$main_pkgs seor" "$dir/pk"
}

one() { # a row of the steps file
  local id want pkg env out got status="" t0=$SECONDS
  IFS='|' read -r id want pkg env <<<"$1"
  out=$dir/chk/$id
  rm -rf "$out"
  mkdir -p "$out"
  local lib
  lib=$(libs "$env")
  if ! check_env "$dir/tar/$pkg.tar.gz" "$lib" >"$out/env.txt" 2>&1; then
    got="incomplete"
  else
    # NOT_CRAN unset, whatever the shell says: CRAN's own run is the question.
    env -u NOT_CRAN R_LIBS="$lib" \
      _R_CHECK_FORCE_SUGGESTS_="${FORCE_SUGGESTS:-true}" \
      R CMD check --no-manual --ignore-vignettes -o "$out" \
      "$dir/tar/$pkg.tar.gz" >"$out/out.txt" 2>&1 || true
    status=$(grep '^Status: ' "$out/out.txt" || true)
    case $status in
      *ERROR* | *WARNING*) got="fail" ;;
      "Status: "*) got="pass" ;;
      *) got="incomplete" ;;
    esac
  fi
  echo "$got|$((SECONDS - t0))|$status" >"$out/result"
}

check() {
  [ -d "$dir" ] || die "no such directory: $dir"
  dir=$(cd "$dir" && pwd)
  [ -f "$dir/versions.txt" ] || die "$dir holds no finished build"
  # An old build is allowed, so say what is being checked.
  cat "$dir/versions.txt"
  local rows id want pkg env got secs status state=0
  if [ $# -eq 0 ]; then
    rows=$(steps) || die "no steps in $steps_file"
  else
    rows=""
    for id in "$@"; do
      rows="$rows$(steps | grep "^$id|" || die "no step $id")"$'\n'
    done
  fi
  # A stale result must not stand in for a step that dies before writing one.
  while IFS='|' read -r id _; do
    [ -z "$id" ] || rm -f "$dir/chk/$id/result"
  done <<<"$rows"
  printf '%s' "$rows" | tr '\n' '\0' |
    xargs -0 -P "$jobs" -I{} "$self" _one "$dir" {} || true
  while IFS='|' read -r id want pkg env; do
    [ -n "$id" ] || continue
    secs="" status=""
    IFS='|' read -r got secs status 2>/dev/null <"$dir/chk/$id/result" || got="incomplete"
    # `fail:<text>` wants a failed test whose headline holds <text>, so a wrong
    # order that fails for another reason doesn't count. The rest of the log
    # can hold <text> too: testthat lists the skipped tests by file name.
    if [ "$got" = fail ] && [ "${want%%:*}" = fail ] &&
      ! cat "$dir/chk/$id"/*.Rcheck/tests/*.fail 2>/dev/null |
        grep -E '(Failure|Error) \(' |
        grep -F -- "${want#fail:}" >/dev/null; then
      got="another failure"
    fi
    if [ "$got" = "${want%%:*}" ]; then
      printf 'ok        '
    elif [ "$got" = incomplete ]; then
      printf 'STOPPED   '
      state=2
    else
      printf 'MISMATCH  '
      [ "$state" -eq 2 ] || state=1
    fi
    echo "$id: $pkg with $env: $got, expected $want (${secs:-0}s) ${status#Status: }"
  done <<<"$rows"
  echo "logs: $dir/chk/<id>/"
  return "$state"
}

[ $# -ge 2 ] || usage
cmd=$1
dir=$2
shift 2
case $cmd in
  build) [ $# -eq 0 ] || usage; build ;;
  check) check "$@" ;;
  pack) [ $# -eq 0 ] || usage; pack ;;
  _one) one "$1" ;;
  *) usage ;;
esac
