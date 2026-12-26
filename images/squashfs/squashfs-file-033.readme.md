# squashfs-file-033

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-FILE-033: File at block_size 128 KiB whose block list is long enough (2050 words, over 2048 = SQUASHFS_META_INDEXES) that the reader's fill_meta_index builds a metadata index for it.
A reader with the mistake reads a structure from one metadata block only: the block list breaks off.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
