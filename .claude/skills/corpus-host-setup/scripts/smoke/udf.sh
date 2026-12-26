# Guest job (run by ../smoke.sh): UDF 2.01 with 2048-byte blocks on /dev/vda, UDF 1.02 with 512-byte blocks on /dev/vdb.
U=$(tool udftools)
uname -r
ver udftools $U/sbin/mkudffs --help
ver udftools $U/bin/udfinfo --help
mount -t devtmpfs dev /dev   # loop devices
grep -qw iso9660 /proc/filesystems
printf 'hello\n' >/tmp/hello
# 2048-byte blocks go through a loop device with that sector size: udfinfo warns when block and sector size differ.
for s in "$(losetup -f --show -b 2048 /dev/vda) 2048 0x0201" "/dev/vdb 512 0x0102"; do
  set -- $s
  $U/sbin/mkudffs --blocksize=$2 --media-type=hd --udfrev=$3 $1 >/dev/null
  mount -t udf $1 /run/m
  cp /tmp/hello "/run/m/A file.txt"; mkdir /run/m/dir
  umount /run/m
  mount -t udf -o ro $1 /run/m
  cmp /tmp/hello "/run/m/A file.txt"
  umount /run/m
  $U/bin/udfinfo $1 >/tmp/info 2>/tmp/err || { cat /tmp/err; exit 1; }
  [ ! -s /tmp/err ] || { cat /tmp/err; exit 1; }
  grep -q '^integrity=closed' /tmp/info || { cat /tmp/info; exit 1; }
done
echo "SMOKE-OK udf: 2.01/2048 and 1.02/512 written by the kernel, udfinfo clean; iso9660 registered"
