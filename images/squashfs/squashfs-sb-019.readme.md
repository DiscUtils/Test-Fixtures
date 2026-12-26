# squashfs-sb-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block.

SQUASHFS-SB-019: flags = 0x0000 (no bit set): no table is flagged uncompressed or absent; fragments, ids and tables are present per their own fields.
A reader with the mistake takes flags of 0 for a volume without tables: the ends of the files, which are in fragments, are lost.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
