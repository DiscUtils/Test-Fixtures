# lvm-inv-vdo-020-2

**Facts** (generated from the build log and the tally): a 4 GiB image.

An entry of the block map has the state 'unmapped' and names the block of another part. Goes by the number: the block reads as that part. The driver fails the read.
