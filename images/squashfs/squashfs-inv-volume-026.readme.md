# squashfs-inv-volume-026

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-026: set sb root_inode=ref:inode:/t. the inode is that of a file whose fields, read as a folder's, are the listing of d. The mistake it shows: takes the file's inode for a folder's: the root holds the names of d.

Break of SQUASHFS-INV-VOLUME-026 (The superblock root_inode reference names a directory inode (inode_type 1 or 8)): set sb root_inode=ref:inode:/t. the inode is that of a file whose fields, read as a folder's, are the listing of d.
A reader with the mistake takes the file's inode for a folder's: the root holds the names of d.
On this image `root-any-type` (other data) of `wrongreaders.py` differs from Linux.
