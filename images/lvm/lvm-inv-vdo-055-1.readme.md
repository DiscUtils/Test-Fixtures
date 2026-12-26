# lvm-inv-vdo-055-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

An entry in the block map's tree names a block of the deduplication index, outside the slabs, and a page with the entries of another part lies there: the beginning of the volume reads as that part. The driver fails the reads and goes read-only.
