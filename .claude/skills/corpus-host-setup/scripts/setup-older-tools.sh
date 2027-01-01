#!/bin/sh
# Build the tools of older.tsv (the `older:` writer routes) from upstream into /opt/corpus/tools/<name>-<version>/.
# Source: a bare clone per project in /opt/corpus/src/older/<name>.git; each build takes the table's commit (a tag, where there is
# one, is checked to name it). Old sources need the old C rules (OLD_CFLAGS) and the build fixes of the recipes and of
# patches/<name>-<version>.patch; none changes what a tool writes. Rerunnable: a tool whose .built names the commit is kept
# (--rebuild redoes it). Run as root in WSL.
# Usage: setup-older-tools.sh [--rebuild] [<name>-<version>...]     (none: every tool row of older.tsv)
# To add a release: one row in older.tsv; its extra column names the recipe (a build_<recipe> function below).
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
REBUILD=""
[ "${1:-}" = "--rebuild" ] && { REBUILD=1; shift; }
[ $# -gt 0 ] || set -- $(older_table | awk -F'\t' '$1=="tool"{print $2"-"$3}')
M="nice -n 19 make -j${JOBS:-4}"
OLD_CFLAGS="-O2 -g -fcommon -fgnu89-inline -Wno-error=implicit-function-declaration -Wno-error=implicit-int -Wno-error=incompatible-pointer-types -Wno-error=int-conversion"
# Sources from before glibc 2.28 take major() and minor() from <sys/types.h>, and INT_MAX from a header that no longer brings it.
HDRS="-D_GNU_SOURCE -include sys/sysmacros.h -include limits.h"
mkdir -p "$OLDSRC"

url_of() {
  case "$1" in
    btrfs-progs) echo https://git.kernel.org/pub/scm/linux/kernel/git/kdave/btrfs-progs.git ;;
    dosfstools) echo https://github.com/dosfstools/dosfstools ;;
    squashfs-tools) echo https://github.com/plougher/squashfs-tools.git ;;
    udftools) echo https://github.com/pali/udftools ;;
    xfsprogs) echo https://git.kernel.org/pub/scm/fs/xfs/xfsprogs-dev.git ;;
    lvm2) echo https://gitlab.com/lvmteam/lvm2.git ;;
    vdo) echo https://github.com/dm-vdo/vdo ;;
    *) die "no upstream for $1" ;;
  esac
}

# Each build_<recipe> runs in a fresh source tree ($B, the current folder) and installs under $STAGE$P.
build_dosfstools3() {
  $M CC=gcc OPTFLAGS="$OLD_CFLAGS"
  make install DESTDIR="$STAGE" PREFIX="$P" SBINDIR="$P/sbin" DOCDIR="$P/share/doc" MANDIR="$P/share/man"
}

sqfs() {   # sqfs <make options>
  cd squashfs-tools
  $M CC="gcc $OLD_CFLAGS $HDRS" "$@"   # the old Makefiles have no EXTRA_CFLAGS
  mkdir -p "$STAGE$P/bin"; install -m 755 mksquashfs unsquashfs "$STAGE$P/bin/"
}
build_sqfs40() { sqfs; }
build_sqfs41() { sqfs XZ_SUPPORT=1; }   # 4.1's name for lzma through liblzma (compression id 2)

build_udftools1() {
  # 1.0.0b3's wrudf advances a pointer through a cast on the left side, which GCC 4 removed.
  [ ! -f wrudf/wrudf.c ] || sed -i 's/^\([ \t]*\)(char\*)spm += \(.*\);/\1spm = (void *)((char *)spm + \2);/' wrudf/wrudf.c
  d=.; [ -f configure.in ] || [ -f configure.ac ] || d=udftools
  cd "$d"
  [ -x configure ] || autoreconf -fi
  f="$OLD_CFLAGS $HDRS -U_FORTIFY_SOURCE"   # pktsetup opens with O_CREAT and no mode, which fortified headers refuse
  CFLAGS="$f" ./configure --prefix="$P" --disable-shared
  $M CFLAGS="$f"
  make install DESTDIR="$STAGE"
}
build_udftools() {
  ./autogen.sh
  CFLAGS="$OLD_CFLAGS $HDRS" ./configure --prefix="$P" LDFLAGS="-Wl,-rpath,$P/lib"
  $M; make install DESTDIR="$STAGE"
}

