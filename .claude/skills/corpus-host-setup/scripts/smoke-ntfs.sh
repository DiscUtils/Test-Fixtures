#!/bin/sh
# NTFS smoke test (run by smoke.sh ntfs, or alone). As root in WSL, /dev/fuse present, tools and env-ntfs.tsv in place.
# A 16 MiB volume by mkntfs (-T: times 0, so the serial number is the same in every run; mkntfs sets no UUID that can be chosen),
# a file written through ntfs-3g (fusemount.py, content.py), listed by ntfsls, fls (The Sleuth Kit) and fsntfsinfo, then read by
# ntfs3 in the build VM (kernel 7.3-ntfs). Prints one PASS or FAIL line; exit 0 on PASS.
set -u
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
common=$(cd "$here/../../../../tools/corpus/common" && pwd) || die "FAIL ntfs: no tools/corpus/common"
LG=$LOG/host-smoke-ntfs.log
W=$(mktemp -d /tmp/host-smoke.XXXXXX); IMG=$W/1.img
N=$(prefix ntfs-3g); K=$(prefix sleuthkit); F=$(prefix libfsntfs)
run() {
  set -e
  "$N/sbin/mkntfs" -V 2>&1 | grep . | head -1; "$K/bin/fls" -V; "$F/bin/fsntfsinfo" -V 2>&1 | head -1
  truncate -s 16M "$IMG"
  "$N/sbin/mkntfs" -F -f -T -q -c 4096 -s 512 -p 0 -H 0 -S 0 -L corpus "$IMG"
  python3 -I "$common/fusemount.py" "$N/bin/ntfs-3g" -o streams_interface=windows,special_files=wsl,compression,acl "$IMG" -- \
    python3 "$common/content.py" write @MNT/smoke.txt --seed smoke --identity /smoke.txt --size 5000
  "$N/bin/ntfsls" -f "$IMG" | grep -x smoke.txt
  "$K/bin/fls" -f ntfs "$IMG" | grep -w smoke.txt
  "$F/bin/fsntfsinfo" -H "$IMG" | grep -F 'smoke.txt'
  before=$(sha256sum "$IMG" | cut -d' ' -f1)
  /opt/corpus/vm/vm-run.sh --kernel "$(kernel_of ntfs)" --disk "$IMG" -- sh -c '
    set -e; uname -r; mkdir -p /tmp/m; mount -t tmpfs none /tmp/m; mkdir /tmp/m/v
    mount -t ntfs3 -o ro /dev/vda /tmp/m/v; ls /tmp/m/v; sha256sum /tmp/m/v/smoke.txt; umount /tmp/m/v; echo GUEST-OK'
  [ "$(sha256sum "$IMG" | cut -d' ' -f1)" = "$before" ]
}
( run ) >"$LG" 2>&1
rc=$?
if [ $rc = 0 ] && want=$(python3 -I -c 'import sys,hashlib; sys.path.insert(0,sys.argv[1]); import content; print(hashlib.sha256(content.stream("smoke","/smoke.txt",0,5000)).hexdigest())' "$common") &&
   grep -q "^$want  /tmp/m/v/smoke.txt" "$LG" && grep -q '^GUEST-OK' "$LG"; then
  echo "PASS ntfs: mkntfs, written by ntfs-3g, listed by ntfsls, fls and fsntfsinfo, read by ntfs3"; rm -rf "$W"; exit 0
fi
echo "FAIL ntfs: $(tail -3 "$LG" | tr '\n' ' ') (log $LG)"; rm -rf "$W"; exit 1
