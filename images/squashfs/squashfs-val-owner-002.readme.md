# squashfs-val-owner-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2049 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-OWNER-002: no_ids = 2049 (spills into a second metadata block): two index words.
A reader with the mistake looks for all ids in the first metadata block: the owner of index 2048 fails.
On this image `ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
