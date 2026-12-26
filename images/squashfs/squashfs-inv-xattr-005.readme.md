# squashfs-inv-xattr-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 3 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-XATTR-005: bytes raw:1065 288a0000010061050000006f746865720000010062060000007365636f6e64e40c00007070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707; set xhdr xattr_table_start=4294968361. the low half names other lists. The mistake it shows: keeps 32 bits of the position: f has another value. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-XATTR-005 (xattr_table_start in the xattr id table header is below the first xattr id index entry): bytes raw:1065 288a0000010061050000006f746865720000010062060000007365636f6e64e40c00007070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707070707; set xhdr xattr_table_start=4294968361. the low half names other lists.
A reader with the mistake keeps 32 bits of the position: f has another value.
On this image `positions-32` (other data) of `wrongreaders.py` differs from Linux.
