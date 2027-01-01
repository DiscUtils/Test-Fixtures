# squashfs-grd-dir-027

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 901 inodes, 1 fragment block, an export table.

Break of SQUASHFS-GRD-DIR-027 (An extended directory inode's i_count is not greater than the number of index entries stored after its fixed part.): set inode:/ i_count=+1.
A reader with the mistake leaves out the 84 names that cannot be opened, and gives no error.
On this image `failed-names-left-out` (other data) of `wrongreaders.py` differs from Linux.
