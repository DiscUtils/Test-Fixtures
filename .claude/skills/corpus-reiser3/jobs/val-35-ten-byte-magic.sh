# reiserfstune makes the log of a 3.5 volume standard and writes 8 bytes of magic over 9
. $(dirname "$0")/lib.sh
mk 128M --format 3.5 -s 9000
machine 2.6.20 <<'J'
mount @D1 /m reiserfs -
fill /m/file-of-five-thousand-bytes 5000 m
fill /m/file-of-forty-bytes 40 n
umount /m
J
yes y | $B/reiserfstune --make-journal-standard $IMG
