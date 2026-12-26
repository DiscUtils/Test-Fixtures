# lvm-inv-integ-021

**Facts** (generated from the build log and the tally): a 128 MiB image.

Looks for the block at the sector that the journal says, 1, and never finds it: the first block is the older one. The driver fails every read.
