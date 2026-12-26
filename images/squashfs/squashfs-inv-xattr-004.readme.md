# squashfs-inv-xattr-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 3 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-XATTR-004: bytes raw:1065 30800e00000000000000010000000d0000000000000000000000010000000c000000050d00000000000001000000ef0c0000; set word:xattr:0 word=4294968361. the low half names another table. The mistake it shows: keeps 32 bits of the position: f has the attribute of g, and g that of f. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-XATTR-004 (The last xattr id index entry lies before xattr_id_table_start and at most SQUASHFS_METADATA_SIZE + 2 bytes from it): bytes raw:1065 30800e00000000000000010000000d0000000000000000000000010000000c000000050d00000000000001000000ef0c0000; set word:xattr:0 word=4294968361. the low half names another table.
A reader with the mistake keeps 32 bits of the position: f has the attribute of g, and g that of f.
On this image `positions-32` (other data) of `wrongreaders.py` differs from Linux.
