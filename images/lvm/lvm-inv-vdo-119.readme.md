# lvm-inv-vdo-119

**Facts** (generated from the build log and the tally): a 4 GiB image.

Does not see that a fragment gives fewer than 4096 bytes: the block begins with bytes of another block, and zeros follow. The driver fails the read.
