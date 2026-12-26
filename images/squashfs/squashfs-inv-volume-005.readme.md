# squashfs-inv-volume-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-005: bytes raw:988 30800300000000000000020000002000000002000000660000ffff0200000067400001000200000070780002000200000071; set sb directory_table_start=988. another listing is at the place that is named. The mistake it shows: reads the listing behind the other tables: f is g, and g is f. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-005 (directory_table_start is not beyond the next table start (fragment, export, id or xattr table, else bytes_used)): bytes raw:988 30800300000000000000020000002000000002000000660000ffff0200000067400001000200000070780002000200000071; set sb directory_table_start=988. another listing is at the place that is named.
A reader with the mistake reads the listing behind the other tables: f is g, and g is f.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
