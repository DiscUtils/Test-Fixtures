# Guest job (run by ../smoke.sh): btrfs on /dev/vda, written by the kernel with compression, checked by btrfs check.
B=$(tool btrfs-progs)
uname -r
ver btrfs-progs sh -c "$B/bin/mkfs.btrfs --version | tr v ' '"
printf 'hello\n' >/tmp/hello
$B/bin/mkfs.btrfs -q /dev/vda
mount -t btrfs -o compress=zstd /dev/vda /run/m
cp /tmp/hello "/run/m/A file.txt"; mkdir /run/m/dir
umount /run/m
mount -t btrfs -o ro /dev/vda /run/m
cmp /tmp/hello "/run/m/A file.txt"
umount /run/m
$B/bin/btrfs check /dev/vda >/tmp/check 2>&1 || { cat /tmp/check; exit 1; }
[ -x $B/bin/btrfs-convert ]
echo "SMOKE-OK btrfs: mkfs.btrfs, written by the kernel, btrfs check clean"
