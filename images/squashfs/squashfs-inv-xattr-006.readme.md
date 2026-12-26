# squashfs-inv-xattr-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-XATTR-006: bytes raw:1089 30800e00000000000000010000000d0000000000000000000000010000000c000000050d00000000000001000000ef0c0000; bytes raw:1065 060400000000000003000000000000004104000000000000; set sb xattr_id_table_start=4294968361. the low half names another header. The mistake it shows: keeps 32 bits of the position: f has the attribute of g, and g that of f. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-XATTR-006 (The superblock xattr_id_table_start, unless it is the invalid sentinel (all ones), lies inside the image (below bytes_used) with room for the 16-byte header): bytes raw:1089 30800e00000000000000010000000d0000000000000000000000010000000c000000050d00000000000001000000ef0c0000; bytes raw:1065 060400000000000003000000000000004104000000000000; set sb xattr_id_table_start=4294968361. the low half names another header.
A reader with the mistake keeps 32 bits of the position: f has the attribute of g, and g that of f.
On this image `positions-32` (other data) of `wrongreaders.py` differs from Linux.
