#!/bin/sh
# Boot the build VM once and run try-builds.py in it over one or more job files (their format is in try-builds.py's header).
# Usage (as root in WSL): try-builds.sh OUT.jsonl JOBS.jsonl... | try-builds.sh --self-test
# Needs /opt/corpus (corpus-host-setup skill): the 7.3-all kernel, dosfstools 4.2 and 3.0.17, mtools 4.0.50. Changes nothing there;
# images live in the VM's memory and are gone when it ends. Runs at the lowest priority;
# two locks let two VMs run at a time, so a third call waits.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d /var/tmp/try-builds.XXXXXX)          # the VM has its own /tmp, so the shared files go here
trap 'rm -rf "$work"' EXIT
cp "$here/try-builds.py" "$work/"
if [ "${1:-}" = --self-test ]; then
  cmd="python3 $work/try-builds.py --self-test"; out=
else
  [ $# -ge 2 ] || { sed -n '2,7p' "$0"; exit 2; }
  out=$1; shift
  cat "$@" >"$work/jobs.jsonl"
  cmd="python3 $work/try-builds.py $work/jobs.jsonl /job/out.jsonl"
fi
rc=0
exec 9>/var/tmp/try-builds.lock
flock -n 9 || { exec 9>/var/tmp/try-builds.2.lock; flock 9; }
nice -n 19 /opt/corpus/vm/vm-run.sh --kernel 7.3-all --mem 8G --keep-job "$work/job" -- \
  sh -c "mount -o remount,size=7G /run && mknod /dev/loop-control c 10 237 && for i in 0 1 2 3; do mknod /dev/loop\$i b 7 \$i; done && $cmd" || rc=$?
[ -z "$out" ] || cp "$work/job/out.jsonl" "$out"
exit $rc
