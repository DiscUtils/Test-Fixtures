#!/bin/sh
# What the Linux programs say of whole volumes, kept as text: ntfsinfo, the mount of ntfs3 (read-only if the log is clean, else writable), ntfsrecover on an unclean one.
#   linux-readers.sh OUT_FOLDER IMAGE...      as root in WSL, on copies
set -eu
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../../.." && pwd); out=$1; shift; bin=${NTFS_READERS:-$(ls -d ${LAB:-/home/*/ntfs-lab}/readers/bin | head -1)}; mkdir -p "$out"
for i in "$@"; do
  n=$(basename "$i" .img); w=$(mktemp -d /var/tmp/ntfs-linux.XXXXXX); chmod 755 "$w"; cp "$i" "$w/v.img"; chmod 644 "$w/v.img"; cp "$w/v.img" "$w/r.img"; truncate -s %4096 "$w/v.img"
  if python3 -I "$here/rawntfs.py" "$i" | grep -q "^log.*NOT clean"; then mode=rw; else mode=ro; fi
  printf 'mkdir -p /tmp/m; mount -t tmpfs none /tmp/m; mkdir /tmp/m/v; mount -t ntfs3 -o %s,iocharset=utf8 /dev/vda /tmp/m/v; echo "mount %s: exit code $?"; dmesg | grep "ntfs3("; ls /tmp/m/v; umount /tmp/m/v 2>/dev/null; exit 0\n' $mode $mode > "$w/vm.sh"
  { echo "image $n sha256 $(sha256sum < "$i" | cut -d' ' -f1)"; echo "== ntfsinfo -m"; "$bin/ntfsinfo" -m -f "$i" 2>&1 | grep -E "Volume Version|Log|Restart|restart" || true
    echo "== ntfs3, kernel 7.3"; sh "$repo/.claude/skills/corpus-base-setup/scripts/vm/vm-run.sh" --kernel 7.3-ntfs --disk "$w/v.img" -- sh "$w/vm.sh" 2>&1 || true
    if [ $mode = rw ]; then echo "== ntfsrecover"; timeout 60 "$bin/ntfsrecover" "$w/r.img" 2>&1 | tail -5; fi; } < /dev/null > "$out/$n.linux.txt"
  rm -r "$w"; echo "$out/$n.linux.txt"
done
