#!/bin/sh
# The corpus' pinned Linux kernel with fs/ntfs3 built in: a reader for the comparison, never the reference. As root in WSL.
#   [JOBS=5] build-ntfs3-kernel.sh        makes /opt/corpus/kernels/linux-7.3-ntfs (vm-run.sh --kernel 7.3-ntfs)
# Takes the tarball that setup-vm-kernel.sh downloaded and the configuration of its kernel; both stay as they are.
set -eu
V=7.3; R=/opt/corpus; S=$R/src/linux-$V-ntfs; O=$R/kernels/linux-$V-ntfs; T=$R/downloads/linux-$V
[ ! -f "$O/bzImage" ] || { echo "$O is there"; exit 0; }
want=$(grep " linux-$V.tar.xz\$" "$T/sha256sums.asc" | cut -d' ' -f1); got=$(sha256sum "$T/linux-$V.tar.xz" | cut -d' ' -f1)
[ -n "$want" ] && [ "$want" = "$got" ] || { echo "sha256 mismatch"; exit 1; }
if [ ! -f "$S/Makefile" ]; then mkdir -p "$S.tmp"; tar -xJf "$T/linux-$V.tar.xz" -C "$S.tmp"; mv "$S.tmp/linux-$V" "$S"; rmdir "$S.tmp"; fi
cd "$S"; cp "$R/kernels/linux-$V/config" .config
scripts/config -e NTFS3_FS -e NTFS3_LZX_XPRESS -e NTFS3_FS_POSIX_ACL -e BLK_DEV_LOOP -e NLS_UTF8 -d DEBUG_INFO_DWARF5 -d GDB_SCRIPTS -e DEBUG_INFO_NONE
make -s olddefconfig
for o in NTFS3_FS NTFS3_LZX_XPRESS BLK_DEV_LOOP; do grep -q "^CONFIG_$o=y" .config || { echo "CONFIG_$o did not stay set"; exit 1; }; done
make -j"${JOBS:-5}" bzImage >"$R/logs/k-$V-ntfs-build.log" 2>&1
mkdir -p "$O"; cp arch/x86/boot/bzImage "$O/bzImage"; cp .config "$O/config"; sha256sum "$O/bzImage" "$O/config"
