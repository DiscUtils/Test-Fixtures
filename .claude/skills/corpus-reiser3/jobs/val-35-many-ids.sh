# A 3.5 volume with owners and link counts above 32767, and with an object-id map that is long enough to lie over the place of a 3.6 label
. $(dirname "$0")/lib.sh
mk 64M --format 3.5
machine 2.2 <<'J'
mount @D1 /m reiserfs -
mkdir /m/cases
case REISERFS-VAL-SUPER-023
many @ file-name-number- 60
rmodd @ file-name-number- 60
fill @/content-file-long-name 100 k
case REISERFS-VAL-STAT-008
fill @/file-of-large-owner 7 o
chown @/file-of-large-owner 40000 50000
fill @/file-with-many-links 10 l
links @/file-with-many-links @ link-name-number- 33000
umount /m
J
