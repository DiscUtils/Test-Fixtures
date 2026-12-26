#!/bin/sh
# Test old-vm.sh's job operations on the 2.6 kernels: each kernel runs one job with every operation on a UDF and on an XFS
# volume, and the pinned 7.3 kernel reads the volume back; then a failing operation, `shutdown` (XFS), `poweroff`, and on
# 2.6.12 a guest whose reset never arrives.
# Run as root in WSL. Usage: oldops.sh [<version>...]     (default: 2.6.12 2.6.20 2.6.37). One PASS or FAIL line per check.
set -u
here=$(cd "$(dirname "$0")" && pwd)
T=/opt/corpus/tools
W=$(mktemp -d /tmp/old-ops.XXXXXX)
RC=0
[ $# -gt 0 ] || set -- 2.6.12 2.6.20 2.6.37

pass() { echo "PASS linux-$V $FS: $*"; }
fail() { echo "FAIL linux-$V $FS: $*"; RC=1; }
volume() {
  rm -f "$W/a.img"
  case "$FS" in
    udf) truncate -s 16M "$W/a.img"; "$T/udftools-2.3/sbin/mkudffs" --blocksize=2048 --media-type=hd --udfrev=0x0201 "$W/a.img" >/dev/null ;;
    xfs) truncate -s 64M "$W/a.img"; "$T/xfsprogs-1.3.0/sbin/mkfs.xfs" -q -d unwritten=1 -n version=2 "$W/a.img" >/dev/null ;;
  esac
}
# job <operation>...: run them; rc is old-vm's exit code, the results and the log are in $W/out
job() {
  printf '%s\n' "$@" >"$W/job"; rm -rf "$W/out"
  sh "$here/../old-vm.sh" --kernel "$V-all" --job "$W/job" --out "$W/out" "$W/a.img" >"$W/stdout" 2>&1; rc=$?
}
errors() { awk -F'\t' '$4 != 0 { print $2 " " $3 ": " $4 " " $5 }' "$W/out/results.tsv" | head -5 | tr '\n' ';'; }
new() { timeout 150 /opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk "$W/a.img" -- sh -c "set -e; mkdir -p /run/m; $1" >"$W/new" 2>&1; }

# What 7.3 must find after the full job (XFS has the extended attributes too).
READ='cd /run/m; ls -A | grep -v "^lost+found$" | tr "\n" " "; echo
for p in f big new hard fifo chr; do stat -c "%n|%F|%a|%u:%g|%s|%h" $p; done
stat -c "d|%F|%a" d; stat -c "times|%X|%Y" f; readlink sym; stat -c "chr|%t:%T" chr
[ "$(stat -c %i f)" = "$(stat -c %i hard)" ] && echo same-inode
{ printf z; head -c 4095 /dev/zero; head -c 100 /dev/zero | tr "\0" a; head -c 10 /dev/zero | tr "\0" b; head -c 794 /dev/zero; } >/tmp/f
cmp f /tmp/f && echo f-content; [ "$(tr -d c <big | wc -c)" = 0 ] && echo big-content'
expected() {
  printf '%s\n' 'big chr d f fifo hard new sym ' 'f|regular file|600|1000:1000|5000|2' 'big|regular file|644|0:0|9000|1' \
    'new|regular empty file|644|0:0|0|1' 'hard|regular file|600|1000:1000|5000|2' 'fifo|fifo|644|0:0|0|1' \
    'chr|character special file|644|0:0|0|1' 'd|directory|755' 'times|200000|86400' 'f' 'chr|1:3' 'same-inode' 'f-content' 'big-content'
  [ "$FS" != xfs ] || printf '%s\n' 'user.a="xxxxx"'
}

