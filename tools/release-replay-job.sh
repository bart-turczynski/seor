#!/usr/bin/env bash
# What a server runs for the release replay (design/release-checklist.md, step
# 2): builds every version, checks the steps named, and copies their logs to
# $OUT. It starts in the folder that holds tools/ and fleet/, the clones that
# `release-replay.sh pack <somewhere>/fleet` made: the folder has to have that
# name. Without IDs it checks every step. The servers lack a few suggested packages from
# outside the fleet, hence FORCE_SUGGESTS.
#
#   tools/release-replay-job.sh [ID ...]
set -uo pipefail
export FLEET_DIR=$PWD/fleet JOBS=${JOBS:-2} FORCE_SUGGESTS=false
if ! tools/release-replay.sh build w; then
  cp -R w/log "$OUT/"
  exit 2
fi
tools/release-replay.sh check w "$@"
status=$?
cp w/versions.txt "$OUT/"
for step in w/chk/*/; do
  to=$OUT/$(basename "$step")
  mkdir -p "$to"
  for f in "$step"{out.txt,env.txt,result} "$step"*.Rcheck/tests/*.fail; do
    [ ! -f "$f" ] || cp "$f" "$to/"
  done
done
exit "$status"
