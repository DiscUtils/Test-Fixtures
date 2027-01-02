#!/bin/sh
# Build the two further kernels that the ReiserFS set needs, beside the others under /opt/corpus (new names only; no mount is made):
#   linux-5.10-reiserfs            x86, 4 KiB pages: the last release before the check that refuses folders of format 3.5 with short names (commit d24396c5290b, v5.11)
#   linux-6.12-arm64-64k-reiserfs  arm64, 64 KiB pages: blocks of 8192 bytes; attribute sums as arm64 computes them
# linux-6.12-reiserfs is built by build-kernel-6.12.sh. Needs the chroot older-debian-buster and the arm64 compiler (corpus-host-setup, corpus-base-setup step 8).
# Usage (root in WSL): setup-kernels.sh [x86|arm64]...     rerunnable: a finished kernel is kept. JOBS: 8.
set -eu
R=/opt/corpus; G="git -c safe.directory=* --git-dir=$R/src/linux.git"; J=${JOBS:-8}
export KBUILD_BUILD_TIMESTAMP="Thu Jan  1 00:00:00 UTC 2026" KBUILD_BUILD_USER=corpus KBUILD_BUILD_HOST=corpus KBUILD_BUILD_VERSION=1
want() { for o in "$@"; do grep -q "^CONFIG_$o=y" .config || { echo "CONFIG_$o is not set"; exit 1; }; done; }
fs_on="-e REISERFS_FS -d REISERFS_CHECK -e REISERFS_PROC_INFO -e REISERFS_FS_XATTR -e REISERFS_FS_POSIX_ACL -e REISERFS_FS_SECURITY"

x86() {
  O=$R/kernels/linux-5.10-reiserfs; T=$R/toolchains/older-debian-buster; S=$T/build/linux-5.10-reiserfs
  [ -f "$O/.built" ] && { echo "there: $O"; return; }
  [ -f "$S/Makefile" ] || { mkdir -p "$S"; $G archive v5.10 | tar -x -C "$S"; }
  cd "$S"; cp $R/kernels/linux-5.10-btrfs/config .config
  scripts/config -d LOCALVERSION_AUTO --set-str LOCALVERSION -reiserfs $fs_on
  chroot "$T" sh -c "cd /build/linux-5.10-reiserfs && make olddefconfig" >config.log 2>&1
  want REISERFS_FS REISERFS_FS_XATTR REISERFS_FS_POSIX_ACL 9P_FS VIRTIO_BLK
  chroot "$T" sh -c "cd /build/linux-5.10-reiserfs && nice -n 19 make -j$J bzImage" >build.log 2>&1 || { grep -E 'rror' build.log | head; exit 1; }
  mkdir -p "$O"; cp arch/x86/boot/bzImage vmlinux "$O/"; cp .config "$O/config"
  printf '%s\ndebian-buster gcc %s (Release sha256 %s)\n' "$($G rev-parse 'v5.10^{commit}')" "$(chroot "$T" gcc -dumpversion)" "$(sha256sum "$T/Release.pinned" | cut -c1-64)" >"$O/.built"
  echo "built $O"
}
arm64() {
  O=$R/kernels/linux-6.12-arm64-64k-reiserfs; S=$R/src/linux-6.12-arm64-64k-reiserfs
  [ -f "$O/.built" ] && { echo "there: $O"; return; }
  [ -f "$S/Makefile" ] || { mkdir -p "$S"; $G archive v6.12 | tar -x -C "$S"; }
  cd "$S"; cp $R/kernels/linux-7.3-arm64-64k/config .config
  M="make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-"
  scripts/config -d LOCALVERSION_AUTO --set-str LOCALVERSION -reiserfs $fs_on -e MAGIC_SYSRQ
  $M olddefconfig >config.log 2>&1
  want ARM64_64K_PAGES REISERFS_FS REISERFS_FS_XATTR REISERFS_FS_POSIX_ACL VIRTIO_BLK VIRTIO_MMIO DEVTMPFS SERIAL_AMBA_PL011_CONSOLE BLK_DEV_INITRD
  nice -n 19 $M -j"$J" Image >build.log 2>&1 || { grep -E 'rror' build.log | head; exit 1; }
  mkdir -p "$O"; cp arch/arm64/boot/Image "$O/Image"; cp .config "$O/config"
  printf 'arm64 CONFIG_ARM64_64K_PAGES reiserfs, %s\n' "$(aarch64-linux-gnu-gcc --version | head -1)" >"$O/.built"
  echo "built $O"
}
[ $# -gt 0 ] || set -- x86 arm64
for k in "$@"; do ( "$k" ); done
