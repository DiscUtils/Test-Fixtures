#!/bin/bash
# The Linux steps of a fixture (WSL, as root, repository root):  host.sh build|stage|regen SLUG...
#   build   import or break, tally, store (build-design.sh --no-observe)
#   stage   the stored volume as a disk for Windows, and as a raw file for the outside readers under $RAW (default /root/refs-raw)
#   regen   after the reads: view, dump, tally, manifest, readme, lint; with nothing left the fixture is marked as finished and its image packed
set -u
export PYTHONIOENCODING=utf-8:backslashreplace CORPUS_IMAGE_STORE=${CORPUS_IMAGE_STORE:-/mnt/n/Personal/DiscUtils-Test-Fixtures/images}
RAW=${RAW:-/root/refs-raw}; what=$1; shift; here=$(cd "$(dirname "$0")" && pwd); bad=0
for s in "$@"; do
  case $what in
    build) bash tools/corpus/phase2/build-design.sh --no-observe "$s" 2>&1 | tail -n "${LINES_SHOWN:-4}" | sed "s/^/$s: /"; [ "${PIPESTATUS[0]}" = 0 ] || bad=1 ;;
    stage) python3 "$here/stage.py" --raw "$RAW" "$s" || bad=1 ;;
    regen) python3 tools/corpus/common/regen-fixture.py refs "$s" --packing "catalog/refs/designs/$s.json" --work "/root/corpus-observe-$s" 2>&1 | tail -n "${LINES_SHOWN:-6}"
           python3 "$here/purpose.py" "$s"; odd=$(python3 tools/corpus/phase2/observe.py "$s" --unexpected); echo "$odd"
           said=$(python3 tools/corpus/common/lint-fixture.py "images/refs/$s.build.json" --verbose 2>&1); e=$?; echo "$said" | tail -n 12
           if [ -z "$odd" ] && [ $e = 0 ]; then python3 tools/corpus/phase2/finished.py --set "$s" && nice -n 19 python3 tools/corpus/common/store-pack.py refs --slug "$s" || bad=1; else bad=1; fi ;;
    *) echo "unknown: $what"; exit 2 ;;
  esac
done
exit $bad
