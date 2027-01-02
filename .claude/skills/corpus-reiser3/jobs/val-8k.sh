# Blocks of 8192 bytes, which Linux takes only where a memory page is as large: 6.12 for ARM with pages of 64 KiB
. $(dirname "$0")/lib.sh
mk 16M --format 3.6 -b 8192 -s 513 -u 7a0b0000-0000-4000-8000-000000000014
machine arm64 <<J
mount @D1 /m reiserfs -
fill /m/a.txt 100 a
fill /m/big.bin 700001 b
symlink big.bin /m/link
mkdir /m/d
$(for i in $(seq 0 59); do echo "fill /m/d/f$(printf %02d $i) $((i * 37)) d"; done)
umount /m
J
