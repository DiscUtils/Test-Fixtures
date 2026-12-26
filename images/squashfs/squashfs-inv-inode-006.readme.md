# squashfs-inv-inode-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-INODE-006: bytes raw:895 20800100ed010000000000ca9a3b010000000000000002000000a000000008000000; set sb root_inode=37289984. the reference names a block behind bytes_used. The mistake it shows: reads a root inode from behind the volume: the root has the names of d.

Break of SQUASHFS-INV-INODE-006 (The inode that the superblock root_inode reference names has its base header and type-specific body wholly inside the inode table (the metadata reads succeed)): bytes raw:895 20800100ed010000000000ca9a3b010000000000000002000000a000000008000000; set sb root_inode=37289984. the reference names a block behind bytes_used.
A reader with the mistake reads a root inode from behind the volume: the root has the names of d.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
