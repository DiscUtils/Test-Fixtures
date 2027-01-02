# Guest job (run by ../smoke.sh): one small tree written by each of the five writers, mounted by the kernel, its file compared.
X=$(tool libisoburn)/bin/xorriso; M=$(tool schilytools)/bin/mkisofs; B=$(tool libarchive)/bin/bsdtar
G=$(tool genisoimage)/genisoimage; F=$(tool makefs)/makefs
uname -r
$M --version | grep -qF "mkisofs 3.02 2024/03/18" || { echo "mkisofs is not the one of schilytools 2024-03-21"; exit 1; }
ver libarchive $B --version
$X -version 2>&1 | grep -qF 1.5.8.pl02 || { echo "xorriso does not report 1.5.8.pl02"; exit 1; }
mount -t devtmpfs dev /dev   # the loop devices (init.sh leaves a tmpfs /dev with the disks only)
mkdir -p /tmp/in/dir; cd /tmp
printf 'hello\n' >"in/dir/a long lowercase name.txt"
$X -no_rc -outdev x.iso -rockridge on -map in / -commit 2>/dev/null
$M -quiet -R -o m.iso in
$G -quiet -R -o g.iso in 2>/dev/null
$B --format iso9660 -cf b.iso -C in .
$F -t cd9660 -o rockridge f.iso in >/dev/null
for i in x m g b f; do
  mount -t iso9660 -o ro,loop $i.iso /run/m
  cmp in/dir/a*.txt "/run/m/dir/a long lowercase name.txt"
  umount /run/m
done
echo "SMOKE-OK iso9660: xorriso, mkisofs, genisoimage, bsdtar and makefs, Rock Ridge names mounted by the kernel"
