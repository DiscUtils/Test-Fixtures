#!/bin/sh
# Ubuntu packages the all-filesystem kernel, the pinned tools and the smoke tests need. Rerunnable (apt). Run as root in WSL.
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
export DEBIAN_FRONTEND=noninteractive
step "apt: installing"
apt-get update -q >"$LOG/host-apt.log" 2>&1
# The pinned packages first (lib.sh PKG_PINS, UDF_PKG_PINS, ISO_PKG_PINS); --no-upgrade below keeps what is installed at its version.
apt-get install -y -q $PKG_PINS $UDF_PKG_PINS $ISO_PKG_PINS >>"$LOG/host-apt.log" 2>&1 || die "apt cannot install the pinned packages ($PKG_PINS $UDF_PKG_PINS $ISO_PKG_PINS), see $LOG/host-apt.log"
apt-get install -y -q --no-upgrade build-essential autoconf automake libtool libtool-bin pkg-config gettext autopoint bison flex bc git curl \
  xz-utils cpio dos2unix python3 qemu-system-x86 libelf-dev libssl-dev attr acl libattr1-dev libacl1-dev uuid-dev libblkid-dev \
  zlib1g-dev liblzo2-dev liblz4-dev liblzma-dev libzstd-dev libreadline-dev libedit-dev libncurses-dev libudev-dev libaio-dev \
  libbz2-dev libinih-dev liburcu-dev libicu-dev >>"$LOG/host-apt.log" 2>&1 || die "apt failed, see $LOG/host-apt.log"
step "apt: done"
