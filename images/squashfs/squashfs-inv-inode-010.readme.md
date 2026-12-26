# squashfs-inv-inode-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-INODE-010: set sb root_inode=4294967456. the low half names the inode of d. The mistake it shows: keeps 32 bits of the reference: the root has the names of d.

Break of SQUASHFS-INV-INODE-010 (Every inode reference (root_inode, a directory header start plus entry offset) is a position in the uncompressed inode stream: a metadata block start relative to inode_table_start and an offset below 8192, landing on the first byte of an inode; the inode and its tail lie inside the inode table): set sb root_inode=4294967456. the low half names the inode of d.
A reader with the mistake keeps 32 bits of the reference: the root has the names of d.
On this image `references-32` (other data) of `wrongreaders.py` differs from Linux.
