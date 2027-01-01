#!/bin/sh
# Smoke test, the done check of corpus-host-setup: per format, boot its kernel (lib.sh kernel_of) with scratch images and make, mount, write,
# unmount and check them with the pinned tools (smoke/<fs>.sh, run in the guest). One VM at a time. Run as root in WSL.
# Usage: smoke.sh [fat] [squashfs] [udf] [xfs] [lvm] [btrfs] [exfat] [iso9660] [ntfs]     (none: all). Prints one PASS or FAIL line per format; exit 0 when all pass.
set -u
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
[ $# -gt 0 ] || set -- fat squashfs udf xfs lvm btrfs exfat iso9660 ntfs
RC=0
for fs in "$@"; do
  # env-<fs>.tsv must be what this machine holds: the kernel's config, each tool at its pin, the libraries at theirs.
  if ! want=$(env_rows "$fs" 2>&1) || [ "$want" != "$(cat "$ROOT/env-$fs.tsv" 2>/dev/null)" ]; then
    echo "FAIL $fs: env-$fs.tsv does not match the machine (write-env.sh): $(echo "$want" | head -2 | tr '\n' ' ')"; RC=1; continue
  fi
  if [ "$fs" = ntfs ]; then   # host steps (mkntfs, ntfs-3g) before the guest's, so a script of its own
    sh "$here/smoke-ntfs.sh" || RC=1; continue
  fi
  W=$(mktemp -d /tmp/host-smoke.XXXXXX)
  case "$fs" in
    fat) sizes="2M 16M" ;;
    squashfs) sizes="" ;;
    udf) sizes="8M 4M" ;;
    xfs) sizes="300M 300M 64M 64M" ;;
    lvm) sizes="96M 96M 6G" ;;
    btrfs) sizes="256M" ;;
    exfat) sizes="32M 32M" ;;
    iso9660) sizes="" ;;
    *) die "unknown format $fs" ;;
  esac
  disks=""; i=0
  for s in $sizes; do i=$((i + 1)); truncate -s "$s" "$W/$i.img"; disks="$disks --disk $W/$i.img"; done
  if /opt/corpus/vm/vm-run.sh --kernel "$(kernel_of "$fs")" $disks -- sh -c "FS=$fs; $(cat "$here/smoke/common.sh" "$here/smoke/$fs.sh" | tr -d '\r')" >"$LOG/host-smoke-$fs.log" 2>&1 &&
     grep -q "^SMOKE-OK $fs:" "$LOG/host-smoke-$fs.log"; then
    grep -E "^(thin|cache)_check:" "$LOG/host-smoke-$fs.log"
    echo "PASS $(grep "^SMOKE-OK" "$LOG/host-smoke-$fs.log" | cut -c10-)"
  else
    echo "FAIL $fs: $(grep -v '^vm-run:' "$LOG/host-smoke-$fs.log" | tail -3 | tr '\n' ' ') (log $LOG/host-smoke-$fs.log)"; RC=1
  fi
  rm -rf "$W"
done
exit $RC
