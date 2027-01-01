# Sourced by the corpus-host-setup scripts. Everything they add lives under /opt/corpus beside what corpus-base-setup made.
ROOT=/opt/corpus
SRCDIR=$ROOT/src
TOOLSDIR=$ROOT/tools
LOG=$ROOT/logs
DL=$ROOT/downloads
KVER=7.3
KNAME=7.3-all
KDIR=$ROOT/kernels/linux-$KNAME
# btrfs, exFAT and ISO 9660 take the kernel of corpus-base-setup step 4 (--btrfs); partition tables that of setup-mac-kernel.sh,
# NTFS the kernel with ntfs3 (corpus-ntfs/machines/host/build-ntfs3-kernel.sh).
kernel_of() { case "$1" in btrfs|exfat|iso9660) echo "$KVER-btrfs" ;; partitions) echo "$KVER-mac" ;; ntfs) echo "$KVER-ntfs" ;; *) echo "$KNAME" ;; esac; }
KSHA=87363c24f10e06321eb362765521094e94471f6bff8bce2d6b3e40f39f004953
mkdir -p "$LOG" "$SRCDIR" "$TOOLSDIR" "$DL"
. "${here:?}/older-lib.sh"
step() { echo "$(date +%H:%M:%S) $*"; }
die() { echo "$*" >&2; exit 1; }

# The pinned tools: the tags and commits of each catalog's sources.json (mtools and libisoburn: the release tarball and its SHA-256).
XORRISO_SHA=b1455ecafbf0692ddafe1d71002a96f2ce2d77f4deae602678261ce033f97bc8
MTOOLS_SHA=7f078accae7551c6b3a316ccd8296357329f7bbbc09583dcd1a2bbaeb081a7a4
# pin <name>: sets V (version), TAG, COMMIT, URL
pin() {
  case "$1" in
    dosfstools) V=4.2; TAG=v4.2; COMMIT=697f7692c951173c1b732901e13f72bd3182d575; URL=https://github.com/dosfstools/dosfstools ;;
    mtools) V=4.0.50; TAG=; COMMIT=; URL=https://ftp.gnu.org/gnu/mtools/mtools-4.0.50.tar.gz ;;
    squashfs-tools) V=4.7.5; TAG=4.7.5; COMMIT=708c59ae80853b0845017c33b42e56061cc546cd; URL=https://github.com/plougher/squashfs-tools.git ;;
    squashfs-tools-ng) V=1.3.2; TAG=v1.3.2; COMMIT=667faf69cc35215e33e747b4bffdcba3643c2629; URL=https://github.com/AgentD/squashfs-tools-ng.git ;;
    udftools) V=2.3; TAG=2.3; COMMIT=a9bbe6a80fe208304770035e99149f2131bc7571; URL=https://github.com/pali/udftools ;;
    xfsprogs) V=7.3.0; TAG=v7.3.0; COMMIT=e02d0a8efd81d454481641c9bd5680b5febb1261; URL=https://git.kernel.org/pub/scm/fs/xfs/xfsprogs-dev.git ;;
    lvm2) V=2.03.44; TAG=v2_03_44; COMMIT=78606201edbdb0d1a47d622dd4a58fd52aaae4a1; URL=https://gitlab.com/lvmteam/lvm2 ;;
    thin-provisioning-tools) V=1.3.5; TAG=v1.3.5; COMMIT=32d994b7be9a86749100d8c88267b97b1104a3f5; URL=https://github.com/jthornber/thin-provisioning-tools ;;
    btrfs-progs) V=7.3; TAG=v7.3; COMMIT=afdc3a65e33f4d42f768ad50dca20c32e5ee1496; URL=https://git.kernel.org/pub/scm/linux/kernel/git/kdave/btrfs-progs.git ;;
    exfatprogs) V=1.4.5; TAG=1.4.5; COMMIT=e48d5ef75e88f09c3d287dc387bed0ad69a43290; URL=https://github.com/exfatprogs/exfatprogs ;;
    exfat) V=1.4.0; TAG=v1.4.0; COMMIT=0372fdeab2b878736fa20c9c510a0766a7996cdc; URL=https://github.com/relan/exfat ;;
    libisoburn) V=1.5.8.pl02; TAG=; COMMIT=; URL=https://ftp.gnu.org/gnu/xorriso/xorriso-1.5.8.pl02.tar.gz ;;
    schilytools) V=2024-03-21; TAG=2024-03-21; COMMIT=e835e64f0d84a614b3c8d619ac646060ea6922a5; URL=https://codeberg.org/schilytools/schilytools.git ;;
    libarchive) V=3.8.12; TAG=v3.8.12; COMMIT=68acf70c1fb6e490e45bbd0c29590945c29a069d; URL=https://github.com/libarchive/libarchive.git ;;
    vdo) V=8.3.2.1; TAG=8.3.2.1; COMMIT=53a0f58da4e02e4fc5efc28ee711d4bb325da1d8; URL=https://github.com/dm-vdo/vdo ;;
    util-linux) V=2.42.4; TAG=v2.42.4; COMMIT=d76cbf8f13e65ff657344f7f6a90042cf755ba59; URL=https://git.kernel.org/pub/scm/utils/util-linux/util-linux.git ;;
    gptfdisk) V=1.0.10; TAG=; COMMIT=; URL=https://sourceforge.net/projects/gptfdisk/files/gptfdisk/1.0.10/gptfdisk-1.0.10.tar.gz ;;
    parted) V=3.8; TAG=v3.8; COMMIT=5f600791b40a48c51aeb6db0432e67a29e8e7951; URL=https://ftp.gnu.org/gnu/parted/parted-3.8.tar.xz ;;
    pdisk) V=10; TAG=pdisk-10; COMMIT=01f7971998bcc1556e64905931569b19d5514ecb; URL=https://github.com/apple-oss-distributions/pdisk ;;
    grub-common) V=2.12-1ubuntu7.3; TAG=; COMMIT=; URL=apt ;;   # Ubuntu's packages, unpacked beside the others and not installed: readers
    ntfs-3g) V=2026.12.17; TAG=2026.12.17; COMMIT=54f904ce9ac2abcbc357bc67cebc9eb521f34279; URL=https://github.com/tuxera/ntfs-3g ;;
    sleuthkit) V=4.15.0; TAG=; COMMIT=; URL=https://github.com/sleuthkit/sleuthkit/releases/download/sleuthkit-4.15.0/sleuthkit-4.15.0.tar.gz ;;
    libfsntfs) V=20260827; TAG=; COMMIT=; URL=https://github.com/libyal/libfsntfs/releases/download/20260827/libfsntfs-experimental-20260827.tar.gz ;;
    7zip) V=23.01+dfsg-11; TAG=; COMMIT=; URL=apt ;;
    *) die "unknown tool $1" ;;
  esac
}
prefix() { ( pin "$1"; echo "$TOOLSDIR/$1-$V" ); }

