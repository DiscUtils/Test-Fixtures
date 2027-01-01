# squashfs-val-super-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 261 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SUPER-005: root inode reference with nonzero metadata block start and offset (root written last, as mksquashfs does; offset up to 8191).
A reader with the mistake looks for the root in the table's first metadata block: another object, or none.
On this image `root-in-first-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
