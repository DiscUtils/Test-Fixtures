# lvm-val-headers-written-1

**Facts** (generated from the build log and the tally): a 100 MiB image.

lvm2 looks for its label in the first four sectors, and this image has a disk for each of them. A reader that only looks at sector 1 misses three of the PVs. The last disk is a PV that no group uses.
