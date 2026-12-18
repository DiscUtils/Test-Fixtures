#!/bin/sh
# Install the build VM's runtime: vm-run.sh, init.sh and oldvm.sh from corpus-ext4's scripts/vm/ into /opt/corpus/vm/, with LF line
# ends and executable, and create /job in the WSL root (the VM mounts that root read-only, so the job share's mount point must exist).
# oldvm.sh is the initramfs route of the 2.x kernels and the arm64 64 KiB-page guest: oldinit.c is copied beside it and built
# static with musl (musl-tools) as oldinit; setup-arm64-kernel.sh builds oldinit-arm64 from the same copy.
# Rerunnable: the files are replaced each run. Run as root in WSL.
# Usage: install-vm.sh [<folder holding vm-run.sh, init.sh, oldvm.sh and oldinit.c>]
#   default: ../../corpus-ext4/scripts/vm beside this script (the repository's copy, e.g. under /mnt/n/...).
# Prints one line.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
FROM="${1:-$here/../../corpus-ext4/scripts/vm}"
TO=/opt/corpus/vm
for f in vm-run.sh init.sh oldvm.sh oldinit.c; do
  [ -f "$FROM/$f" ] || { echo "install-vm: $FROM/$f not found"; exit 1; }
done
mkdir -p "$TO"
for f in vm-run.sh init.sh oldvm.sh; do
  tr -d '\r' <"$FROM/$f" >"$TO/$f.new"
  chmod 755 "$TO/$f.new"
  mv "$TO/$f.new" "$TO/$f"
done
tr -d '\r' <"$FROM/oldinit.c" >"$TO/oldinit.c"
command -v musl-gcc >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -q musl-tools >/dev/null 2>&1
musl-gcc -static -O2 -Wall -o "$TO/oldinit" "$TO/oldinit.c"
mkdir -p /job
echo "install-vm: $TO/vm-run.sh, init.sh, oldvm.sh, oldinit installed; /job present"
