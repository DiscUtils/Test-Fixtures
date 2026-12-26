# squashfs-inv-volume-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-006: bytes raw:988 b8800200a4010000000000ca9a3b01000000000000000000000064000000b40000000200a4010000000000ca9a3b02000000000000000000000000000000640000000900a4010000000000ca9a3b0300000000000000000000003c0000; set sb inode_table_start=988. another inode table is at the place that is named. The mistake it shows: reads the inodes behind the other tables: f has the data of g, and g that of f.

Break of SQUASHFS-INV-VOLUME-006 (inode_table_start is below directory_table_start): bytes raw:988 b8800200a4010000000000ca9a3b01000000000000000000000064000000b40000000200a4010000000000ca9a3b02000000000000000000000000000000640000000900a4010000000000ca9a3b0300000000000000000000003c0000; set sb inode_table_start=988. another inode table is at the place that is named.
A reader with the mistake reads the inodes behind the other tables: f has the data of g, and g that of f.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
