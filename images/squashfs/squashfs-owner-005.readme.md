# squashfs-owner-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2050 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-005: id table with more than 2048 entries (2049 ids: index 2048 sits in the second metadata block at offset 0).
A reader with the mistake looks for all ids in the first metadata block: the owner of index 2048 fails.
On this image `ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
