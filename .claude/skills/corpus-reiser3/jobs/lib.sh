# The functions of the job scripts beside this file: a ReiserFS volume that an older or foreign Linux writes in a throwaway machine.
#   bash JOB.sh        (WSL, root, repository root): writes $W/<name of the job>.img, a second disk as <name>-log.img, and its log <name>.log
# The image is then imported by the design with "closed" that names the job (scripts/closed.py).
set -eu
W=/opt/corpus/work-reiser3/closed
S=.claude/skills/corpus-reiser3/scripts
B=/opt/corpus/tools/reiserfsprogs-3.6.27/sbin
mkdir -p $W
N=$(basename "$0" .sh)
IMG=$W/$N.img
exec >$W/$N.log 2>&1
trap 'rc=$?; [ $rc = 0 ] || { tail -n 3 $W/$N.log | cut -c1-300 >/dev/tty 2>/dev/null || true; }' EXIT
# mk SIZE [OPTION...]: a new volume
mk() { rm -f $IMG; truncate -s "$1" $IMG; shift; echo "mkreiserfs $*"; $B/mkreiserfs -f -f -q "$@" $IMG </dev/null; }
# machine KERNEL [DISK...]: the job on standard input, in that kernel, on the volume; `@` in it is the folder of the case that the last `case` line names
machine() {
  k=$1; shift
  awk '$1 == "case" { c = "/m/cases/" $2; print "mkdir " c; next } { gsub(/ @\//, " " c "/"); gsub(/ @ /, " " c " "); print }' >$W/$N.job
  cat $W/$N.job
  bash $S/machines/run-machine.sh "$k" $W/$N.job $IMG "$@"
}
# linux612 COMMANDS: in the machine of Linux 6.12, the volume is /dev/vda
linux612() { printf '%s\n' "$1" >$W/$N.cmd; shift; cat $W/$N.cmd; timeout 100 /opt/corpus/vm/vm-run.sh --kernel 6.12-reiserfs --disk $IMG "$@" -- /bin/bash -eu $W/$N.cmd; }
edit() { python3 $S/reiserfsedit.py $IMG -- "$@"; }
