# lvm-inv-pv-021-2

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes a disk's data start of -2048 for one before the disk's beginning and counts from there: other parts of the volumes come out. The driver refuses lv0, which would begin before the disk, and gives such parts for lv1.
