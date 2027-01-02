# Names longer than 255 bytes, which the 3.5 driver of Linux 2.2 takes
. $(dirname "$0")/lib.sh
mk 64M --format 3.5
n=$(printf 'n%.0s' $(seq 300)); m=$(printf 'm%.0s' $(seq 2000))
machine 2.2 <<J
mount @D1 /m reiserfs -
fill /m/a 5 1
fill /m/bb 6 2
fill /m/$n 30 L
fill /m/$m 31 M
mkdir /m/d
fill /m/d/content-of-five-thousand-bytes 5000 c
umount /m
J