# What a tool was built from, as recorded in <prefix>/.built and its env row.
tar_sha() {
  case "$1" in
    mtools) echo "$MTOOLS_SHA" ;;
    libisoburn) echo "$XORRISO_SHA" ;;
    sleuthkit) echo 3a8c1e7d18a9b81f3e5e8aa78313974aceaafc6e051d636bc92cd7168286eca9 ;;
    libfsntfs) echo 72f46ed374c5e61bf24bf840eed10869f593a0d1d9123d07212d0eb336a6eed7 ;;
    gptfdisk) echo 2abed61bc6d2b9ec498973c0440b8b804b7a72d7144069b5a9209b2ad693a282 ;;
    grub-common) echo 464e7c3a9f261b2120a6755fbf753384669c666a5cc7cd571cf836d6da88373f ;;
    7zip) echo 0f79450d81e64326a862a8645ae1613890e486115101e51e41ca07d929388d87 ;;
  esac
}
ident() { ( pin "$1"; echo "${COMMIT:-sha256:$(tar_sha "$1")}" ); }

# Ubuntu libraries the image writers link dynamically, so that their versions shape the image bytes (mksquashfs, gensquashfs):
# recorded in env-squashfs.tsv like env.tsv's quota row, and checked against these pins.
PKG_PINS="zlib1g=1:1.3.dfsg-3.1ubuntu2.3 liblzma5=5.6.1+really5.4.5-1ubuntu0.4 libzstd1=1.5.5+dfsg2-2ubuntu0.1
 liblz4-1=1.9.4-1build1.1 liblzo2-2=2.10-2build4"
