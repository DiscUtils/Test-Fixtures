# squashfs-inv-volume-008-b2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-008: bytes raw:376 1d800000010061050000006f746865720000010062060000007365636f6e64; set xhdr xattr_table_start=376. xattr_table_start leads into the data of p, where a list for f and g lies: inside the volume and below the index, which is all that is asked of it there; the index of the owners, which should end where the attributes begin, tells. The mistake it shows: does not look at where the index of the owners ends: f has another value. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-008 (the id index (SQUASHFS_ID_BLOCK_BYTES(ids) bytes at id_table_start) ends exactly at the next table start: the xattr table start (xattr_table_start in the xattr id header) when xattr_id_table_start is set, else bytes_used (super.c:362-383, id.c:81)): bytes raw:376 1d800000010061050000006f746865720000010062060000007365636f6e64; set xhdr xattr_table_start=376. xattr_table_start leads into the data of p, where a list for f and g lies: inside the volume and below the index, which is all that is asked of it there; the index of the owners, which should end where the attributes begin, tells.
A reader with the mistake does not look at where the index of the owners ends: f has another value.
On this image `table-ends-any` (other data) of `wrongreaders.py` differs from Linux.
