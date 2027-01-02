# Linux 2.4, which knows no attributes, deletes a file that has one and gives its number to a new file
. $(dirname "$0")/lib.sh
mk 64M --format 3.6 -s 513 -u 7a0b0000-0000-4000-8000-000000000013
linux612 'mkdir -p /run/m
mount -t reiserfs -o noatime,user_xattr /dev/vda /run/m
cd /run/m
mkdir -p cases/REISERFS-VAL-XATTR-013
cd cases/REISERFS-VAL-XATTR-013
for n in first-file victim-file last-file; do head -c 50 /dev/zero | tr "\0" v >$n; setfattr -n user.owner -v "of $n" $n; done
cd /
umount /run/m'
machine 2.4 <<'J'
mount @D1 /m reiserfs -
rm /m/cases/REISERFS-VAL-XATTR-013/victim-file
fill /m/cases/REISERFS-VAL-XATTR-013/newcomer-file 30 n
umount /m
J