PKG_LIBDIR=/usr/lib/x86_64-linux-gnu
# Ubuntu programs that write images themselves: genisoimage, the UDF 1.02 bridge (recorded in env-udf.tsv with their folder).
UDF_PKG_PINS="genisoimage=9:1.1.11-3.5"
# ISO 9660 writers from Ubuntu: genisoimage, and NetBSD's makefs (recorded in env-iso9660.tsv with their folder).
ISO_PKG_PINS="genisoimage=9:1.1.11-3.5 makefs=20190105-3"

tools_of() {   # tools_of <fs>: the tools of a format
  case "$1" in
    fat) echo "dosfstools mtools" ;;
    squashfs) echo "squashfs-tools squashfs-tools-ng" ;;
    udf) echo udftools ;;
    xfs) echo xfsprogs ;;
    lvm) echo "lvm2 thin-provisioning-tools vdo" ;;
    btrfs) echo btrfs-progs ;;
    exfat) echo "exfatprogs exfat" ;;
    iso9660) echo "libisoburn schilytools libarchive" ;;
    ntfs) echo "ntfs-3g sleuthkit libfsntfs" ;;
    partitions) echo "util-linux gptfdisk parted pdisk grub-common 7zip" ;;   # corpus-partitions/scripts/install-tools.sh puts them in place
    *) die "unknown format $1" ;;
  esac
}

config_sha() { sha256sum "$ROOT/kernels/linux-$(kernel_of "${1:-}")/config" | cut -d' ' -f1; }

# The arm64 guest with 64 KiB pages and btrfs (setup-arm64-btrfs-kernel.sh), a reader only: a row when it is built.
ARM64_BTRFS=$KVER-arm64-64k-btrfs
arm64_row() {
  d=$ROOT/kernels/linux-$ARM64_BTRFS
  [ -f "$d/Image" ] || return 0
  printf 'linux@%s\t%s\t%s\t%s\t%s\n' "$ARM64_BTRFS" "$ARM64_BTRFS" "$KSHA" "$d" "$(cat "$d/.built")"
}

# env_rows <fs>: the rows env-<fs>.tsv must hold on this machine; fails when the kernel or a tool is missing or is not the
# pin, or a library is not at its pinned version.
env_rows() {
  k=$(kernel_of "$1"); kd=$ROOT/kernels/linux-$k
  [ -f "$kd/bzImage" ] && [ -f "$kd/config" ] || { echo "no kernel $kd (setup-kernel.sh; 7.3-btrfs: corpus-base-setup; 7.3-ntfs: build-ntfs3-kernel.sh)" >&2; return 1; }
  printf 'linux\t%s\t%s\t%s\tconfig:%s\n' "$k" "$KSHA" "$kd" "$(config_sha "$1")"
  for t in $(tools_of "$1"); do
    pin "$t"; p=$TOOLSDIR/$t-$V
    [ "$(cat "$p/.built" 2>/dev/null)" = "$(ident "$t")" ] || { echo "$t $V is not installed from its pin in $p (setup-tools.sh)" >&2; return 1; }
    printf '%s\t%s\t%s\t%s\n' "$t" "$V" "$p" "$(ident "$t")"
  done
  case "$1" in
    squashfs|btrfs) pins=$PKG_PINS; at=$PKG_LIBDIR ;;
    udf) pins=$UDF_PKG_PINS; at="/usr/bin\tubuntu-noble" ;;
    iso9660) pins=$ISO_PKG_PINS; at="ISO" ;;
    *) pins= ;;
  esac
  for kv in $pins; do
    have=$(dpkg-query -W -f '${Version}' "${kv%%=*}")
    [ "$have" = "${kv#*=}" ] || { echo "${kv%%=*} is $have, pinned ${kv#*=} (lib.sh)" >&2; return 1; }
    case "$at/${kv%%=*}" in
      ISO/makefs) at_="/usr/sbin\tubuntu-noble" ;;
      ISO/*) at_="/usr/bin\tubuntu-noble" ;;
      *) at_=$at ;;
    esac
    printf "%s\t%s\t$at_\n" "${kv%%=*}" "$have"
  done
  if [ "$1" = btrfs ]; then
    grep '^e2fsprogs	' "$ROOT/env.tsv" || { echo "no e2fsprogs row in $ROOT/env.tsv (corpus-base-setup)" >&2; return 1; }
    arm64_row
  fi
  older_rows "$1" || return 1
  printf 'wsl-kernel\t%s\t-\n' "$(uname -r)"
}
