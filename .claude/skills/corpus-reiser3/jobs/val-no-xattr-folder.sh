# A 3.6 volume that only Linux 2.4 wrote: it has no hidden folder for attributes
. $(dirname "$0")/lib.sh
mk 12M --format 3.6 -s 513 -u 7a0b0000-0000-4000-8000-000000000016
machine 2.4 <<'J'
mount @D1 /m reiserfs -
fill /m/file-without-attributes 5000 a
mkdir /m/plain-folder
fill /m/plain-folder/file-inside 100 b
umount /m
J
