# A 3.5 volume by Linux 2.2.19 that Linux 2.4.37.11 converts to 3.6 and uses: sourced by the two jobs that use it, with C the case's folder
mk 64M --format 3.5
machine 2.2 <<J
mount @D1 /m reiserfs -
mkdir /m/cases
mkdir /m/cases/$C
mkdir /m/cases/$C/a-directory-with-long-name
$(d=/m/cases/$C/a-directory-with-long-name; echo "fill $d/old-small-file-name 20 s
fill $d/old-f5000-file-name 5000 a
fill $d/old-f12345-file-name 12345 b
symlink old-small-file-name $d/old-symlink-file-name
mknod $d/old-chr-device-5-1 20644 5 1
mknod $d/old-blk-device-22-64 60644 22 64
mknod $d/old-fifo-file-name 10644 0 0
fill $d/old-owner-40000-50000 7 o
chown $d/old-owner-40000-50000 40000 50000")
umount /m
J
machine 2.4 <<J
mount @D1 /m reiserfs conv
mkdir /m/cases/$C/new-directory-long-name
fill /m/cases/$C/new-directory-long-name/new-small-file-name 21 S
fill /m/cases/$C/new-directory-long-name/new-f5000-file-name 5001 A
$(d=/m/cases/$C/a-directory-with-long-name; echo "fill $d/new-file-in-old-directory 22 N
mkdir $d/new-directory-in-old-dir
fill $d/new-directory-in-old-dir/new-inner-file-x 9000 I
mknod $d/new-chr-device-in-old-dir 20644 5 2
append $d/old-f5000-file-name 3000 z
link $d/old-small-file-name /m/cases/$C/new-directory-long-name/new-link-to-old-file")
umount /m
J
