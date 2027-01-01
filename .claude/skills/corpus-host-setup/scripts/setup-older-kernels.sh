#!/bin/sh
# Build the kernels of older.tsv (the `older:` driver routes of FAT, SquashFS, UDF, XFS, LVM2 and btrfs) into
# /opt/corpus/kernels/linux-<version>-all/ (bzImage, vmlinux, config, .built), or linux-<version>/ for a version with a suffix
# (5.10-btrfs: the same options and btrfs), beside the ext4 ones, which are never touched.
# Source: one bare repository, /opt/corpus/src/older/linux.git, each tag fetched alone and shallow from kernel.org, a worktree
# per version. Compiler: a Debian chroot of the kernel's era, /opt/corpus/toolchains/older-debian-<suite>, a copy of the ext4
# setup's chroot when it is there, else made by debootstrap from archive.debian.org as that setup does.
# Build fixes for a kernel: patches/linux-<version>.patch (git apply), and the sed fixes below; none touches fs/ or drivers/md/.
# Rerunnable: a kernel built from the table's commit is kept (--rebuild to redo). Run as root in WSL.
# Usage: setup-older-kernels.sh [--rebuild] [<version>...]     (no version: every kernel row of older.tsv)
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
REBUILD=""
[ "${1:-}" = "--rebuild" ] && { REBUILD=1; shift; }
[ $# -gt 0 ] || set -- $(older_table | awk -F'\t' '$1=="kernel"{print $3}')
UPSTREAM=https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git
MIRROR=http://archive.debian.org/debian
GIT=$OLDSRC/linux.git
JOBS=${JOBS:-4}
mkdir -p "$OLDSRC" "$ROOT/toolchains"
export KBUILD_BUILD_TIMESTAMP="Thu Jan  1 00:00:00 UTC 2026" KBUILD_BUILD_USER=corpus KBUILD_BUILD_HOST=corpus

# Built in. Kconfig drops an option a version does not have; NEED below states what each version must end up with.
options() {
  for o in 64BIT EXPERIMENTAL EMBEDDED EXPERT \
    EXT2_FS EXT3_FS EXT4_FS EXT4DEV_COMPAT \
    UDF_FS ISO9660_FS JOLIET \
    XFS_FS XFS_QUOTA XFS_POSIX_ACL XFS_SECURITY XFS_RT XFS_SUPPORT_V4 QUOTA QUOTACTL QFMT_V2 \
    FAT_FS MSDOS_FS VFAT_FS NLS NLS_CODEPAGE_437 NLS_CODEPAGE_850 NLS_CODEPAGE_852 NLS_CODEPAGE_866 NLS_CODEPAGE_874 \
    NLS_CODEPAGE_932 NLS_CODEPAGE_936 NLS_CODEPAGE_949 NLS_CODEPAGE_950 NLS_ISO8859_1 NLS_UTF8 NLS_ASCII \
    SQUASHFS SQUASHFS_XATTR SQUASHFS_ZLIB SQUASHFS_LZO SQUASHFS_XZ SQUASHFS_LZ4 \
    MD BLK_DEV_MD MD_RAID0 MD_RAID1 MD_RAID10 MD_RAID456 BLK_DEV_DM DM_SNAPSHOT DM_MIRROR DM_ZERO DM_RAID DM_BUFIO \
    DM_PERSISTENT_DATA DM_THIN_PROVISIONING DM_CACHE DM_CACHE_MQ DM_CACHE_SMQ DM_CACHE_CLEANER CRYPTO_CRC32C LIBCRC32C \
    BLK_DEV_LOOP BLK_DEV_INITRD TMPFS TMPFS_POSIX_ACL DEVTMPFS DEVTMPFS_MOUNT \
    NETWORK_FILESYSTEMS NET_9P NET_9P_VIRTIO 9P_FS VIRTIO_MENU VIRTUALIZATION VIRTIO VIRTIO_PCI VIRTIO_PCI_LEGACY VIRTIO_BLK \
    VIRTIO_RING VIRTIO_CONSOLE PARAVIRT PARAVIRT_GUEST HYPERVISOR_GUEST KVM_GUEST KVM_CLOCK \
    IDE BLK_DEV_IDE BLK_DEV_IDEDISK BLK_DEV_IDEPCI IDEPCI_SHARE_IRQ BLK_DEV_IDEDMA_PCI BLK_DEV_PIIX \
    SERIAL_8250 SERIAL_8250_CONSOLE MAGIC_SYSRQ DEBUG_INFO UNWINDER_FRAME_POINTER MODULES; do
    echo "CONFIG_$o=y"
  done
  case "$V" in *-btrfs) printf 'CONFIG_%s=y\n' BTRFS_FS BTRFS_FS_POSIX_ACL ;; esac
  for o in DEBUG_INFO_BTF RANDOMIZE_BASE MODULE_SIG SYSTEM_TRUSTED_KEYRING STACK_VALIDATION UNWINDER_ORC RETPOLINE WERROR \
    DRM SOUND USB_SUPPORT WLAN XFS_DEBUG; do
    echo "CONFIG_$o=n"
  done
}

