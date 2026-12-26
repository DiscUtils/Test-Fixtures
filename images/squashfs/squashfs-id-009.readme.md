# squashfs-id-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4097 inodes, 1 fragment block, an export table.

SQUASHFS-ID-009: id index words: each is the absolute start of a metadata block, strictly increasing, steps at most 8194; the last word is below id_table_start within 8194.
A reader with the mistake looks for all ids in the first metadata block: owners from index 2048 on fail.
On this image `ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
