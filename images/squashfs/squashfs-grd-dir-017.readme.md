# squashfs-grd-dir-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 258 inodes, an export table.

SQUASHFS-GRD-DIR-017: Index entry size field 256..0xFFFFFFFE (size+1 above SQUASHFS_NAME_LEN) (reader-only): scan loop breaks.
A reader with the mistake takes the index entry's size for an error of the folder: each lookup fails.
On this image `index-strict` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
