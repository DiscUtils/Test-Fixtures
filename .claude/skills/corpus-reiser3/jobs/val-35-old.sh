# A 3.5 volume by the 3.5 driver of 2001: reiserfs 3.5.34 in Linux 2.2.19
. $(dirname "$0")/lib.sh
mk 64M --format 3.5
machine 2.2 <<'J'
mount @D1 /m reiserfs -
mkdir /m/folder-with-a-long-name
fill /m/folder-with-a-long-name/five-thousand-bytes-a 5000 a
fill /m/three-hundred-thousand-of-b 300000 b
fill /m/file-with-hole-in-it 0 h
write /m/file-with-hole-in-it 100000 50 h
symlink folder-with-a-long-name /m/symbolic-link-to-folder
mkdir /m/cases
case REISERFS-VAL-STAT-001
fill @/file-of-20-bytes 20 a
fill @/file-of-5000-bytes 5000 b
fill @/file-of-12345-bytes 12345 c
chown @/file-of-5000-bytes 1000 2000
case REISERFS-VAL-STAT-011
fill @/small-file-of-20-bytes 20 x
fill @/small-file-of-7-bytes 7 y
symlink small-file-of-20-bytes @/symbolic-link-to-small-file
case REISERFS-VAL-TAIL-005
fill @/unpadded-file-of-7 7 p
fill @/unpadded-file-of-13 13 q
fill @/unpadded-file-of-101 101 r
case REISERFS-VAL-SPECIAL-002
mknod @/char-device-5-1 20644 5 1
mknod @/block-device-22-64 60644 22 64
mknod @/fifo-without-number 10644 0 0
fill @/regular-file-of-5000-bytes 5000 e
case REISERFS-VAL-FILE-006
fill @/extend-from-tail-in-block 20 t
truncate @/extend-from-tail-in-block 3000
fill @/extend-from-tail-past-block 20 u
truncate @/extend-from-tail-past-block 20000
fill @/extend-from-blocks-file 8192 v
truncate @/extend-from-blocks-file 50000
create @/extend-from-empty-file
truncate @/extend-from-empty-file 10000
case REISERFS-VAL-DIR-009
fill @/first-long-file-name 6 f
mkdir @/empty-directory-name
mkdir @/folder-with-long-names
fill @/folder-with-long-names/abc 3 1
fill @/folder-with-long-names/abcde 5 2
fill @/folder-with-long-names/nine-char 9 3
fill @/folder-with-long-names/seventeen-chars-x 17 4
case REISERFS-VAL-DIR-010
fill @/a 5 1
fill @/bb 6 2
mkdir @/d
fill @/d/c 5000 3
umount /m
J
