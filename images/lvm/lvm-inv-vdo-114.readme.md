# lvm-inv-vdo-114

**Facts** (generated from the build log and the tally): a 4 GiB image.

Finds no page at block 0 and gives zeros for the first 2.7 MiB. The driver fails these reads and goes read-only. The other roots' blocks are no pages either, and the rest of the volume is zeros in the driver, too.