build_xfs1() {   # v1.3.0: the tags before it miss files their Makefiles name (mkfs/mountinfo.c, volume.h). No configure in the tree; its `. VERSION` needs the folder named for today's sh
  sed -i 's|\. VERSION|. ./VERSION|' configure.in
  libtoolize -c -f && aclocal && autoconf
  cp /usr/share/misc/config.guess /usr/share/misc/config.sub .
  f="$OLD_CFLAGS -I$here/patches/compat -D_GNU_SOURCE -include sys/sysmacros.h -include limits.h"
  CFLAGS="$f" OPTIMIZER="$f" DEBUG=-DNDEBUG ./configure --prefix="$P"
  # The writer alone (xfs_db 1.1.0 declares arrays of an incomplete type; images are read with the pinned xfs_db).
  # CFLAGS given to make would drop its own -I.
  for d in include libxfs libdisk mkfs; do $M -C "$d" OPTIMIZER="$f" DEBUG=-DNDEBUG LIBUUID=-luuid; done
  mkdir -p "$STAGE$P/sbin"
  install -m 755 mkfs/mkfs.xfs "$STAGE$P/sbin/"
}
build_xfs3() {
  make configure
  CFLAGS="$OLD_CFLAGS -I$here/patches/compat" ./configure --prefix="$P" --enable-gettext=no --enable-blkid=yes
  # Only the writer and the debugger: io/ declares struct fsxattr again, which today's <linux/fs.h> also does.
  $M TOOL_SUBDIRS="db mkfs"
  mkdir -p "$STAGE$P/sbin"
  ./libtool --mode=install install -m 755 mkfs/mkfs.xfs "$STAGE$P/sbin/mkfs.xfs"
  ./libtool --mode=install install -m 755 db/xfs_db "$STAGE$P/sbin/xfs_db"
}

# btrfs-progs: the writers (mkfs.btrfs, btrfs-convert) and `btrfs` of the same release. Images are read with the pinned ones.
build_btrfs4() {
  ./autogen.sh
  # btrfs-convert reads the ext attribute entry's field that libext2fs now calls e_value_inum: the same four bytes.
  f="$OLD_CFLAGS $HDRS -De_value_block=e_value_inum"
  # btrfs-convert 4.1 sets no transid and no sequence in an inode item it takes from the stack; today's compiler leaves noise there, which
  # the v7.3 driver refuses. Zeroed stack variables give the items the zeros that the fields left unset stand for.
  [ "$V" != 4.1 ] || f="$f -ftrivial-auto-var-init=zero"
  CFLAGS="$f" ./configure --prefix="$P" --disable-documentation
  $M btrfs mkfs.btrfs btrfs-convert
  mkdir -p "$STAGE$P/bin"; install -m 755 btrfs mkfs.btrfs btrfs-convert "$STAGE$P/bin/"
}