for V in "$@"; do
  for FS in udf xfs; do
    volume
    set -- "mount @D1 /m $FS -" 'mkdir /m/d' 'mkdir /m/gone' 'rmdir /m/gone' 'create /m/f' 'write /m/f 4096 100 a' \
      'pwrite /m/f 0 z' 'append /m/f 10 b' 'truncate /m/f 5000' 'fill /m/big 9000 c' 'create /m/tmp' 'rm /m/tmp' 'create /m/old' \
      'rename /m/old /m/new' 'link /m/f /m/hard' 'symlink f /m/sym' 'mknod /m/fifo p' 'mknod /m/chr c 1 3' 'chmod /m/f 600' \
      'chown /m/f 1000 1000' 'utime /m/f 200000 86400' 'fsync /m/f' 'sync'
    case "$V" in 2.6.12) ;; *) set -- "$@" 'drop_caches' ;; esac
    [ "$FS" != xfs ] || set -- "$@" 'setxattr /m/f user.a 5 x' 'setxattr /m/f user.b 3 y' 'removexattr /m/f user.b'
    case "$V-$FS" in 2.6.37-xfs) set -- "$@" 'fallocate /m/pre 1 0 65536' 'rm /m/pre' ;; esac
    set -- "$@" 'remount /m ro' 'remount /m rw' 'stat /m/f' 'umount /m'
    job "$@"; n=$(wc -l <"$W/out/results.tsv")
    if [ $rc != 0 ] || [ "$n" != $# ]; then fail "job rc $rc, $n of $# results: $(errors)"
    else
      extra=""; [ "$FS" != xfs ] || extra='; getfattr -d f 2>/dev/null | grep ^user'
      new "mount -t $FS -o ro /dev/vda /run/m; $READ$extra"; r=$?
      grep -v '^vm-run:' "$W/new" >"$W/got"; expected >"$W/want"
      if [ $r = 0 ] && cmp -s "$W/got" "$W/want" && grep -q 'Linux version' "$W/out/kernel.log"; then
        pass "$# operations, read back on 7.3; kernel log $(wc -l <"$W/out/kernel.log") lines"
      else fail "7.3 reads something else (rc $r): $(diff "$W/want" "$W/got" | head -8 | tr '\n' ' ')"; fi
    fi

    volume; job "mount @D1 /m $FS -" 'rm /m/nothing' 'create /m/after'
    got=$(awk -F'\t' 'END { print NR " " $2 " " $4 }' "$W/out/results.tsv")
    if [ $rc = 1 ] && [ "$got" = "2 rm 2" ]; then pass "a failed operation stops the job: exit 1, errno 2"
    else fail "failed operation: rc $rc, last result $got"; fi

    volume; job "mount @D1 /m $FS -" 'create /m/kept' 'sync' 'poweroff' 'create /m/never'
    if [ $rc != 0 ] || [ "$(wc -l <"$W/out/results.tsv")" != 4 ]; then fail "poweroff: rc $rc: $(errors)"
    else
      new "mount -t $FS /dev/vda /run/m; ls /run/m/kept; umount /run/m"; r=$?
      state=""
      [ "$FS" != udf ] || state=$(python3 -I "$here/udfdump.py" "$W/a.img" 2048 | grep -m1 ' tag 9 ' | grep -o 'type [0-9]*')
      [ "$FS" != xfs ] || state=$(grep -q 'Starting recovery\|kept' "$W/new" && echo kept)
      if [ $r = 0 ] && { [ "$state" = "type 0" ] || [ "$state" = kept ]; }; then pass "poweroff leaves the volume mounted ($state)"
      else fail "poweroff: 7.3 rc $r, state '$state'"; fi
    fi

    # The net for a guest whose reset never arrives (reboot=b on 2.6.12 spins): the same job, ended by QEMU and by the net.
    if [ "$V" = 2.6.12 ]; then
      volume; cp "$W/a.img" "$W/base.img"
      for how in self net; do
        cp "$W/base.img" "$W/a.img"; append=""; [ $how = self ] || append=reboot=b
        t=$(date +%s)
        OLD_VM_APPEND=$append job "mount @D1 /m $FS -" 'mkdir /m/d' 'fill /m/d/f 300000 c' 'create /m/g' 'write /m/g 5000 100 a' \
          'link /m/g /m/hard' 'symlink g /m/sym'
        t=$(($(date +%s) - t)); ended=$(grep -c 'ended QEMU' "$W/stdout")
        new "mount -t $FS -o ro /dev/vda /run/m; cd /run/m; find . | sort | while read p; do stat -c '%n|%F|%a|%u:%g|%s|%h' \"\$p\"
          [ ! -f \"\$p\" ] || sha256sum \"\$p\"; [ ! -L \"\$p\" ] || readlink \"\$p\"; done"
        r=$?; grep -v '^vm-run:' "$W/new" >"$W/$how"
        echo "$rc $r $ended $((t < 60))" >"$W/$how.rc"
      done
      if [ "$(cat "$W/self.rc")" = "0 0 0 1" ] && [ "$(cat "$W/net.rc")" = "0 0 1 1" ] && cmp -s "$W/self" "$W/net"; then
        pass "a reset that never arrives: QEMU ended by the net, the same content ($(wc -l <"$W/net") lines)"
      else fail "net (rc, read, ended, fast): self $(cat "$W/self.rc"), net $(cat "$W/net.rc"): $(diff "$W/self" "$W/net" | head -4 | tr '\n' ' ')"; fi
    fi

    [ "$FS" = xfs ] || continue
    volume; job "mount @D1 /m xfs -" 'create /m/kept' 'shutdown /m' 'poweroff'
    log=$("$T/xfsprogs-7.3.0/sbin/xfs_logprint" -t "$W/a.img" 2>&1 | grep -m1 -E '<DIRTY>|<CLEAN>')
    if [ $rc = 0 ] && echo "$log" | grep -q DIRTY; then
      new "mount -t xfs /dev/vda /run/m; ls /run/m/kept"
      if grep -q kept "$W/new"; then pass "shutdown leaves a dirty log that 7.3 replays"; else fail "7.3 does not replay: $(tail -2 "$W/new" | tr '\n' ' ')"; fi
    else fail "shutdown: rc $rc, log '$log' $(errors)"; fi
  done
done
[ $RC = 0 ] && rm -rf "$W" || echo "work folder kept: $W"
exit $RC
