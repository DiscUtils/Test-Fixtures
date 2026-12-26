# squashfs-diridx-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 258 inodes, an export table.

SQUASHFS-DIRIDX-014: Index entries inconsistent with the listing (wrong index or start_block, reader-only): the kernel trusts the index and a lookup can miss.
Linux goes by the broken index and does not find some names. The right answer is all names, which the listing without the index gives.
