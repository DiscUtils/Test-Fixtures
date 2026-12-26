# lvm-inv-vdo-057-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

Gives zeros under an entry in the block map's tree that names block 0. The driver fails the reads and goes read-only.
