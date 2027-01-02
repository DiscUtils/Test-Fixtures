#!/bin/bash
# Build, tally, record and replay one fixture from its design (catalog/<fs>/designs/<slug>.json; <fs> is the slug's first part), from scratch.
# Usage (in WSL as root, from the repository root): bash <this folder>/build-design.sh [--resume] [--no-observe] <slug>
# --no-observe: for a format whose observation runs elsewhere later: build, tally and replay, then stop. No view, manifest or lint, and the
# fixture is not finished; regen-fixture.py observes it then.
# --resume: nothing to do for a fixture that this script finished clean and that has not changed since (finished.py), for a batch that was
# stopped. A build that was stopped, or not clean, is made anew.
# A new fixture whose design does not say for each case what a wrong reader returns ("shows", exposes.py) is NOT CLEAN before anything is built.
# Steps (fixture.md section 5, "The build flow"): new-fixture.py (with --rebuild when the fixture exists), build.py (which stores
# the image as <slug>-img0.vhdx), tally.py fixture, then tally.py aimed: every case the log introduces must be held in the tally;
# when one is not, the build is redone, up to three builds, but not again when a second build misses the same cases (the design or the
# rule is wrong then, not the timing); a note in the build record names what is still missing. Then
# regen-fixture.py records the view, the dump, the tally, the manifest and the readme's facts from the image and the log, and
# validates every file it wrote once. A case held by another object and not by its own subject (tally.py elsewhere) is named, and the
# build is not clean. So is a wrong checksum on an object that no case about one explains (tally.py checksums). What the observation shows and nobody said it would (observe.py --unexpected: a disagreement, a
# dump that contradicts itself, a kernel line; the design's "accepted" lets a line through) is named, and the build is not clean. Then replay.py: the log rebuilt on a fresh image must tally the same cases, else the build
# fails with the differing IDs. Then lint-fixture.py on the fixture, and the stored and the disk size. Prints one line per step;
# stops at the first failing step (exit 1). A fixture whose tally still misses an aimed case, or with a lint problem other than the
# readme's purpose (fill-left, written by a person afterwards), is finished, but the script says so and exits 1.
# The work folders (build, observe, replay, and the tally's unpacked disks) are under $CORPUS_WORK_ROOT, default /root: WSL's ext4,
# which keeps holes but stops at 16 TiB per file; a disk above that is built with CORPUS_WORK_ROOT on an XFS mount.
set -u
failed=""
before=""
resume=""
observe=1
while :; do
  case "${1:-}" in
    --resume) resume=1 ;;
    --no-observe) observe="" ;;
    *) break ;;
  esac
  shift
done
slug=${1:?usage: build-design.sh [--resume] [--no-observe] <slug>}
here=$(cd "$(dirname "$0")" && pwd)
fs=${slug%%-*}
design=catalog/$fs/designs/$slug.json
[ -f "$design" ] || { echo "no design: $design"; exit 2; }
if [ -n "$resume" ] && python3 "$here/finished.py" "$slug" >/dev/null; then echo "build-design $slug: finished before"; exit 0; fi
python3 "$here/finished.py" --clear "$slug" || exit 1
said=$(python3 "$here/exposes.py" "$slug") || { echo "build-design $slug: NOT CLEAN: $said"; exit 1; }
[ -z "$said" ] || echo "$said"
work=${CORPUS_WORK_ROOT:-/root}
export CORPUS_UNPACK_DIR=${CORPUS_UNPACK_DIR:-$work}
store=$(python3 -c 'import sys; sys.path.insert(0, "tools/corpus/common"); import fixturelib as f; print(f.image_dir(sys.argv[1]))' "$fs")
for attempt in 1 2 3; do
  if [ -f "images/$fs/$slug.build.json" ]; then
    python3 tools/corpus/common/new-fixture.py "$fs" "$slug" --rebuild || exit 1
  else
    python3 tools/corpus/common/new-fixture.py "$fs" "$slug" || exit 1
  fi
  python3 "$here/build.py" "$slug" --packing "$design" --work "$work/corpus-build-$slug" || exit 1
  python3 tools/corpus/common/tally.py fixture "$slug" || exit 1
  if missing=$(python3 tools/corpus/common/tally.py aimed "$slug"); then
    echo "$missing"
    break
  fi
  echo "$missing (build $attempt of 3)"
  if [ "$attempt" = 3 ] || [ "$missing" = "$before" ]; then
    failed="the tally misses aimed cases after $attempt builds: ${missing#*: }"
    python3 tools/corpus/common/fixture-log.py --record "images/$fs/$slug.build.json" note \
      "after $attempt builds the tally still misses cases the log introduces: ${missing#*: }" || exit 1
    break
  fi
  before=$missing
done
[ -z "$observe" ] || python3 tools/corpus/common/regen-fixture.py "$fs" "$slug" --packing "$design" \
  --work "$work/corpus-observe-$slug" || exit 1
if ! far=$(python3 tools/corpus/common/tally.py elsewhere "$slug"); then
  echo "$far"
  failed="${failed:+$failed; }$far"
elif [ "${far#*: not checked}" != "$far" ]; then
  echo "$far"
fi
sums=$(python3 tools/corpus/common/tally.py checksums "$slug")
case $? in
  0) if [ "${sums#*: not checked}" != "$sums" ]; then echo "$sums"; fi ;;
  1) echo "$sums"
     failed="${failed:+$failed; }$(echo "$sums" | head -n 1)" ;;
  *) echo "$sums"; exit 1 ;;
esac
if [ -n "$observe" ] && ! odd=$(python3 "$here/observe.py" "$slug" --unexpected); then
  echo "$odd"
  failed="${failed:+$failed; }the observation shows what neither a case nor the design expects ($(echo "$odd" | wc -l) line(s))"
fi
python3 tools/corpus/common/replay.py "$slug" --work "$work/corpus-replay-$slug" || exit 1
if [ -z "$observe" ]; then
  [ -z "$failed" ] || { echo "build-design $slug: NOT CLEAN (not observed): $failed"; exit 1; }
  echo "build-design $slug: built, not observed (regen-fixture.py $fs $slug)"
  exit 0
fi
lint=$(python3 tools/corpus/common/lint-fixture.py "images/$fs/$slug.build.json" --verbose 2>&1)
lint_exit=$?
echo "$lint" | tail -n 1
bad=$(echo "$lint" | grep "^$slug \[" | grep -v "^$slug \[fill-left\]")
if [ -n "$bad" ] || [ "$lint_exit" -gt 1 ]; then
  echo "$bad"
  failed="${failed:+$failed; }lint-fixture reports problems"
fi
echo "image: $(stat -c %s "$store/$slug-img0.vhdx") bytes stored, disk $(qemu-img info --output=json "$store/$slug-img0.vhdx" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["virtual-size"])') bytes"
[ -z "$failed" ] || { echo "build-design $slug: NOT CLEAN: $failed"; exit 1; }
python3 "$here/finished.py" --set "$slug" || exit 1
[ "${CORPUS_PACK_STORE:-1}" = 0 ] || nice -n 19 python3 tools/corpus/common/store-pack.py "$fs" --slug "$slug" || echo "the image stays unpacked in the store"
