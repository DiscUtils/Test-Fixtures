# squashfs-id-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4096 inodes, 1 fragment block, an export table.

SQUASHFS-ID-016: 4096 ids (exactly two full metadata blocks): two index words, second boundary.
A reader with the mistake looks for all ids in the first metadata block: owners from index 2048 on fail.
On this image `ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
