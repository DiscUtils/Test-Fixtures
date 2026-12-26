# xfs-4k-v4-edit-sb-misplaced

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features none; an internal log of 16384 blocks, clean.

The second feature word lies only at offset 204, where the old alignment bug of 64-bit kernels put it, and is zero at its own place, offset 200. Its one feature is ATTR2.

The file has an attribute, and its inode says where the attributes begin, so it reads the same with and without the bit. Linux warns and writes the word to both places at a mount that may write. It works out the features before that, so in this mount the bit does not count.
