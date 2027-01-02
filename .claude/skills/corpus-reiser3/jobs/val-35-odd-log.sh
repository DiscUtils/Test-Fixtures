# A 3.5 volume with a log that is not of the standard length: Linux 2.6.20 writes it, since the 3.5 driver of Linux 2.2 does not know its magic
. $(dirname "$0")/lib.sh
mk 64M --format 3.5 -s 1000
machine 2.6.20 <<J
mount @D1 /m reiserfs -
$(for i in $(seq -w 1 40); do echo "fill /m/numbered-file-$i 16 n"; done)
$(for i in $(seq -w 2 2 40); do echo "rm /m/numbered-file-$i"; done)
umount /m
J
