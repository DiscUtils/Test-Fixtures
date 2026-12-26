# squashfs-diridx-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 259 inodes, an export table.

SQUASHFS-DIRIDX-013: Extended dir inode whose i_count exceeds the index entries present (truncated index, reader-only): kernel keeps the part read and scans linearly.
A reader with the mistake takes an index that breaks off for an error: each lookup fails.
On this image `index-strict` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