atleast() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -1)" = "$2" ]; }   # atleast <version> <minimum>
need() {   # need <version>: the options a kernel of this version must have
  echo EXT2_FS UDF_FS XFS_FS VFAT_FS BLK_DEV_DM DM_SNAPSHOT BLK_DEV_LOOP
  atleast "$1" 2.6.25 || echo BLK_DEV_IDEDISK BLK_DEV_PIIX
  atleast "$1" 2.6.25 && echo VIRTIO_BLK VIRTIO_PCI DM_MIRROR
  atleast "$1" 2.6.37 && echo SQUASHFS
  atleast "$1" 3.10 && echo 9P_FS NET_9P_VIRTIO DM_THIN_PROVISIONING DM_CACHE DM_RAID MD_RAID456 EXT4_FS
  atleast "$1" 4.2 && echo DM_CACHE_SMQ
  case "$1" in *-btrfs) echo BTRFS_FS BTRFS_FS_POSIX_ACL ;; esac
  true
}

toolchain() {   # toolchain <suite>: sets TC and TOOL
  TC=$ROOT/toolchains/older-debian-$1
  if [ ! -f "$TC/Release.pinned" ]; then
    rm -rf "$TC"
    if [ -f "$ROOT/toolchains/debian-$1/Release.pinned" ]; then
      step "toolchain: copy of debian-$1 into $TC"
      nice -n 19 cp -a "$ROOT/toolchains/debian-$1" "$TC"
      rm -rf "$TC/build"
    else
      command -v debootstrap >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -q debootstrap >"$LOG/older-debootstrap.log" 2>&1
      step "toolchain: debootstrap $1 from $MIRROR into $TC"
      debootstrap --variant=buildd --no-check-gpg --arch=amd64 --include=bc,perl,flex,bison,libelf-dev,libssl-dev,cpio,xz-utils,kmod \
        "$1" "$TC" "$MIRROR" >"$LOG/older-tc-$1.log" 2>&1
      curl -fsSL -o "$TC/Release.pinned" "$MIRROR/dists/$1/Release"
    fi
  fi
  TOOL="debian-$1 gcc $(chroot "$TC" gcc -dumpversion) (Release sha256 $(sha256sum "$TC/Release.pinned" | cut -c1-64))"
}

build() {   # build <version>
  V=$1
  row=$(older_table | awk -F'\t' -v v="$V" '$1=="kernel" && $3==v')
  [ -n "$row" ] || { echo "no kernel row $V in older.tsv"; return 1; }
  TAG=$(echo "$row" | cut -f5); COMMIT=$(echo "$row" | cut -f6); SUITE=$(echo "$row" | cut -f7)
  OUT=$ROOT/kernels/$(kfolder "$V")
  if [ -z "$REBUILD" ] && [ -f "$OUT/bzImage" ] && [ "$(head -1 "$OUT/.built" 2>/dev/null)" = "$COMMIT" ]; then
    step "linux $V: already built in $OUT"; return 0
  fi
  [ -d "$GIT" ] || git init -q --bare "$GIT"
  git -C "$GIT" rev-parse -q --verify "refs/tags/$TAG" >/dev/null || git -C "$GIT" fetch -q --depth 1 "$UPSTREAM" "refs/tags/$TAG:refs/tags/$TAG"
  [ "$(git -C "$GIT" rev-parse "$TAG^{commit}")" = "$COMMIT" ] || { echo "linux $V: $TAG is not $COMMIT"; return 1; }
  WT=$OLDSRC/linux-$V
  [ -d "$WT" ] || git -C "$GIT" worktree add -q --detach "$WT" "$TAG"
  git -C "$WT" clean -fdxq; git -C "$WT" checkout -q -- .
  if [ -f "$here/patches/linux-$V.patch" ]; then
    tr -d '\r' <"$here/patches/linux-$V.patch" | git -C "$WT" apply - || return 1
  fi
  # 2.6 trees under GNU make 4: the top Makefile's mixed implicit and normal rules; the vDSO's linker emulation flags, which
  # GCC 4.6+ no longer passes through; static functions only inline asm calls.
  if grep -q '^config %config:' "$WT/Makefile"; then sed -i 's/^config %config:/%config:/; s|^/ %/:|%/:|' "$WT/Makefile"; fi
  if [ -f "$WT/arch/x86/vdso/Makefile" ] && ! atleast "$V" 3.0; then sed -i 's/-m elf_x86_64/-m64/g; s/-m elf_i386/-m32/g' "$WT/arch/x86/vdso/Makefile"; fi
  if ! atleast "$V" 3.0 && [ -f "$WT/kernel/mutex.c" ]; then sed -i 's/^static \(.*\)noinline/static __attribute__((used)) \1noinline/' "$WT/kernel/mutex.c"; fi
  # modpost's sumversion.c uses PATH_MAX without the header that glibc no longer pulls in by accident.
  if [ -f "$WT/scripts/mod/sumversion.c" ]; then sed -i '0,/^#include/s//#include <limits.h>\n#include/' "$WT/scripts/mod/sumversion.c"; fi
  # 2.6.12's bit operations name their word as output only ("=m"); GCC 4.9 then drops the store before them, and the kernel
  # stops in mm/page_alloc.c with the zone bits of every page lost.
  if ! atleast "$V" 2.6.20 && [ -f "$WT/include/asm-x86_64/bitops.h" ]; then sed -i 's/"=m" (ADDR)/"+m" (ADDR)/g' "$WT/include/asm-x86_64/bitops.h"; fi
  # A .size under a name that the file never defines, which newer binutils refuses (2.6.20).
  if [ -f "$WT/arch/x86_64/lib/copy_user.S" ] && grep -q 'ENTRY(copy_user_generic_string)' "$WT/arch/x86_64/lib/copy_user.S"; then
    sed -i 's/^END(copy_user_generic_c)/END(copy_user_generic_string)/' "$WT/arch/x86_64/lib/copy_user.S"
  fi
  # Perl 5.22+ refuses defined(@array) in kernel/timeconst.pl
  [ -f "$WT/kernel/timeconst.pl" ] && sed -i 's/defined(@\([A-Za-z_]*\))/@\1/g' "$WT/kernel/timeconst.pl"

  toolchain "$SUITE"
  B=/build/linux-$V
  mkdir -p "$TC$B"
  mountpoint -q "$TC$B" || mount --bind "$WT" "$TC$B"
  mountpoint -q "$TC/proc" || mount -t proc proc "$TC/proc"
  rc=0; kbuild "$V" || rc=$?
  umount "$TC$B" 2>/dev/null || true; umount "$TC/proc" 2>/dev/null || true
  return $rc
}

