# An item of a 3.5 file whose place is just below 4 GiB, so that its end is past the largest 32-bit offset: sum and place as an overflow leaves them
. $(dirname "$0")/lib.sh
C=REISERFS-GRD-FILE-010
mk 64M --format 3.5
machine 2.2 <<'J'
mount @D1 /m reiserfs -
mkdir /m/cases
case REISERFS-GRD-FILE-010
fill @/control-before-file 100 x
fill @/file-near-four-gib 3420160 p
append @/file-near-four-gib 4145152 q
append @/file-near-four-gib 323584 r
append @/file-near-four-gib 3821568 s
fill @/control-after-file 100 y
umount /m
J
F=/cases/$C/file-near-four-gib
edit head $F indirect 3 k_offset 4294643713 ';' delim $F indirect 3 k_offset 4294643713 ';' stat $F size 4294967295
