# squashfs-sb-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-012: flags bit 7 (EXPORT, mask 0x0080) set: an export (inode lookup) table is present and lookup_table_start is a real offset.
A reader with the mistake counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
