#!/usr/bin/env bash
# release-replay v1
#
# Checks that the fleet can be released in the planned order. Each step runs
# R CMD check on one package against exactly the fleet versions CRAN would hold
# at that point, in private libraries. The steps are in
# release-replay-steps.txt.
#
#   tools/release-replay.sh build DIR            build every version (minutes)
#   tools/release-replay.sh check DIR [ID ...]   run all steps, or those named
#
# DIR is a work directory outside git, such as tmp/release-replay-<date>.
# `build` wants it absent or empty and leaves about 350 MB there. `check` can
# run again on the same DIR. It takes about an hour in all, so run it
# through heavy-slot with 3 cores.
#
# `<pkg>_C` is what CRAN serves today. `<pkg>_M` is origin/main, fetched from
# the clone in $FLEET_DIR (default ~/Projects). JOBS sets the parallel checks
# (default 3). DIR/versions.txt records what was built.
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

die() { echo "release-replay: $*" >&2; exit 2; }
usage() { sed -n '3,26s/^# \{0,1\}//p' "$self" >&2; exit 2; }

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

build() {
  if [ -d "$dir" ] && [ -n "$(ls -A "$dir")" ]; then die "$dir is not empty"; fi
  mkdir -p "$dir"/tar "$dir"/src "$dir"/pk "$dir"/log
  dir=$(cd "$dir" && pwd)
  local p sha env=""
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
    install_one "${p}_C" "$(libs "$env")"
    env="$env ${p}_C"
  done
  env=""
  for p in $main_pkgs; do
    # A ref of its own: another session's fetch can move FETCH_HEAD.
    git -C "$fleet/$p" fetch -q origin "+refs/heads/main:refs/release-replay/$$" ||
      die "fetching $p failed"
    sha=$(git -C "$fleet/$p" rev-parse "refs/release-replay/$$")
    git -C "$fleet/$p" update-ref -d "refs/release-replay/$$"
    mkdir "$dir/src/$p"
    git -C "$fleet/$p" archive "$sha" | tar -x -C "$dir/src/$p"
    echo "$p main $sha" >>"$dir/versions.part"
    mkdir "$dir/src/$p-build"
    (cd "$dir/src/$p-build" &&
      R CMD build --no-build-vignettes --no-manual "$dir/src/$p") \
      >"$dir/log/${p}_M.build" 2>&1 ||
      die "building $p failed, see $dir/log/${p}_M.build"
    mv "$dir/src/$p-build"/*.tar.gz "$dir/tar/${p}_M.tar.gz"
    install_one "${p}_M" "$(libs "$env")"
    env="$env ${p}_M"
  done
  mv "$dir/versions.part" "$dir/versions.txt"
  cat "$dir/versions.txt"
}

# Stops when a fleet package the step needs would come from outside DIR/pk,
# such as the user's own library, since the check would then prove nothing.
check_env() { # tarball, R_LIBS
  R_LIBS=$2 Rscript -e 'a <- commandArgs(TRUE)
    fleet <- strsplit(a[2], " ")[[1]]
    fields <- c("Depends", "Imports", "LinkingTo", "Suggests")
    needs <- function(dcf, fields) {
      x <- unlist(strsplit(dcf[1, intersect(fields, colnames(dcf))], ","))
      intersect(trimws(sub("[(].*", "", x)), fleet)
    }
    tmp <- tempfile(); dir.create(tmp); untar(a[1], exdir = tmp)
    todo <- needs(read.dcf(Sys.glob(file.path(tmp, "*", "DESCRIPTION"))), fields)
    seen <- character(); bad <- character()
    while (length(todo)) {
      p <- todo[1]; todo <- todo[-1]
      if (p %in% seen) next
      seen <- c(seen, p)
      at <- find.package(p, quiet = TRUE)
      if (!length(at)) { bad <- c(bad, p); next }
      root <- paste0(normalizePath(a[3]), "/")
      if (!startsWith(normalizePath(at[1]), root)) bad <- c(bad, p)
      todo <- c(todo, needs(read.dcf(file.path(at[1], "DESCRIPTION")), fields[1:3]))
    }
    if (length(bad)) { cat("not in the step:", bad, "\n"); quit(status = 1) }' \
    "$1" "$main_pkgs seor" "$dir/pk"
}

one() { # a row of the steps file
  local id want pkg env out got t0=$SECONDS
  IFS='|' read -r id want pkg env <<<"$1"
  out=$dir/chk/$id
  rm -rf "$out"
  mkdir -p "$out"
  local lib
  lib=$(libs "$env")
  if ! check_env "$dir/tar/$pkg.tar.gz" "$lib" >"$out/env.txt" 2>&1; then
    got="incomplete"
  else
    # Suggests stay forced, so an unmet version floor there fails the step.
    R_LIBS=$lib _R_CHECK_FORCE_SUGGESTS_=true \
      R CMD check --no-manual --ignore-vignettes -o "$out" \
      "$dir/tar/$pkg.tar.gz" >"$out/out.txt" 2>&1 || true
    case $(grep '^Status: ' "$out/out.txt" || true) in
      *ERROR* | *WARNING*) got="fail" ;;
      "Status: "*) got="pass" ;;
      *) got="incomplete" ;;
    esac
  fi
  echo "$got|$((SECONDS - t0))" >"$out/result"
}

check() {
  [ -d "$dir" ] || die "no such directory: $dir"
  dir=$(cd "$dir" && pwd)
  [ -f "$dir/versions.txt" ] || die "$dir holds no finished build"
  local rows id want pkg env got secs state=0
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
    secs=""
    IFS='|' read -r got secs 2>/dev/null <"$dir/chk/$id/result" || got="incomplete"
    # `fail:<text>` wants a failure whose log holds <text>, so a wrong order
    # that fails for another reason doesn't count.
    if [ "$got" = fail ] && [ "${want%%:*}" = fail ] &&
      ! grep -rqF -- "${want#fail:}" "$dir/chk/$id"; then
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
    echo "$id: $pkg with $env: $got, expected $want (${secs:-0}s)"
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
  _one) one "$1" ;;
  *) usage ;;
esac