# vdo: the UDS library and vdoformat alone; other programs of these releases need libdevmapper or do not link today.
vdo_format() {
  $M -C utils/uds MY_FLAGS=-Wno-error EXTRA_FLAGS=-Wno-error
  $M -C utils/vdo vdoformat MY_FLAGS=-Wno-error EXTRA_FLAGS=-Wno-error
  mkdir -p "$STAGE$P/bin"; install -m 755 utils/vdo/vdoformat "$STAGE$P/bin/vdoformat"
}
build_vdo8() { vdo_format; }
# 6.x: utils/vdo is a library (base) and the programs (user); 6.1 defines variables in headers (-fcommon). libuds.a is kept: with it an index can be made by the release's own
# library, which no program of the release does (no case needs that since the reduction of the catalogs).
build_vdo6() {
  $M -C utils/uds MY_FLAGS=-Wno-error EXTRA_FLAGS=-Wno-error CC="gcc -fcommon"
  $M -C utils/vdo/base MY_FLAGS=-Wno-error EXTRA_FLAGS=-Wno-error CC="gcc -fcommon"
  $M -C utils/vdo/user vdoformat MY_FLAGS=-Wno-error EXTRA_FLAGS=-Wno-error CC="gcc -fcommon"
  mkdir -p "$STAGE$P/bin" "$STAGE$P/lib" "$STAGE$P/include"
  install -m 755 utils/vdo/user/vdoformat "$STAGE$P/bin/vdoformat"
  install -m 644 utils/uds/libuds.a "$STAGE$P/lib/"; install -m 644 utils/uds/uds.h utils/uds/uds-platform.h utils/uds/uds-error.h \
    utils/uds/uds-block.h "$STAGE$P/include/" 2>/dev/null || install -m 644 utils/uds/*.h "$STAGE$P/include/"
}

# lvm2: what every release gets, then each era's own options. Configure warns about and ignores an option it does not know.
# The older releases link the pinned lvm2's libdevmapper, the later ones build their own.
lvm_configure() {
  d="--prefix=$P --sbindir=$P/sbin --libdir=$P/lib --sysconfdir=$P/etc"
  CFLAGS="$OLD_CFLAGS -include sys/sysmacros.h -D_GNU_SOURCE" LDFLAGS="-Wl,-rpath,$P/lib" ./configure $d --disable-selinux --disable-readline "$@"
}
lvm_install() {   # the program, and the tree's own libdevmapper where it links one (found by its rpath)
  mkdir -p "$STAGE$P/sbin" "$STAGE$P/lib"; install -m 755 tools/lvm "$STAGE$P/sbin/lvm"; lvm_links
  lib=$(ls libdm/ioctl/libdevmapper.so libdm/libdevmapper.so 2>/dev/null | head -1)
  so=$(readelf -d tools/lvm | sed -n 's/.*NEEDED.*\[\(libdevmapper\.so[^]]*\)\].*/\1/p')
  [ -z "$so" ] && return 0   # 2.03 links its device-mapper code into the program
  [ -n "$lib" ] || { echo "lvm needs $so, the tree built none"; return 1; }
  cp -L "$lib" "$STAGE$P/lib/$so"
}
lvm_links() {
  for c in pvcreate pvs pvchange pvmove pvdisplay vgcreate vgs vgchange vgconvert vgcfgbackup vgdisplay lvcreate lvs lvchange \
    lvconvert lvremove lvdisplay; do ln -sf lvm "$STAGE$P/sbin/$c"; done
}
build_lvm200() {
  # These tags hold libdm but their configure does not build it, and the pinned lvm2's libdevmapper has a later API: build
  # the tree's own library beside the program and link it.
  # These tags name test Makefiles in configure that they do not hold.
  for f in $(sed -n 's|.*\(test/[a-z0-9_]*\)/Makefile.*|\1|p' configure | sort -u); do
    [ -f "$f/Makefile.in" ] || { mkdir -p "$f"; : >"$f/Makefile.in"; }
  done
  # Their Makefiles take CC from configure, not CPPFLAGS. Without DM_IOCTLS the library never calls the kernel.
  export CC="gcc -fcommon -fgnu89-inline -D_GNU_SOURCE -DDM_IOCTLS -include sys/sysmacros.h -include limits.h -I$PWD/libdm -I$here/patches/compat -L$PWD/libdm -L$PWD/libdm/ioctl -Wl,-rpath,$P/lib"
  lvm_configure --with-lvm1=internal --disable-o_direct
  outs=libdm/Makefile; [ -f libdm/libdm-common.h.in ] && outs="$outs libdm/libdm-common.h"
  for o in $outs; do ./config.status --file="$o:$o.in"; done
  # Their configure sets no version for this library; dmsetup alone would report it, nothing writes it to disk.
  [ -f libdm/libdm-common.h ] && sed -i "s/@DM_LIB_VERSION@/\"in-tree $TAG\"/" libdm/libdm-common.h
  sed -i "s/@DEVICE_UID@/0/; s/@DEVICE_GID@/6/; s/@DEVICE_MODE@/0660/" libdm/Makefile
  $M -C include
  # Only for make: with these forced in, configure's probes fail.
  inc="-include sys/types.h -include sys/stat.h -include unistd.h -include fcntl.h"
  $M -C libdm interface=ioctl CC="$CC $inc"
  $M CC="$CC $inc"
  lvm_install
}
build_lvm202old() { build_lvm200; }
build_lvm202() {
  lvm_configure --with-thin=internal --with-cache=internal --with-mirrors=internal --with-snapshots=internal \
    --disable-udev_sync --disable-udev_rules --with-udevdir=no --disable-blkid_wiping --with-default-locking-dir=/run/lock/lvm \
    --with-default-run-dir=/run/lvm --with-default-pid-dir=/run --with-default-system-dir="$P/etc/lvm"
  $M
  lvm_install
}
build_lvm203() {
  v="$(prefix vdo)/bin/vdoformat"
  case "$V" in 2.03.0*) v=$TOOLSDIR/vdo-6.2.0.35/bin/vdoformat ;; esac
  [ -x "$v" ] || { echo "no $v: build vdo first"; return 1; }
  lvm_configure --with-thin=internal --with-cache=internal --with-vdo=internal --with-vdo-format="$v" --with-mirrors=internal \
    --with-snapshots=internal --disable-udev_sync --disable-udev_rules --disable-blkid_wiping --with-libnvme=no \
    --with-default-locking-dir=/run/lock/lvm --with-default-run-dir=/run/lvm --with-default-pid-dir=/run \
    --with-default-system-dir="$P/etc/lvm"
  $M
  lvm_install
}

