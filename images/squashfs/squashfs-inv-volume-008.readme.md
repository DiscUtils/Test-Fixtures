# squashfs-inv-volume-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-008: bytes raw:1004 0c80591b00005a1b00005b1b0000; bytes raw:996 ec03000000000000; set sb id_table_start=4294968292. the low half names another index word. The mistake it shows: keeps 32 bits of the position: the files have other owners. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-008 (the id index (SQUASHFS_ID_BLOCK_BYTES(ids) bytes at id_table_start) ends exactly at the next table start: the xattr table start (xattr_table_start in the xattr id header) when xattr_id_table_start is set, else bytes_used (super.c:362-383, id.c:81)): bytes raw:1004 0c80591b00005a1b00005b1b0000; bytes raw:996 ec03000000000000; set sb id_table_start=4294968292. the low half names another index word.
A reader with the mistake keeps 32 bits of the position: the files have other owners.
On this image `positions-32` (other data) of `wrongreaders.py` differs from Linux.
