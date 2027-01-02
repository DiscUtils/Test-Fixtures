#!/bin/sh
# Build the pinned format tools from upstream into /opt/corpus/tools/<name>-<version>/ (sources in /opt/corpus/src/<name>-<version>,
# a shallow clone at the tag, its commit checked). Rerunnable: a tool whose .built names the pin is kept (--rebuild to redo);
# one installed from something else fails. Run as root in WSL.
# Usage: setup-tools.sh [--rebuild] [<name>...]     (no name: all, in the order they need each other)
# thin-provisioning-tools is Rust: its crates, at the versions of upstream's Cargo.lock, come from crates.io (approved by the
# user for this package), its compiler from Ubuntu. lvm2 is built after it and vdo: its configure runs them to learn their
# versions, which set its defaults (thin_check_options, cache_check_options).
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
REBUILD=""
while [ $# -gt 0 ]; do
  case "$1" in
    --rebuild) REBUILD=1; shift ;;
    -*) die "usage: setup-tools.sh [--rebuild] [<name>...]" ;;
    *) break ;;
  esac
done
ALL="dosfstools mtools squashfs-tools squashfs-tools-ng udftools xfsprogs vdo thin-provisioning-tools lvm2 btrfs-progs exfatprogs exfat libisoburn schilytools libarchive ntfs-3g sleuthkit libfsntfs"
[ $# -gt 0 ] || set -- $ALL
M="nice -n 19 make -j4"

clone() {   # clone <name>: its git source in $SRCDIR/<name>-<version>, at the pinned commit
  ( pin "$1"; s=$SRCDIR/$1-$V
    [ -d "$s/.git" ] || git clone -q --depth 1 --branch "$TAG" "$URL" "$s"
    [ "$(git -c safe.directory="$s" -C "$s" rev-parse HEAD)" = "$COMMIT" ] || die "$s is not at $TAG ($COMMIT)" )
}

fetch() {   # the source tree into $SRCDIR/<name>-<version>, then a clean copy of it in $B
  S=$SRCDIR/$N-$V
  if [ -z "$COMMIT" ]; then
    T=$DL/$N-$V/${URL##*/}
    # A copy in the shared source cache ($CORPUS_SRC/<name>/tarball-<version>/), when named, saves the download; the hash is checked either way.
    c=${CORPUS_SRC:+$CORPUS_SRC/$N/tarball-$V/${URL##*/}}
    if [ ! -f "$T" ] && [ -n "$c" ] && [ -f "$c" ]; then mkdir -p "${T%/*}"; cp "$c" "$T.part"; mv "$T.part" "$T"; fi
    if [ ! -f "$T" ]; then mkdir -p "${T%/*}"; curl -fsSL -o "$T.part" "$URL"; mv "$T.part" "$T"; fi
    [ "$(sha256sum "$T" | cut -d' ' -f1)" = "$(tar_sha "$N")" ] || die "sha256 mismatch: $T"
  else
    clone "$N"
  fi
  B=$SRCDIR/build-$N-$V; rm -rf "$B"
  if [ -z "$COMMIT" ]; then mkdir -p "$B"; tar -xzf "$T" -C "$B" --strip-components=1; else cp -a "$S" "$B"; fi
  cd "$B"
}

# Each build_<name> installs under $STAGE$P; only $STAGE$P is kept (udev rules, completions and the like outside it are dropped).
build_dosfstools() { ./autogen.sh; ./configure --prefix="$P" --enable-compat-symlinks; $M; make install DESTDIR="$STAGE"; }
build_mtools() { ./configure --prefix="$P" --sysconfdir="$P/etc" --disable-floppyd --without-x; $M MAKEINFO=true; make install MAKEINFO=true DESTDIR="$STAGE"; }
build_squashfs_tools() {
  o="GZIP_SUPPORT=1 XZ_SUPPORT=1 LZO_SUPPORT=1 LZ4_SUPPORT=1 ZSTD_SUPPORT=1 LZMA_XZ_SUPPORT=1 XATTR_SUPPORT=1 USE_PREBUILT_MANPAGES=y"
  cd squashfs-tools; $M $o; make install $o INSTALL_PREFIX="$STAGE$P"
}
build_squashfs_tools_ng() {
  ./autogen.sh
  ./configure --prefix="$P" --with-gzip --with-xz --with-lzo --with-lz4 --with-zstd --without-bzip2 --without-selinux LDFLAGS="-Wl,-rpath,$P/lib"
  $M; make install DESTDIR="$STAGE"
}
build_udftools() { ./autogen.sh; ./configure --prefix="$P" LDFLAGS="-Wl,-rpath,$P/lib"; $M; make install DESTDIR="$STAGE"; }
build_xfsprogs() {
  make configure
  ./configure --prefix="$P" --exec-prefix="$P" --sbindir="$P/sbin" --bindir="$P/bin" --libdir="$P/lib" --libexecdir="$P/libexec" \
    --datadir="$P/share" --sysconfdir="$P/etc" --localstatedir=/var LDFLAGS="-Wl,-rpath,$P/lib"
  $M; make install DIST_ROOT="$STAGE" DESTDIR="$STAGE"
}
build_exfatprogs() { ./autogen.sh; ./configure --prefix="$P" --sbindir="$P/sbin"; $M; make install DESTDIR="$STAGE"; }
build_exfat() { autoreconf -i; ./configure --prefix="$P"; $M; make install DESTDIR="$STAGE"; }   # relan's tools and mount.exfat-fuse
build_libisoburn() { ./configure --prefix="$P"; $M; make install DESTDIR="$STAGE"; }       # GNU xorriso: libburn, libisofs and libisoburn in one program
build_schilytools() {   # mkisofs and isoinfo; the build system wants its own make and all libraries first, and knows no DESTDIR of ours
  nice -n 19 make GMAKE_NOWARN=true
  mkdir -p "$STAGE$P/bin"
  for f in mkisofs isoinfo isodump isovfy devdump; do
    x=$(find mkisofs -path "*/OBJ/*" -type f -name "$f" | head -1); [ -z "$x" ] || install -m 755 "$x" "$STAGE$P/bin/$f"
  done
  [ -x "$STAGE$P/bin/mkisofs" ]
}
build_libarchive() {   # bsdtar with its own library inside, so that Ubuntu's older one is not taken
  build/autogen.sh; ./configure --prefix="$P" --disable-shared --without-xml2 --without-expat; $M; make install DESTDIR="$STAGE"
}
# NTFS. ntfs-3g: the FUSE driver with its internal fuse-lite, mkntfs and the ntfsprogs (--enable-extras), static libntfs-3g. No
# libgcrypt (no ntfsdecrypt): the empty macro stands in for the one configure.ac names. Nothing goes to /sbin (--disable-mount-helper).
build_ntfs_3g() {
  printf 'AC_DEFUN([AM_PATH_LIBGCRYPT],[$3])\n' >m4/no-gcrypt.m4
  ./autogen.sh
  ./configure --prefix="$P" --exec-prefix="$P" --bindir="$P/bin" --sbindir="$P/sbin" --libdir="$P/lib" --disable-shared --enable-static \
    --disable-ldconfig --disable-crypto --enable-extras --enable-posix-acls --with-fuse=internal --disable-mount-helper
  # Its install hook moves libntfs-3g.so from libdir to rootlibdir unless the two are one folder (-ef, not under DESTDIR); with
  # --disable-shared there is none to move, so the folder is there before.
  mkdir -p "$P/lib"
  $M; make install DESTDIR="$STAGE" rootbindir="$P/bin" rootsbindir="$P/sbin" rootlibdir="$P/lib"
}
build_sleuthkit() {
  ./configure --prefix="$P" --disable-java --disable-shared --enable-static --without-libewf --without-afflib --without-libvhdi \
    --without-libvmdk --without-libvslvm --without-libbfio
  $M; make install DESTDIR="$STAGE"
}
build_libfsntfs() { ./configure --prefix="$P" --disable-shared --enable-static; $M; make install DESTDIR="$STAGE"; }   # fsntfsinfo
build_btrfs_progs() {   # btrfs-convert reads ext2/3/4 through Ubuntu's libext2fs
  apt-get install -y -q libext2fs-dev >/dev/null
  ./autogen.sh
  ./configure --prefix="$P" --bindir="$P/bin" --libdir="$P/lib" --disable-documentation --disable-python --disable-libudev LDFLAGS="-Wl,-rpath,$P/lib"
  $M; make install DESTDIR="$STAGE"
}
build_vdo() {
  $M -C utils MY_FLAGS=-Wno-error EXTRA_FLAGS=-Wno-error
  mkdir -p "$STAGE$P/bin"
  (cd utils/vdo; for f in vdoaudit vdocalculatesize vdodebugmetadata vdodumpblockmap vdodumpmetadata vdoforcerebuild vdoformat \
     vdolistmetadata vdoreadonly vdostats; do install -m 755 "$f" "$STAGE$P/bin/$f"; done)
}
build_thin_provisioning_tools() {
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q rustc-1.91 cargo-1.91 libudev-dev libclang-dev >/dev/null
  # devicemapper-sys links libdevmapper. lvm2 is built after this (its configure needs thin_check), so build device-mapper
  # alone first, from the same pinned source, into a scratch prefix; at run time the binary looks in the final lvm2's lib.
  clone lvm2
  DM=$SRCDIR/devmapper-stage; rm -rf "$DM" "$DM-build"; cp -a "$SRCDIR/lvm2-$(pin lvm2; echo "$V")" "$DM-build"
  (cd "$DM-build" && ./configure --prefix="$DM" --libdir="$DM/lib" --with-usrlibdir="$DM/lib" --enable-pkgconfig \
     --disable-selinux --disable-readline --disable-udev_sync --without-udev --without-systemd && $M device-mapper &&
     $M install_device-mapper)
  LV=$(prefix lvm2)
  PKG_CONFIG_PATH=$DM/lib/pkgconfig RUSTFLAGS="-C link-arg=-Wl,-rpath,$LV/lib" PATH=/usr/lib/rust-1.91/bin:$PATH \
    CARGO_HOME=$SRCDIR/cargo-home nice -n 19 cargo build --release --locked -j4
  mkdir -p "$STAGE$P/bin"
  install -m 755 target/release/pdata_tools "$STAGE$P/bin/pdata_tools"
  for t in cache_check cache_dump cache_metadata_size cache_repair cache_restore cache_writeback era_check era_dump era_invalidate \
           era_repair era_restore thin_check thin_delta thin_dump thin_ls thin_metadata_pack thin_metadata_size thin_metadata_unpack \
           thin_migrate thin_repair thin_restore thin_rmap thin_shrink thin_trim; do
    ln -sf pdata_tools "$STAGE$P/bin/$t"
  done
  rm -rf "$DM" "$DM-build"
}
build_lvm2() {
  TP=$(prefix thin-provisioning-tools)/bin; VD=$(prefix vdo)/bin
  for t in "$TP/thin_check" "$TP/cache_check" "$VD/vdoformat"; do
    [ -x "$t" ] || { echo "build thin-provisioning-tools and vdo first: no $t"; return 1; }
  done
  # Every optional feature is stated, so that what happens to be installed does not change the build.
  rc=0
  ./configure --prefix="$P" --sbindir="$P/sbin" --libdir="$P/lib" --with-usrlibdir="$P/lib" --with-usrsbindir="$P/sbin" \
    --sysconfdir="$P/etc" --with-confdir="$P/etc" --with-default-system-dir="$P/etc/lvm" \
    --with-default-run-dir=/run/lvm --with-default-pid-dir=/run --with-default-dm-run-dir=/run --with-default-locking-dir=/run/lock/lvm \
    --disable-udev_sync --disable-udev_rules --disable-systemd-journal --enable-pkgconfig \
    --disable-selinux --disable-readline --disable-editline --disable-sd-notify --disable-app-machineid --disable-nvme-wwid \
    --without-udev --without-systemd --without-libnvme --with-systemd-run= --enable-blkid_wiping ac_cv_header_xfs_xfs_h=no \
    --with-thin=internal --with-cache=internal --with-vdo=internal --with-writecache=internal --with-integrity=internal \
    --with-mirrors=internal --with-snapshots=internal \
    --with-thin-check="$TP/thin_check" --with-thin-dump="$TP/thin_dump" --with-thin-repair="$TP/thin_repair" \
    --with-thin-restore="$TP/thin_restore" --with-cache-check="$TP/cache_check" --with-cache-dump="$TP/cache_dump" \
    --with-cache-repair="$TP/cache_repair" --with-cache-restore="$TP/cache_restore" --with-vdo-format="$VD/vdoformat" \
    LDFLAGS="-Wl,-rpath,$P/lib" >configure.out 2>&1 || rc=$?
  cat configure.out
  [ $rc = 0 ] || return 1
  if grep -E 'Bad version|unrecognized options|You should (also )?install' configure.out; then
    echo "lvm2 configure: a checker's version or an option was not taken"; return 1
  fi
  $M; make install DESTDIR="$STAGE"
}

FAIL=""
for N in "$@"; do
  pin "$N"; P=$TOOLSDIR/$N-$V
  if [ -z "$REBUILD" ] && [ -f "$P/.built" ]; then
    if [ "$(cat "$P/.built")" = "$(ident "$N")" ]; then step "$N $V: already installed in $P"
    else step "$N $V: $P was built from $(cat "$P/.built"), the pin is $(ident "$N"): --rebuild"; FAIL="$FAIL $N"; fi
    continue
  fi
  step "$N $V: building"
  # Not in an `if` or before `||`: the shell ignores `set -e` there, and a failed build would be installed.
  set +e
  ( set -e
       fetch
       STAGE=$SRCDIR/stage-$N-$V; rm -rf "$STAGE"; mkdir -p "$STAGE"
       fn=build_$(echo "$N" | tr - _); $fn
       rm -rf "$P"; mv "$STAGE$P" "$P"; rm -rf "$STAGE" "$B"
       ident "$N" >"$P/.built"
  ) >"$LOG/host-$N.log" 2>&1
  rc=$?
  set -e
  if [ $rc = 0 ] && [ -f "$P/.built" ]; then step "$N $V: installed in $P"; else step "$N $V: FAILED, see $LOG/host-$N.log"; FAIL="$FAIL $N"; fi
done
[ -z "$FAIL" ] || die "failed:$FAIL"
