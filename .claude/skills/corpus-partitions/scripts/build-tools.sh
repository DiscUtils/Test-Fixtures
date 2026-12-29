#!/usr/bin/env bash
# Build the pinned partition tools without root and without installing packages.
# Usage (in WSL Ubuntu 24.04):  build-tools.sh <source-cache> <target-folder> [tool...]
#   source-cache : the corpus source cache (holds gptfdisk/1.0.10); read only
#   target-folder: e.g. ~/corpus-partitions
#   tool         : util-linux gptfdisk parted pdisk (default: all)
# Optional inputs: <target>/src/util-linux-2.42.4.tar (git archive of tag v2.42.4, LF line ends);
#   without it the release tarball is downloaded. Required: <target>/src/pdisk-10.tar (same kind of
#   git archive of tag pdisk-10, prefix pdisk-10/; the cache checkout is sparse).
#   parted is always built from the release tarball
#   (a git export needs gnulib, which this machine does not have). <target>/pdisk.patch or
#   ../pdisk.patch beside this script is applied to pdisk after its CRs are stripped.
# Needs: gcc g++ make autoconf automake libtool autopoint bison pkg-config xz curl patch, uuid-dev;
#   libpopt-dev is fetched with apt-get download and unpacked into <target>/deps.
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: $0 <source-cache> <target-folder> [tool...]" >&2; exit 2; }
SRC=$(cd "$1" && pwd); mkdir -p "$2"; T=$(cd "$2" && pwd); shift 2
HERE=$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" && pwd)
TOOLS=${*:-util-linux gptfdisk parted pdisk}
mkdir -p "$T/src" "$T/deps" "$T/build" "$T/log"
J=$(nproc)

fetch() { # url file
  [ -s "$T/src/$2" ] || { curl -fsSL -o "$T/src/$2.part" "$1"; mv "$T/src/$2.part" "$T/src/$2"; }
}
fresh() { rm -rf "$T/build/$1" "$T/$1"; mkdir -p "$T/build/$1" "$T/$1"; }

build_util_linux() {
  fresh util-linux; cd "$T/build/util-linux"
  local tar="$T/src/util-linux-2.42.4.tar" git=1
  if [ ! -s "$tar" ]; then
    fetch https://www.kernel.org/pub/linux/utils/util-linux/v2.42/util-linux-2.42.4.tar.xz util-linux-2.42.4.tar.xz
    tar="$T/src/util-linux-2.42.4.tar.xz"; git=0
  fi
  tar -xf "$tar"; cd util-linux-2.42.4
  if [ $git = 1 ]; then ./autogen.sh; fi
  ./configure --disable-all-programs --enable-libuuid --enable-libblkid --enable-libfdisk \
    --enable-libsmartcols --enable-fdisks --enable-partx --enable-blkid \
    --disable-shared --disable-nls --disable-asciidoc --without-python --without-systemd --without-udev
  make -j"$J" sfdisk fdisk partx blkid
  cp sfdisk fdisk partx blkid "$T/util-linux/"
}

build_gptfdisk() {
  fresh gptfdisk; cp -r "$SRC/gptfdisk/1.0.10/." "$T/build/gptfdisk/"
  if ! ls "$T"/deps/root/usr/include/popt.h >/dev/null 2>&1; then
    (cd "$T/deps" && apt-get download libpopt-dev && dpkg -x libpopt-dev_*.deb root)
  fi
  local lib="$T/deps/root/usr/lib/x86_64-linux-gnu"
  rm -f "$lib/libpopt.so"   # dangling link to the runtime library: link libpopt.a instead
  cd "$T/build/gptfdisk"
  make -j"$J" gdisk sgdisk CXXFLAGS="-O2 -D_FILE_OFFSET_BITS=64 -I$T/deps/root/usr/include" LDFLAGS="-L$lib"
  cp gdisk sgdisk "$T/gptfdisk/"
}

build_parted() {
  fresh parted; cd "$T/build/parted"
  fetch https://ftp.gnu.org/gnu/parted/parted-3.8.tar.xz parted-3.8.tar.xz
  tar -xf "$T/src/parted-3.8.tar.xz"; cd parted-3.8
  ./configure --disable-device-mapper --disable-shared --disable-nls
  make -j"$J"
  cp parted/parted "$T/parted/"
}

build_pdisk() {
  fresh pdisk
  # the cache checkout is sparse (not every source file): export the whole tag first
  [ -s "$T/src/pdisk-10.tar" ] || { echo "missing $T/src/pdisk-10.tar (git archive --prefix=pdisk-10/ pdisk-10)" >&2; return 1; }
  tar -xf "$T/src/pdisk-10.tar" -C "$T/build/pdisk" --strip-components=1
  cd "$T/build/pdisk"
  sed -i 's/\r$//' ./*.c ./*.h makefile
  local p
  for p in "$T/pdisk.patch" "$HERE/../pdisk.patch"; do
    if [ -s "$p" ]; then sed 's/\r$//' "$p" | patch -p1; break; fi
  done
  make pdisk CFLAGS="-Wall -D__unix__ -D_FILE_OFFSET_BITS=64 -std=gnu89"
  cp pdisk "$T/pdisk/"
}

for t in $TOOLS; do
  f="build_${t//-/_}"
  if ( $f ) >"$T/log/$t.log" 2>&1; then echo "$t ok"; else echo "$t FAILED (see $T/log/$t.log)"; fail=1; fi
done
exit ${fail:-0}
