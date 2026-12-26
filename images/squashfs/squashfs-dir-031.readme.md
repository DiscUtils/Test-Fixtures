# squashfs-dir-031

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 306 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-031: One image mixing basic and extended directory inodes (mksquashfs extended only for more than 256 entries, a listing of 8192 bytes or more, or xattrs).
A reader with the mistake knows the basic types only: the large folder fails, the small one reads.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
