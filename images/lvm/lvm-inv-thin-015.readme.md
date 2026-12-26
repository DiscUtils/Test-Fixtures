# lvm-inv-thin-015

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes a mapping leaf that names another block as its own place: thin1 reads as thin2. The driver refuses the pool, as thin_check finds the node.
