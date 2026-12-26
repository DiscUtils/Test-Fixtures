# lvm-inv-label-005

**Facts** (generated from the build log and the tally): a 64 MiB image.

Passes over the label in sector 0, whose id is not LABELONE, and takes the one in sector 1: that leads to the text the disk had before, where lv0 and lv1 have each other's extents. The driver takes any sector with the type LVM2 001.
