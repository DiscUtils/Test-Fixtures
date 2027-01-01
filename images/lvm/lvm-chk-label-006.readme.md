# lvm-chk-label-006

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes the first label it meets, in sector 0, without a look at its type: it leads to an older text where lv0 and lv1 have each other's extents. The driver goes on to the label in sector 1.
