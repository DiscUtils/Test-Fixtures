# squashfs-comp-027

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-COMP-027: xz dictionary_size in 2^n form above 1048576 (2^26), accepted by the kernel.
A reader with the mistake takes the block size for the only dictionary size: refuses the volume.
On this image `dictionary-is-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
