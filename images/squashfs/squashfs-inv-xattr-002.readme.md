# squashfs-inv-xattr-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 521 inodes, an export table, 512 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-XATTR-002: set xhdr xattr_ids=512. of 520 lists 512 are counted, one index word less than there is. The mistake it shows: gives the files whose lists are not counted without their attributes. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-XATTR-002 (The xattr id index length SQUASHFS_XATTR_BLOCK_BYTES(xattr_ids) equals bytes_used minus (xattr_id_table_start + 16)): set xhdr xattr_ids=512. of 520 lists 512 are counted, one index word less than there is.
A reader with the mistake gives the files whose lists are not counted without their attributes.
On this image `xattr-missing-is-none` (other data) of `wrongreaders.py` differs from Linux.
