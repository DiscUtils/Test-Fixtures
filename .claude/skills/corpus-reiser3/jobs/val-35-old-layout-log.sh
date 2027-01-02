# The same layout, used again by Linux 2.2.19 so that an old copy of the superblock in the log lies at byte 65536, where newer volumes have theirs
. $(dirname "$0")/lib.sh
. $(dirname "$0")/old-layout.sh
edit loghead first_unflushed 11
machine 2.2 <<'J'
mount @D1 /m reiserfs -
mkdir /m/second-folder-long-name
fill /m/second-folder-long-name/first-file-in-it 9000 x
many /m/second-folder-long-name file-of-many-with-long-name- 300
umount /m
J
