#!/bin/bash
# Build, tally, record and replay one fixture from its design (catalog/ext4/designs/<slug>.json), from scratch.
# Usage (in WSL as root, from the repository root): bash <this folder>/build-design.sh <slug>
# Steps (fixture.md section 5, "The build flow"): new-fixture.py (with --rebuild when the fixture exists), build.py (which stores
# the image as <slug>-img0.vhdx), tally.py fixture, then tally.py aimed: every case the log introduces must be held in the tally;
# when one is not, the build is redone, up to three builds, and then a note in the build record names what is still missing. Then
# regen-fixture.py records the view, the dump, the tally, the manifest and the readme's facts from the image and the log, and
# validates every file it wrote once. Then replay.py: the log rebuilt on a fresh image must tally the same cases, else the build
# fails with the differing IDs. Then lint-fixture.py on the fixture, and the stored and the disk size. Prints one line per step;
# stops at the first failing step (exit 1).
# The work folders (build, observe, replay, and the tally's unpacked disks) are under $CORPUS_WORK_ROOT, default /root: WSL's ext4,
# which keeps holes but stops at 16 TiB per file; a disk above that is built with CORPUS_WORK_ROOT on an XFS mount.
set -u
slug=${1:?usage: build-design.sh <slug>}
here=$(cd "$(dirname "$0")" && pwd)
design=catalog/ext4/designs/$slug.json
[ -f "$design" ] || { echo "no design: $design"; exit 2; }
work=${CORPUS_WORK_ROOT:-/root}
export CORPUS_UNPACK_DIR=${CORPUS_UNPACK_DIR:-$work}
store=$(python3 -c 'import sys; sys.path.insert(0, "tools/corpus/common"); import fixturelib as f; print(f.image_dir("ext4"))')
for attempt in 1 2 3; do
  if [ -f "images/ext4/$slug.build.json" ]; then
    python3 tools/corpus/common/new-fixture.py ext4 "$slug" --rebuild || exit 1
  else
    python3 tools/corpus/common/new-fixture.py ext4 "$slug" || exit 1
  fi
  python3 "$here/build.py" "$slug" --packing "$design" --work "$work/corpus-build-$slug" || exit 1
  python3 tools/corpus/common/tally.py fixture "$slug" || exit 1
  if missing=$(python3 tools/corpus/common/tally.py aimed "$slug"); then
    echo "$missing"
    break
  fi
  echo "$missing (build $attempt of 3)"
  if [ "$attempt" = 3 ]; then
    python3 tools/corpus/common/fixture-log.py --record "images/ext4/$slug.build.json" note \
      "after 3 builds the tally still misses cases the log introduces: ${missing#*: }" || exit 1
  fi
done
python3 tools/corpus/common/regen-fixture.py ext4 "$slug" --scripts "$here" --packing "$design" \
  --work "$work/corpus-observe-$slug" || exit 1
python3 tools/corpus/common/replay.py "$slug" --scripts "$here" --work "$work/corpus-replay-$slug" || exit 1
python3 tools/corpus/common/lint-fixture.py "images/ext4/$slug.build.json"
echo "image: $(stat -c %s "$store/$slug-img0.vhdx") bytes stored, disk $(qemu-img info --output=json "$store/$slug-img0.vhdx" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["virtual-size"])') bytes"
