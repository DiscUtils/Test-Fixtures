# squashfs-inv-volume-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 3 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-007: bytes raw:1065 288a0000010061050000006f746865720000010062060000007365636f6e64e40c00007070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707; bytes raw:4468 290400000000000003000000000000002211000000000000; set sb xattr_id_table_start=4468. another header is at the place that is named. The mistake it shows: reads the attributes' header from behind the volume: f has another value. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-007 (xattr_id_table_start, unless it is the 64-bit all-ones sentinel, is below bytes_used): bytes raw:1065 288a0000010061050000006f746865720000010062060000007365636f6e64e40c00007070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707; bytes raw:4468 290400000000000003000000000000002211000000000000; set sb xattr_id_table_start=4468. another header is at the place that is named.
A reader with the mistake reads the attributes' header from behind the volume: f has another value.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
