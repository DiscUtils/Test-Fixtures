# squashfs-inv-packing-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-PACKING-010 (A data or fragment block's size word has bits 25..31 clear (stored length = bits 0..23, bit 24 = stored uncompressed); a word with any of bits 25..31 set is refused. Exception: a data-block size word of 0 is a sparse block and valid (squashfs_fs.h:113 anchor). That the stored length is at most the block size is a separate check (block.c:351)): bytes raw:96 789ca5d4b115c3200c45d13e5378031b0b81340e12f6fe23c4e9d2e584f7fb57dce6dfe25ae28a6d1fdbefbd8eef59b6163dce6d8fbfdba31e1bea0df6c9fa72c01efa0bf417e83f1f7f6d3efd2e63a9afb037d827eb05fa05fa05fa05f; set frag:0 size=33554619. the block is compressed, so that the bit changes what is read.
A reader with the mistake takes the block for one that is stored as it is: a holds the beginning of the compressed bytes.
On this image `raw-by-high-byte` (other data) of `wrongreaders.py` differs from Linux.
