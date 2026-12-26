# squashfs-id-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-ID-002: no_ids typical (3 ids: 0, 1000, 2000) in one metadata block: one index word.
A reader with the mistake takes the index for the id: owner 1 or 2 for 1000 or 2000.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
