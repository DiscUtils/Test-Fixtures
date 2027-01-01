# Guest job (run by ../smoke.sh): exFAT written by exfatprogs' mkfs.exfat on /dev/vda and relan's on /dev/vdb, filled by the
# kernel's driver, checked by both checkers.
P=$(tool exfatprogs); R=$(tool exfat)
uname -r
ver exfatprogs $P/sbin/mkfs.exfat -V
ver exfat $R/sbin/mkfs.exfat -V
printf 'hello\n' >/tmp/hello
for s in "$P /dev/vda" "$R /dev/vdb"; do
  set -- $s
  $1/sbin/mkfs.exfat $2 >/dev/null
  mount -t exfat $2 /run/m
  cp /tmp/hello "/run/m/A file.txt"; mkdir /run/m/dir
  umount /run/m
  mount -t exfat -o ro $2 /run/m
  cmp /tmp/hello "/run/m/A file.txt"
  umount /run/m
  $P/sbin/fsck.exfat -n $2 >/tmp/check 2>&1 || { cat /tmp/check; exit 1; }
  $R/sbin/fsck.exfat $2 >/tmp/check 2>&1 || { cat /tmp/check; exit 1; }
done
echo "SMOKE-OK exfat: mkfs.exfat of exfatprogs and of relan, written by the kernel, both checkers clean"
