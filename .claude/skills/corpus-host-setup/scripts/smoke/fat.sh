# Guest job (run by ../smoke.sh): FAT12 on /dev/vda, FAT16 on /dev/vdb, both vfat and msdos, the NLS tables, mtools.
D=$(tool dosfstools)/sbin
M=$(tool mtools)/bin
export MTOOLS_SKIP_CHECK=1
uname -r
ver dosfstools $D/mkfs.fat --help
ver dosfstools $D/fsck.fat --help
ver mtools $M/mtools --version
$D/mkfs.fat -F 12 /dev/vda >/dev/null
$D/mkfs.fat -F 16 /dev/vdb >/dev/null
printf 'hello\n' >/tmp/hello
$M/mcopy -i /dev/vdb /tmp/hello "::By mtools.txt"
for o in codepage=437,iocharset=iso8859-1 codepage=850,iocharset=utf8 codepage=932,iocharset=utf8 codepage=437,iocharset=ascii utf8; do
  mount -t vfat -o $o /dev/vdb /run/m
  cmp /tmp/hello "/run/m/By mtools.txt"
  umount /run/m
done
for d in /dev/vda /dev/vdb; do
  mount -t vfat $d /run/m
  cp /tmp/hello "/run/m/A long file name.txt"
  umount /run/m
  mount -t msdos $d /run/m
  cp /tmp/hello /run/m/short.txt
  umount /run/m
  $D/fsck.fat -n $d >/tmp/fsck || { cat /tmp/fsck; exit 1; }
  $M/mtype -i $d "::A long file name.txt" | cmp - /tmp/hello
done
echo "SMOKE-OK fat: FAT12+FAT16, vfat+msdos, codepage 437/850/932, iocharset iso8859-1/utf8/ascii, mtools, fsck.fat -n clean"
