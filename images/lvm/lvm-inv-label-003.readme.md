# lvm-inv-label-003

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes the first label it meets, in sector 0, without its checksum: it leads to an older text where lv0 and lv1 have each other's extents. The driver ignores it and takes the label in sector 1.
