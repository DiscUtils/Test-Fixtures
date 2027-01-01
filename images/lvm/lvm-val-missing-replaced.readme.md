# lvm-val-missing-replaced

**Facts** (generated from the build log and the tally): a 200 MiB image.

Volumes that lost a disk. One raid1 has error segments in place of the lost leg and reads from the other; a dirty raid5 without one image can't be trusted, and the driver refuses it.
