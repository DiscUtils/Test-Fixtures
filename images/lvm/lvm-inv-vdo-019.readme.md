# lvm-inv-vdo-019

**Facts** (generated from the build log and the tally): a 6 GiB image.

Takes a block map page that says it is another block: a part of the volume reads as another part. The driver fails the reads and goes read-only.
