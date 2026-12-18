#!/bin/sh
# Build an older e2fsprogs release (an `older:` writer route) into /opt/corpus/e2fsprogs-<version>, from a git worktree of the
# pinned e2fsprogs clone (/opt/corpus/src/e2fsprogs-1.47.4) at the release tag: one git object store for every version.
# Rerunnable: a tag already fetched, a worktree already added and a build already installed at the version are kept (--rebuild
# redoes the build); the row `e2fsprogs@<version>` in /opt/corpus/env.tsv (version, prefix, commit) is replaced, not appended.
# The pinned `e2fsprogs` row is never touched: the older tools are writers only, the dump tools and the checker stay pinned.
# Run as root in WSL. Usage: setup-older-e2fsprogs.sh [--rebuild] [--fuse2fs] <version>...   e.g. 1.43.3 1.42.4
#   --fuse2fs builds fuse2fs as well (needs libfuse-dev, FUSE 2, for releases before 1.46; the pinned build disables it).
# Old releases predate GCC 10's -fno-common default, GCC 5's C99 inline semantics (1.42 and older define `extern inline`
# functions in ext2fs.h) and GCC 14's errors for implicit declarations: CFLAGS adds -fcommon and -fgnu89-inline, and
# turns those diagnostics back into warnings. Two build fixes edit the worktree (below), neither changes what the tools write. Prints one line per step; full output goes to /opt/corpus/logs/.
set -eu
REBUILD=""; FUSE="--disable-fuse2fs"
while [ $# -gt 0 ]; do
  case "$1" in
    --rebuild) REBUILD=1; shift ;;
    --fuse2fs) FUSE=""; shift ;;
    *) break ;;
  esac
done
[ $# -ge 1 ] || { echo "usage: setup-older-e2fsprogs.sh [--rebuild] [--fuse2fs] <version>..."; exit 2; }
ROOT=/opt/corpus
CLONE=$ROOT/src/e2fsprogs-1.47.4
UPSTREAM=https://git.kernel.org/pub/scm/fs/ext2/e2fsprogs.git
LOG=$ROOT/logs
mkdir -p "$LOG"
step() { echo "$(date +%H:%M:%S) $*"; }
env_row() {
  n="$1"; shift
  touch "$ROOT/env.tsv"
  grep -v "^$n	" "$ROOT/env.tsv" >"$ROOT/env.tsv.new" || true
  (IFS='	'; printf '%s\t%s\n' "$n" "$*") >>"$ROOT/env.tsv.new"
  mv "$ROOT/env.tsv.new" "$ROOT/env.tsv"
}
[ -d "$CLONE/.git" ] || { echo "no git clone in $CLONE (corpus-ext4-setup step 3)"; exit 1; }
for V in "$@"; do
  TAG=v$V
  if ! git -C "$CLONE" rev-parse -q --verify "refs/tags/$TAG" >/dev/null; then
    step "e2fsprogs $V: fetching tag $TAG from $UPSTREAM"
    git -C "$CLONE" fetch -q "$UPSTREAM" "refs/tags/$TAG:refs/tags/$TAG" >>"$LOG/e2fs-$V-fetch.log" 2>&1
  fi
  COMMIT=$(git -C "$CLONE" rev-parse "$TAG^{commit}")
  WT=$ROOT/src/e2fsprogs-$V
  if [ ! -d "$WT" ]; then
    step "e2fsprogs $V: worktree $WT at $TAG ($COMMIT)"
    git -C "$CLONE" worktree add -q --detach "$WT" "$TAG" >>"$LOG/e2fs-$V-worktree.log" 2>&1
  fi
  [ "$(git -C "$WT" rev-parse HEAD)" = "$COMMIT" ] || { echo "e2fsprogs $V: $WT is not at $TAG"; exit 1; }
  PREFIX=$ROOT/e2fsprogs-$V
  if [ -z "$REBUILD" ] && [ -x "$PREFIX/sbin/mke2fs" ] && "$PREFIX/sbin/mke2fs" -V 2>&1 | grep -q "mke2fs $V "; then
    step "e2fsprogs $V: already installed in $PREFIX"
  else
    step "e2fsprogs $V: building into $PREFIX"
    rm -rf "$WT/build" "$PREFIX"
    mkdir -p "$WT/build"
    # Build fix, no change in behaviour: 1.43 to 1.43.4 define a static copy_file_range() in misc/create_inode.c, which glibc
    # 2.27 and later declare too (renamed upstream in 1.43.5). The worktree keeps the rename; `git -C <worktree> diff` shows it.
    if grep -q "^static errcode_t copy_file_range" "$WT/misc/create_inode.c" 2>/dev/null; then
      sed -i 's/\bcopy_file_range\b/e2fs_copy_file_range/g' "$WT/misc/create_inode.c"
      step "e2fsprogs $V: build fix: copy_file_range renamed in misc/create_inode.c"
    fi
    # Build fix: major()/minor()/makedev() came from <sys/types.h> before glibc 2.28; each source that uses them without
    # <sys/sysmacros.h> gets the include after its config.h (or after its first #include).
    n=0
    for f in $(cd "$WT" && grep -rlE '\b(major|minor|makedev) *\(' --include='*.c' lib misc e2fsck debugfs resize 2>/dev/null); do
      grep -q 'sys/sysmacros.h' "$WT/$f" && continue
      if grep -q '^#include "config.h"' "$WT/$f"; then
        sed -i '0,/^#include "config.h"/s//#include "config.h"\n#include <sys\/sysmacros.h>/' "$WT/$f"
      else
        sed -i '0,/^#include /s//#include <sys\/sysmacros.h>\n#include /' "$WT/$f"
      fi
      n=$((n + 1))
    done
    [ "$n" = 0 ] || step "e2fsprogs $V: build fix: <sys/sysmacros.h> included in $n sources"
    # 1.42 to 1.42.13 build the quota feature only with --enable-quota (mke2fs -O quota is refused without it).
    QUOTA=""; grep -q -- '--enable-quota' "$WT/configure" && QUOTA="--enable-quota"
    (cd "$WT/build" &&
      CFLAGS="-O2 -g -fcommon -fgnu89-inline -Wno-error=implicit-function-declaration -Wno-error=implicit-int -Wno-error=incompatible-pointer-types -Wno-error=int-conversion" \
        ../configure --prefix="$PREFIX" --disable-nls $FUSE $QUOTA >"$LOG/e2fs-$V-configure.log" 2>&1 &&
      make -j"$(nproc)" >"$LOG/e2fs-$V-make.log" 2>&1 &&
      make install >"$LOG/e2fs-$V-install.log" 2>&1) || { echo "e2fsprogs $V: build failed (logs in $LOG/e2fs-$V-*.log)"; exit 1; }
  fi
  step "e2fsprogs $V: $("$PREFIX/sbin/mke2fs" -V 2>&1 | head -1); $(du -sh "$PREFIX" | cut -f1) installed"
  env_row "e2fsprogs@$V" "$V" "$PREFIX" "$COMMIT"
done
step "done: $ROOT/env.tsv"
