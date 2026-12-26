#!/bin/sh
# The all-filesystem kernel: Linux 7.3 with every driver the FAT, SquashFS, UDF, XFS, LVM2 (and ext4) catalogs need built in,
# into /opt/corpus/kernels/linux-7.3-all/ (bzImage, vmlinux, config), from its own copy of the kernel.org tarball. vm-run.sh
# boots it with --kernel 7.3-all. The ext4 kernel, its download folder and /opt/corpus/env.tsv are not touched. Rerunnable: a
# built kernel with the same .config is kept (--rebuild to compile it again). One whose .config differs from what this script
# configures (a changed option list or compiler) is refused: fixtures name it by its config hash. --replace overwrites it.
# Run as root in WSL. Usage: setup-kernel.sh [--rebuild] [--replace]
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
REBUILD=""; REPLACE=""
for a in "$@"; do
  case "$a" in
    --rebuild) REBUILD=1 ;;
    --replace) REPLACE=1 ;;
    *) die "usage: setup-kernel.sh [--rebuild] [--replace]" ;;
  esac
done
SRC=$SRCDIR/linux-$KNAME
TAR=$DL/linux-$KVER/linux-$KVER.tar.xz            # corpus-base-setup's, read when it is there; never written here
[ -f "$TAR" ] || TAR=$DL/host-linux-$KVER/linux-$KVER.tar.xz
export KBUILD_BUILD_TIMESTAMP="Thu Jan  1 00:00:00 UTC 2026" KBUILD_BUILD_USER=corpus KBUILD_BUILD_HOST=corpus KBUILD_BUILD_VERSION=1

# Built in (=y). An option whose dependency is missing is dropped silently by Kconfig, so every one is checked in .config.
# Base and ext4 (as the ext4 kernel, corpus-base-setup setup-vm-kernel.sh; ext3 volumes mount with EXT4_FS)
WANT="64BIT TRANSPARENT_HUGEPAGE EXT4_FS EXT4_FS_POSIX_ACL EXT4_FS_SECURITY JBD2 FS_ENCRYPTION FS_VERITY QUOTA QFMT_V2 QUOTACTL
 UNICODE NET_9P NET_9P_VIRTIO 9P_FS 9P_FS_POSIX_ACL 9P_FS_SECURITY VIRTIO VIRTIO_PCI VIRTIO_BLK BLK_DEV_LOOP MD BLK_DEV_DM
 DM_LOG_WRITES DM_FLAKEY DM_SNAPSHOT TMPFS TMPFS_POSIX_ACL TMPFS_XATTR OVERLAY_FS DEVTMPFS DEVTMPFS_MOUNT DEBUG_INFO_DWARF5
 GDB_SCRIPTS EXT2_FS DEBUG_FS"
# FAT: both personalities and every NLS table (the FAT rules name 437, 850, 852, 866, 874, 932, 936, 949, 950, iso8859-1,
# utf8 and ascii; UDF's iocharset= uses the same tables)
NLS="437 737 775 850 852 855 857 860 861 862 863 864 865 866 869 874 932 936 949 950 1250 1251"
ISO="1 2 3 4 5 6 7 8 9 13 14 15"
WANT="$WANT FAT_FS MSDOS_FS VFAT_FS NLS NLS_ASCII NLS_UTF8 NLS_KOI8_R NLS_KOI8_U"
for n in $NLS; do WANT="$WANT NLS_CODEPAGE_$n"; done
for n in $ISO; do WANT="$WANT NLS_ISO8859_$n"; done
# SquashFS: every compressor the kernel has (it has none for lzma, compressor id 2), xattrs, the XZ BCJ decoders
WANT="$WANT SQUASHFS SQUASHFS_FILE_CACHE SQUASHFS_XATTR SQUASHFS_ZLIB SQUASHFS_LZ4 SQUASHFS_LZO SQUASHFS_XZ SQUASHFS_ZSTD
 XZ_DEC XZ_DEC_X86 XZ_DEC_POWERPC XZ_DEC_ARM XZ_DEC_ARMTHUMB XZ_DEC_ARM64 XZ_DEC_SPARC XZ_DEC_RISCV"
# UDF, and ISO 9660 for bridge images
WANT="$WANT UDF_FS ISO9660_FS JOLIET ZISOFS"
# XFS: v4, ASCII-CI, quota, realtime (zoned too), ACLs, online scrub and repair; XFS_DEBUG stays off
WANT="$WANT XFS_FS XFS_SUPPORT_V4 XFS_SUPPORT_ASCII_CI XFS_QUOTA XFS_RT XFS_POSIX_ACL XFS_ONLINE_SCRUB XFS_ONLINE_REPAIR
 XFS_ONLINE_SCRUB_STATS BLK_DEV_ZONED"
