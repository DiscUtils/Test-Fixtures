# lvm-inv-label-002

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes the first label it meets, in sector 0, without comparing its sector number: it leads to an older text where lv0 and lv1 have each other's extents. The driver ignores it and takes the label in sector 1.
