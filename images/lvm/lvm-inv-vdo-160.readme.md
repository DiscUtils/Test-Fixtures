# lvm-inv-vdo-160

**Facts** (generated from the build log and the tally): a 4 GiB image.

Looks for the block map past the end of the volume and finds none. The driver fails the reads and goes read-only.
