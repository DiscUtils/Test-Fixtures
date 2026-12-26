# lvm-inv-label-009-1

**Facts** (generated from the build log and the tally): a 64 MiB image.

The label header puts the rest of the label further back than byte 32, and there a second one leads to an older text, in which lv0 and lv1 have each other's extents. The driver follows it, too. Looks for the header at byte 32, its usual place, and shows the newer text's volumes.
