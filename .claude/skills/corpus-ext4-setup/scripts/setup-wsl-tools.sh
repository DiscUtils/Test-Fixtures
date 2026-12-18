#!/bin/sh
# Set up the ext4 build host in WSL (Ubuntu 24.04): the build and VM packages, and the pinned e2fsprogs built from source into
# /opt/corpus/e2fsprogs-<version>. Rerunnable: apt is idempotent, a build already installed at the version is kept (--rebuild to
# redo it), and its row in /opt/corpus/env.tsv is replaced, not appended. Run as root.
# Usage: setup-wsl-tools.sh [--rebuild] <e2fsprogs source dir at tag v1.47.4>
#   e.g. /mnt/c/Users/<user>/.cache/corpus-src/e2fsprogs/v1.47.4 (fetched by tools/corpus/common/fetch-sources.sh --fs ext4)
# Prints one line per step; full output goes to /opt/corpus/logs/.
# The `quota` package gives the build VM (WSL's root, shared read-only) quotacheck, quotaon, quotaoff and setquota: VM steps of
# the visible-quota fixtures (aquota.user/aquota.group, usrjquota=/jqfmt= mounts; vmjob.py STEP_TOOLS); its version is a row
# of env.tsv (`quota`).
set -eu
REBUILD=""
[ "${1:-}" = "--rebuild" ] && { REBUILD=1; shift; }
[ $# -eq 1 ] || { echo "usage: setup-wsl-tools.sh [--rebuild] <e2fsprogs source dir>"; exit 2; }
SRC="$1"
E2V=1.47.4
ROOT=/opt/corpus
LOG=$ROOT/logs
mkdir -p "$LOG" "$ROOT/src"
step() { echo "$(date +%H:%M:%S) $*"; }
# env_row NAME FIELDS...: one tab-separated row in env.tsv, replacing any row of that name.
env_row() {
  n="$1"; shift
  touch "$ROOT/env.tsv"
  grep -v "^$n	" "$ROOT/env.tsv" >"$ROOT/env.tsv.new" || true
  (IFS='	'; printf '%s\t%s\n' "$n" "$*") >>"$ROOT/env.tsv.new"
  mv "$ROOT/env.tsv.new" "$ROOT/env.tsv"
}

step "apt: installing build and VM packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q >"$LOG/apt.log" 2>&1
apt-get install -y -q build-essential pkg-config uuid-dev libblkid-dev libarchive-dev git flex bison bc \
  libelf-dev libssl-dev libfuse3-dev fuse3 python3 dos2unix qemu-system-x86 xz-utils cpio attr quota gdb >>"$LOG/apt.log" 2>&1
step "apt: done"

PREFIX="$ROOT/e2fsprogs-$E2V"
if [ -z "$REBUILD" ] && [ -x "$PREFIX/sbin/mke2fs" ] && "$PREFIX/sbin/mke2fs" -V 2>&1 | grep -q "mke2fs $E2V "; then
  step "e2fsprogs $E2V: already installed in $PREFIX"
else
  [ -f "$SRC/configure" ] || { echo "no e2fsprogs source in $SRC (configure missing)"; exit 1; }
  step "e2fsprogs $E2V: copying source"
  rm -rf "$ROOT/src/e2fsprogs-$E2V"
  cp -r "$SRC" "$ROOT/src/e2fsprogs-$E2V"
  cd "$ROOT/src/e2fsprogs-$E2V"
  # Sources cached on Windows may have CRLF line ends; scripts break on them.
  find . -type f \( -name '*.in' -o -name '*.sh' -o -name 'configure' -o -name '*.m4' -o -name 'Makefile*' -o -name '*.awk' -o -name '*.sed' \) -exec dos2unix -q {} + 2>/dev/null || true
  chmod +x configure config/* 2>/dev/null || true
  mkdir -p build && cd build
  ../configure --prefix="$PREFIX" --disable-nls --disable-fuse2fs >"$LOG/e2fs-configure.log" 2>&1
  make -j"$(nproc)" >"$LOG/e2fs-make.log" 2>&1
  make install >"$LOG/e2fs-install.log" 2>&1
fi
step "e2fsprogs: $("$PREFIX/sbin/mke2fs" -V 2>&1 | head -1)"
env_row e2fsprogs "$E2V" "$PREFIX"
env_row wsl-kernel "$(uname -r)" -
env_row quota "$(dpkg-query -W -f '${Version}' quota)" /usr/sbin
# The same e2fsprogs built without _FORTIFY_SOURCE and the stack protector, into $ROOT/e2fsprogs-$E2V-nofortify: an older-writer
# row (`e2fsprogs@$E2V-nofortify`; a design names it with "writers": {"e2fsprogs": "1.47.4-nofortify"}) for the one overrun the
# corpus records as written: ext2fs_add_journal_device adds a 49th journal-device user, writes s_nr_users 49 and copies the UUID
# past its 1 KiB superblock buffer (EXT4-JOURNAL-097); the pinned build aborts there ("buffer overflow detected").
NF="$ROOT/e2fsprogs-$E2V-nofortify"
if [ -z "$REBUILD" ] && [ -x "$NF/sbin/mke2fs" ]; then
  step "e2fsprogs $E2V-nofortify: already installed in $NF"
else
  step "e2fsprogs $E2V-nofortify: building"
  rm -rf "$ROOT/src/e2fsprogs-$E2V-nofortify"
  cp -r "$ROOT/src/e2fsprogs-$E2V" "$ROOT/src/e2fsprogs-$E2V-nofortify"
  rm -rf "$ROOT/src/e2fsprogs-$E2V-nofortify/build"
  mkdir -p "$ROOT/src/e2fsprogs-$E2V-nofortify/build"
  (cd "$ROOT/src/e2fsprogs-$E2V-nofortify/build" &&
   ../configure --prefix="$NF" --disable-nls --disable-fuse2fs \
     CFLAGS="-O2 -g -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0 -fno-stack-protector" >"$LOG/e2fs-nofortify-configure.log" 2>&1 &&
   make -j"$(nproc)" >"$LOG/e2fs-nofortify-make.log" 2>&1 && make install >"$LOG/e2fs-nofortify-install.log" 2>&1)
fi
env_row "e2fsprogs@$E2V-nofortify" "$E2V-nofortify" "$NF"
# The same e2fsprogs with debugfs `ea_set -f FILE` reading the whole file (up to 16 MiB, EXT4_XATTR_SIZE_MAX, fs/ext4/xattr.h:84)
# instead of one block (debugfs/xattrs.c:302-305), into $ROOT/e2fsprogs-$E2V-easet: a writer row (`e2fsprogs@$E2V-easet`; a design
# names it with "writers": {"e2fsprogs": "1.47.4-easet"}) for an EA-inode value above the VFS limit of 65536 bytes
# (EXT4-XATTR-041), which no kernel path writes; libext2fs writes the whole value into the EA inode (lib/ext2fs/ext_attr.c:1315).
EA="$ROOT/e2fsprogs-$E2V-easet"
if [ -z "$REBUILD" ] && [ -x "$EA/sbin/debugfs" ]; then
  step "e2fsprogs $E2V-easet: already installed in $EA"
else
  step "e2fsprogs $E2V-easet: building"
  rm -rf "$ROOT/src/e2fsprogs-$E2V-easet"
  cp -r "$ROOT/src/e2fsprogs-$E2V" "$ROOT/src/e2fsprogs-$E2V-easet"
  rm -rf "$ROOT/src/e2fsprogs-$E2V-easet/build"
  X="$ROOT/src/e2fsprogs-$E2V-easet/debugfs/xattrs.c"
  sed -i 's/ext2fs_get_mem(current_fs->blocksize, &buf)/ext2fs_get_mem(1 << 24, \&buf)/; s/fread(buf, 1, current_fs->blocksize, fp)/fread(buf, 1, 1 << 24, fp)/' "$X"
  [ "$(grep -c '1 << 24' "$X")" = 2 ] || { echo "e2fsprogs $E2V-easet: the debugfs/xattrs.c edit did not apply"; exit 1; }
  mkdir -p "$ROOT/src/e2fsprogs-$E2V-easet/build"
  (cd "$ROOT/src/e2fsprogs-$E2V-easet/build" &&
   ../configure --prefix="$EA" --disable-nls --disable-fuse2fs >"$LOG/e2fs-easet-configure.log" 2>&1 &&
   make -j"$(nproc)" >"$LOG/e2fs-easet-make.log" 2>&1 && make install >"$LOG/e2fs-easet-install.log" 2>&1)
fi
env_row "e2fsprogs@$E2V-easet" "$E2V-easet" "$EA"

# The same e2fsprogs whose mke2fs lays out a group descriptor run longer than its group, into $ROOT/e2fsprogs-$E2V-gdtspill: a writer
# row (`e2fsprogs@$E2V-gdtspill`; a design names it with "writers": {"e2fsprogs": "1.47.4-gdtspill"}) for EXT4-INV-LAYOUT-025, which
# the stock mke2fs refuses (EXT2_ET_TOO_MANY_INODES, lib/ext2fs/initialize.c:415-426). Edits: ext2fs_initialize neither switches
# to meta_bg when the descriptors take over 3/4 of a group nor refuses an overhead above s_blocks_per_group; mke2fs takes -g down
# to 8; before the close mke2fs recomputes the summary counts, flags, unused inodes and descriptor checksums from the bitmaps
# (ext2fs_calculate_summary_stats, ext2fs_set_gdt_csum), since the per-group free count underflows in group 0.
GS="$ROOT/e2fsprogs-$E2V-gdtspill"
if [ -z "$REBUILD" ] && [ -x "$GS/sbin/mke2fs" ]; then
  step "e2fsprogs $E2V-gdtspill: already installed in $GS"
else
  step "e2fsprogs $E2V-gdtspill: building"
  S="$ROOT/src/e2fsprogs-$E2V-gdtspill"
  rm -rf "$S"; cp -r "$ROOT/src/e2fsprogs-$E2V" "$S"; rm -rf "$S/build"
  I="$S/lib/ext2fs/initialize.c"; M="$S/misc/mke2fs.c"
  sed -i 's|^\tif (super->s_reserved_gdt_blocks + fs->desc_blocks >$|\tif (0 \&\& super->s_reserved_gdt_blocks + fs->desc_blocks >|; s|^\tif (overhead > super->s_blocks_per_group) {$|\tif (0 \&\& overhead > super->s_blocks_per_group) {|' "$I"
  sed -i 's|if (fs_param.s_blocks_per_group < 256 \|\||if (fs_param.s_blocks_per_group < 8 \|\||; s|^\tretval = ext2fs_close_free(&fs);$|\text2fs_calculate_summary_stats(fs, 0);\n\text2fs_set_gdt_csum(fs);\n\tretval = ext2fs_close_free(\&fs);|' "$M"
  [ "$(grep -c 'if (0 &&' "$I")" = 2 ] && grep -q 'blocks_per_group < 8 ||' "$M" && grep -q 'ext2fs_set_gdt_csum(fs);' "$M" ||
    { echo "e2fsprogs $E2V-gdtspill: an edit did not apply"; exit 1; }
  mkdir -p "$S/build"
  (cd "$S/build" &&
   ../configure --prefix="$GS" --disable-nls --disable-fuse2fs >"$LOG/e2fs-gdtspill-configure.log" 2>&1 &&
   make -j"$(nproc)" >"$LOG/e2fs-gdtspill-make.log" 2>&1 && make install >"$LOG/e2fs-gdtspill-install.log" 2>&1)
fi
env_row "e2fsprogs@$E2V-gdtspill" "$E2V-gdtspill" "$GS"
# fuse2fs: the pinned build has none (--disable-fuse2fs); the same source with fuse2fs (libfuse3-dev, above) goes into its own
# prefix $ROOT/e2fsprogs-$E2V-fuse2fs, so the pinned tools stay as they are. Build designs use only its bin/fuse2fs, through a host
# step `$FUSE2FS -- TOOL ...` (tools/corpus/common/fusemount.py: /dev/fuse and fusermount3 in WSL): fuse2fs's own error record
# (EXT4-STATE-008). env.tsv row `fuse2fs`.
FZ="$ROOT/e2fsprogs-$E2V-fuse2fs"
if [ -z "$REBUILD" ] && [ -x "$FZ/bin/fuse2fs" ]; then
  step "fuse2fs $E2V: already installed in $FZ"
else
  step "fuse2fs $E2V: building"
  rm -rf "$ROOT/src/e2fsprogs-$E2V-fuse2fs"
  cp -r "$ROOT/src/e2fsprogs-$E2V" "$ROOT/src/e2fsprogs-$E2V-fuse2fs"
  rm -rf "$ROOT/src/e2fsprogs-$E2V-fuse2fs/build"
  mkdir -p "$ROOT/src/e2fsprogs-$E2V-fuse2fs/build"
  (cd "$ROOT/src/e2fsprogs-$E2V-fuse2fs/build" &&
   ../configure --prefix="$FZ" --disable-nls >"$LOG/e2fs-fuse2fs-configure.log" 2>&1 &&
   make -j"$(nproc)" >"$LOG/e2fs-fuse2fs-make.log" 2>&1 && make install >"$LOG/e2fs-fuse2fs-install.log" 2>&1)
  [ -x "$FZ/bin/fuse2fs" ] || { echo "fuse2fs was not built (see $LOG/e2fs-fuse2fs-configure.log)"; exit 1; }
fi
env_row fuse2fs "$E2V" "$FZ"
# The LKL route is dropped (SI-105): remove its row from an older setup.
grep -v "^lkl	" "$ROOT/env.tsv" >"$ROOT/env.tsv.new" || true
mv "$ROOT/env.tsv.new" "$ROOT/env.tsv"
step "done: $ROOT/env.tsv"
