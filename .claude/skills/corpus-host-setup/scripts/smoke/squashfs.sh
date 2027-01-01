# Guest job (run by ../smoke.sh): every compressor of mksquashfs and gensquashfs, with an xattr, mounted by the kernel.
# Linux has no lzma decompressor (compressor id 2): lzma is checked with unsquashfs, and the mount must be refused.
S=$(tool squashfs-tools)/bin
G=$(tool squashfs-tools-ng)/bin
uname -r
ver squashfs-tools $S/mksquashfs -version
ver squashfs-tools $S/unsquashfs -version
ver squashfs-tools-ng $G/gensquashfs --version
ver squashfs-tools-ng $G/rdsquashfs --version
mount -t devtmpfs dev /dev   # the loop devices (init.sh leaves a tmpfs /dev with the disks only)
mkdir -p /tmp/in; cd /tmp
seq 1 20000 >in/data; printf 'hello\n' >in/small; setfattr -n user.case -v corpus in/data
chk() {   # chk <image>: mount, compare, read the xattr
  mount -t squashfs -o ro,loop "$1" /run/m
  cmp in/data /run/m/data; cmp in/small /run/m/small
  getfattr -n user.case --only-values /run/m/data | grep -qx corpus
  umount /run/m
}
for c in gzip lzo lz4 xz zstd; do
  $S/mksquashfs in $c.sqfs -comp $c -noappend -quiet -no-progress
  chk $c.sqfs
done
$S/mksquashfs in lzma.sqfs -comp lzma -noappend -quiet -no-progress
$S/unsquashfs -quiet -no-progress -d out lzma.sqfs >/dev/null; cmp in/data out/data
if mount -t squashfs -o ro,loop lzma.sqfs /run/m 2>/dev/null; then echo "the kernel mounted an lzma image"; exit 1; fi
for c in gzip lzo lz4 xz zstd; do
  $G/gensquashfs -q -x --pack-dir in -c $c -f ng-$c.sqfs
  chk ng-$c.sqfs
done
$G/gensquashfs -q --pack-dir in -c lzma -f ng-lzma.sqfs
$G/rdsquashfs -c /small ng-lzma.sqfs | cmp - in/small
echo "SMOKE-OK squashfs: mksquashfs+gensquashfs gzip/lzo/lz4/xz/zstd mounted with xattr; lzma read by userspace, mount refused as expected"
