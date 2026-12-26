# lvm-inv-seg-004

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes the newest text, in the first area, although a striped volume has a stripe_count of 0: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
