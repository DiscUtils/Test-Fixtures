#!/bin/bash
# Builds ReiserFS fixtures from their designs (tools/corpus/phase2/build-design.sh), each with the kernel that reads its volume: the table of the design says "reader" 5.10 for 3.5 and
# upgraded volumes (make-designs.py --readers). Usage (WSL, root, repository root): build-disk.sh [-j N] [-o LOGDIR] SLUG...    (without reiser3-)
set -u
here=$(cd "$(dirname "$0")" && pwd)
export CORPUS_IMAGE_STORE=${CORPUS_IMAGE_STORE:-/mnt/n/Personal/DiscUtils-Test-Fixtures/images} CORPUS_WORK_ROOT=${CORPUS_WORK_ROOT:-/opt/corpus/work-reiser3/build}
jobs=2; logs=.corpus-work/reiser3/logs
while getopts j:o: o; do case $o in j) jobs=$OPTARG ;; o) logs=$OPTARG ;; *) exit 2 ;; esac; done
shift $((OPTIND - 1))
mkdir -p "$logs" "$CORPUS_WORK_ROOT"
one() {
  s=$1; env=/opt/corpus/env-reiser3.tsv
  grep -qx "$s 5.10" "$2/readers.txt" && env=/opt/corpus/env-reiser3-5.10.tsv
  t=$(date +%s)
  CORPUS_ENV=$env bash tools/corpus/phase2/build-design.sh "reiser3-$s" >"$2/$s.txt" 2>&1
  rc=$?
  if [ $rc = 1 ] && grep -q '^build-design .*NOT CLEAN: lint-fixture reports problems$' "$2/$s.txt"; then   # a new readme has no purpose yet
    python3 "$3/make-designs.py" --readme "$s"
    python3 tools/corpus/common/lint-fixture.py "images/reiser3/reiser3-$s" >>"$2/$s.txt" 2>&1 && rc=0
  fi
  echo "$s: exit $rc, $(($(date +%s) - t)) s, $(stat -c %s "$CORPUS_IMAGE_STORE"/reiser3/"reiser3-$s"-img0.vhdx.zst 2>/dev/null) bytes packed; $([ $rc = 0 ] || tail -n 1 "$2/$s.txt" | cut -c1-600)"
}
export -f one
python3 "$here/make-designs.py" --readers >"$logs/readers.txt"
printf '%s\n' "$@" | xargs -P "$jobs" -I{} bash -c 'one "$1" "$2" "$3"' _ {} "$logs" "$here"
