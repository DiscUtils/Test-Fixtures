# squashfs-file-045

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-FILE-045: Uncompressed last short block with no fragment whose block word 0x01000000|n gives a stored size n larger than the remaining file bytes but not above block_size.
A reader with the mistake takes a last block that is too long for damage: the file fails.
On this image `longer-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
