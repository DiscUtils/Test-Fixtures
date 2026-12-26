# squashfs-inv-volume-027

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 307 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-027: set sb root_inode=9760. the offset is that of the inode of z, counted from the block before. The mistake it shows: takes the table for one run of bytes: the root has the names of z.

Break of SQUASHFS-INV-VOLUME-027 (The offset within its metadata block of the superblock root_inode reference (low 16 bits) is below 8192 (a metadata block holds at most 8192 uncompressed bytes)): set sb root_inode=9760. the offset is that of the inode of z, counted from the block before.
A reader with the mistake takes the table for one run of bytes: the root has the names of z.
On this image `offset-carries-on` (other data) of `wrongreaders.py` differs from Linux.