FAIL=""
for id in "$@"; do
  row=$(older_table | awk -F'\t' -v id="$id" '$1=="tool" && $2"-"$3==id')
  [ -n "$row" ] || { step "$id: no row in older.tsv"; FAIL="$FAIL $id"; continue; }
  N=$(echo "$row" | cut -f2); V=$(echo "$row" | cut -f3); TAG=$(echo "$row" | cut -f5); COMMIT=$(echo "$row" | cut -f6)
  R=$(echo "$row" | cut -f7); P=$TOOLSDIR/$N-$V; L=$LOG/older-$id.log
  if [ -z "$REBUILD" ] && [ -f "$P/.built" ]; then
    if [ "$(cat "$P/.built")" = "$COMMIT" ]; then step "$id: already installed in $P"
    else step "$id: $P was built from $(cat "$P/.built"), the table says $COMMIT: --rebuild"; FAIL="$FAIL $id"; fi
    continue
  fi
  step "$id: building"
  G=$OLDSRC/$N.git
  set +e
  ( set -e
    [ -d "$G" ] || git clone -q --bare "$(url_of "$N")" "$G"
    git -C "$G" cat-file -e "$COMMIT^{commit}"
    [ "$TAG" = - ] || [ "$(git -C "$G" rev-parse "$TAG^{commit}")" = "$COMMIT" ]
    B=$OLDSRC/build-$id; STAGE=$OLDSRC/stage-$id; rm -rf "$B" "$STAGE"; mkdir -p "$B" "$STAGE"
    git -C "$G" archive "$COMMIT" | tar -x -C "$B"
    cd "$B"
    if [ -f "$here/patches/$id.patch" ]; then tr -d '\r' <"$here/patches/$id.patch" | patch -p1; fi
    "build_$R"
    rm -rf "$P"; mv "$STAGE$P" "$P"; rm -rf "$STAGE" "$B"
    echo "$COMMIT" >"$P/.built"
  ) >"$L" 2>&1
  rc=$?
  set -e
  if [ $rc = 0 ] && [ -f "$P/.built" ]; then step "$id: installed in $P"; else step "$id: FAILED, see $L"; FAIL="$FAIL $id"; fi
done
[ -z "$FAIL" ] || die "failed:$FAIL"
