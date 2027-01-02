#!/bin/bash
# Builds the compiled helpers of the outside readers; keeps what is newer than its sources.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
legacy_src=${LEGACY_SRC:-/mnt/c/Users/$(ls /mnt/c/Users | grep -i '^michael' | head -1)/.cache/corpus-src/grub-legacy/0.97/stage2/fsys_reiserfs.c}
libdir=/opt/corpus/tools/progsreiserfs-0.3.0.5
legacy_bin=/opt/corpus/tools/grub-legacy-0.97-reiserfs/bin/grub-legacy-reiserfs
lib_bin=/opt/corpus/tools/progsreiserfs-0.3.0.5-read/bin/libreiserfs-read

stale() { # target sources...
	local t=$1; shift
	[ -x "$t" ] || return 0
	for s in "$@"; do [ "$s" -nt "$t" ] && return 0; done
	return 1
}

if stale "$legacy_bin" "$here/legacy/harness.c" "$here/legacy/shared.h" "$legacy_src"; then
	mkdir -p "$(dirname "$legacy_bin")"
	gcc -m32 -O1 -ffreestanding -fno-builtin -fno-strict-aliasing -fno-pie -no-pie -fno-stack-protector \
		-fcf-protection=none -nostdlib -static -w -DFSYS_REISERFS -I"$here/legacy" \
		"$legacy_src" "$here/legacy/harness.c" -o "$legacy_bin"
	echo "built $legacy_bin"
else
	echo "kept $legacy_bin"
fi

if stale "$lib_bin" "$here/libreiserfs-read.c"; then
	mkdir -p "$(dirname "$lib_bin")"
	gcc -O2 -w -I"$libdir/include" "$here/libreiserfs-read.c" "$libdir/lib/libreiserfs.a" "$libdir/lib/libdal.a" -o "$lib_bin"
	echo "built $lib_bin"
else
	echo "kept $lib_bin"
fi
