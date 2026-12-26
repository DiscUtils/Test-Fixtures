# squashfs-inv-volume-008-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-008: bytes raw:996 0c80591b00005a1b00005b1b0000; bytes raw:1010 e403000000000000; set sb id_table_start=1010. the place is inside bytes_used, and the block that the index names lies below it, as it should: only the index's end, which is not where the next table begins, says that it is wrong. The mistake it shows: does not look at where the index ends: the files have other owners. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-008 (the id index (SQUASHFS_ID_BLOCK_BYTES(ids) bytes at id_table_start) ends exactly at the next table start: the xattr table start (xattr_table_start in the xattr id header) when xattr_id_table_start is set, else bytes_used (super.c:362-383, id.c:81)): bytes raw:996 0c80591b00005a1b00005b1b0000; bytes raw:1010 e403000000000000; set sb id_table_start=1010. the place is inside bytes_used, and the block that the index names lies below it, as it should: only the index's end, which is not where the next table begins, says that it is wrong.
A reader with the mistake does not look at where the index ends: the files have other owners.
On this image `table-ends-any` (other data) of `wrongreaders.py` differs from Linux.