kbuild() {   # configure and build in the chroot; status 1 on failure (set -e does not reach into `||`)
  L=$LOG/older-k-$V
  step "linux $V: configure ($TOOL)"
  d=x86_64_defconfig; atleast "$1" 2.6.24 || d=defconfig   # x86_64 was an architecture of its own before 2.6.24
  chroot "$TC" sh -c "cd $B && make -s $d" >"$L-config.log" 2>&1 || { echo "linux $V: defconfig failed ($L-config.log)"; return 1; }
  # Each option once: 2.6.20's conf keeps the first line that names a symbol, not the last.
  options >"$WT/.options"
  sed 's/=.*//; s/.*/^(# )?&[ =]/' "$WT/.options" >"$WT/.options.re"
  grep -Ev -f "$WT/.options.re" "$WT/.config" >"$WT/.config.rest" || true
  cat "$WT/.config.rest" "$WT/.options" >"$WT/.config"
  # 3.10 kills a process that takes a signal under SMAP: it panics as soon as /init gets a SIGCHLD. nosmap, built into its
  # command line, avoids that (without CONFIG_X86_SMAP it still turns SMAP on and then cannot run /init at all).
  if atleast "$1" 3.10 && ! atleast "$1" 4.1; then
    sed -i '/CONFIG_CMDLINE/d' "$WT/.config"; printf 'CONFIG_CMDLINE_BOOL=y\nCONFIG_CMDLINE="nosmap"\n' >>"$WT/.config"
  fi
  chroot "$TC" sh -c "cd $B && yes '' | make oldconfig" >>"$L-config.log" 2>&1 || { echo "linux $V: oldconfig failed ($L-config.log)"; return 1; }
  missing=""
  for o in $(need "$V"); do grep -q "^CONFIG_$o=y\$" "$WT/.config" || missing="$missing $o"; done
  [ -z "$missing" ] || { echo "linux $V: options not set:$missing"; return 1; }
  step "linux $V: build bzImage"
  chroot "$TC" sh -c "cd $B && nice -n 19 make -j$JOBS bzImage" >"$L-build.log" 2>&1 ||
    { grep -E -B3 -A3 "[Ee]rror[: ]|undefined reference" "$L-build.log" | head -30; echo "linux $V: build failed ($L-build.log)"; return 1; }
  mkdir -p "$OUT"
  cp "$WT/$(atleast "$1" 2.6.24 && echo arch/x86 || echo arch/x86_64)/boot/bzImage" "$OUT/bzImage" && cp "$WT/.config" "$OUT/config" && cp "$WT/vmlinux" "$OUT/vmlinux" || return 1
  printf '%s\n%s\n' "$COMMIT" "$TOOL" >"$OUT/.built"
  step "linux $V: $OUT/bzImage ($(stat -c %s "$OUT/bzImage") bytes, config $(sha256sum "$OUT/config" | cut -c1-16))"
}

FAIL=""
for v in "$@"; do build "$v" || FAIL="$FAIL $v"; done
[ -z "$FAIL" ] || die "failed:$FAIL"
