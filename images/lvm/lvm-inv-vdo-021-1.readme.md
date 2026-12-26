# lvm-inv-vdo-021-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

Does not add up the fragment sizes of a compressed block: from the second on its fragments are taken from the next block, where another compressed block stands. The driver fails those reads.