# LVM2: device-mapper targets (linear, stripe and error are part of BLK_DEV_DM) and the MD RAID levels
WANT="$WANT BLK_DEV_MD MD_BITMAP MD_BITMAP_FILE MD_LLBITMAP MD_RAID0 MD_RAID1 MD_RAID10 MD_RAID456 DM_BUFIO DM_BIO_PRISON
 DM_PERSISTENT_DATA DM_THIN_PROVISIONING DM_CACHE DM_CACHE_SMQ DM_WRITECACHE DM_MIRROR DM_RAID DM_INTEGRITY DM_VDO DM_ZERO
 BLK_DEV_INTEGRITY CRYPTO_CRC32C CRYPTO_CRC32 CRYPTO_SHA1 CRYPTO_SHA256 CRYPTO_SHA512 CRYPTO_HMAC CRYPTO_XXHASH"
# Zoned block devices held by the guest (XFS zoned cases need sequential zones): null_blk (memory-backed, zone capacity below
# zone size, read-only and offline zones) through configfs, and the zoned loop device (zones kept as files)
WANT="$WANT CONFIGFS_FS BLK_DEV_NULL_BLK BLK_DEV_ZONED_LOOP"
# Choices and values that change what a mount does without any mount option
WANT="$WANT SQUASHFS_DECOMP_SINGLE SQUASHFS_COMPILE_DECOMP_SINGLE"
VALUES='FAT_DEFAULT_CODEPAGE=437
FAT_DEFAULT_IOCHARSET="iso8859-1"
NLS_DEFAULT="utf8"
SQUASHFS_FRAGMENT_CACHE_SIZE=3'
UNWANT="FAT_DEFAULT_UTF8 SQUASHFS_FILE_DIRECT SQUASHFS_CHOICE_DECOMP_BY_MOUNT SQUASHFS_DECOMP_MULTI SQUASHFS_DECOMP_MULTI_PERCPU DEBUG_INFO_BTF RANDOMIZE_BASE XFS_DEBUG"

check_config() {   # check_config <config file>: print every option that is not as wanted; status 1 if any
  bad=""
  for o in $WANT; do
    grep -q "^CONFIG_$o=y\$" "$1" || bad="$bad $o"
  done
  for o in $UNWANT; do grep -q "^CONFIG_$o=y\$" "$1" && bad="$bad !$o"; done
  grep -q '=m$' "$1" && bad="$bad modules(=m)"
  for v in $VALUES; do grep -qxF "CONFIG_$v" "$1" || bad="$bad $v"; done
  [ -z "$bad" ] && return 0
  echo "config options not as wanted:$bad"; return 1
}

if [ ! -f "$TAR" ]; then
  step "download linux-$KVER.tar.xz"
  mkdir -p "${TAR%/*}"
  curl -fsSL -o "$TAR.part" "https://cdn.kernel.org/pub/linux/kernel/v${KVER%%.*}.x/linux-$KVER.tar.xz"
  mv "$TAR.part" "$TAR"
fi
[ "$(sha256sum "$TAR" | cut -d' ' -f1)" = "$KSHA" ] || die "sha256 mismatch: $TAR"
step "sha256 ok"
if [ ! -f "$SRC/Makefile" ]; then
  step "unpack into $SRC"
  rm -rf "$SRC.tmp"; mkdir -p "$SRC.tmp"
  nice -n 19 tar -xJf "$TAR" -C "$SRC.tmp"
  mv "$SRC.tmp/linux-$KVER" "$SRC"; rmdir "$SRC.tmp"
fi
cd "$SRC"
step "configure"
make -s x86_64_defconfig >"$LOG/host-kernel-config.log" 2>&1
make -s kvm_guest.config >>"$LOG/host-kernel-config.log" 2>&1
for o in $WANT; do scripts/config -e "$o"; done
for o in $UNWANT; do scripts/config -d "$o"; done
for v in $VALUES; do
  case "${v#*=}" in
    \"*) x=${v#*=\"}; scripts/config --set-str "${v%%=*}" "${x%\"}" ;;
    *) scripts/config --set-val "${v%%=*}" "${v#*=}" ;;
  esac
done
make -s olddefconfig >>"$LOG/host-kernel-config.log" 2>&1
# Module support stays on with no option left =m: with MODULES off this kernel boots with W+X pages in the module area and a
# warning in dmesg.
make -s mod2yesconfig >>"$LOG/host-kernel-config.log" 2>&1
check_config .config || die "kernel not built"
if [ -f "$KDIR/config" ]; then
  if cmp -s .config "$KDIR/config"; then
    if [ -z "$REBUILD" ] && [ -f "$KDIR/bzImage" ] && [ -f "$KDIR/vmlinux" ]; then
      step "kernel $KNAME already built in $KDIR (config $(config_sha))"; exit 0
    fi
  elif [ -z "$REPLACE" ]; then
    die "$KDIR was built with another config (diff $KDIR/config $SRC/.config): nothing changed; --replace to overwrite it"
  fi
fi
step "build bzImage"
nice -n 19 make -j4 bzImage >"$LOG/host-kernel-build.log" 2>&1 || die "build failed, see $LOG/host-kernel-build.log"
mkdir -p "$KDIR"
cp arch/x86/boot/bzImage "$KDIR/bzImage"; cp .config "$KDIR/config"; cp vmlinux "$KDIR/vmlinux"
step "done: $KDIR/bzImage ($(stat -c %s "$KDIR/bzImage") bytes, config $(config_sha))"
