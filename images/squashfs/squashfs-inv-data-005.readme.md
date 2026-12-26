# squashfs-inv-data-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 2 fragment blocks, an export table.

Break of SQUASHFS-INV-DATA-005 (A file's fragment offset plus its tail size (file_size mod block_size) stays inside the (uncompressed) fragment block): set inode:/a offset=200.
A reader with the mistake reads on behind the fragment block: the end of a is the beginning of b.
On this image `tail-past-fragment` (other data) of `wrongreaders.py` differs from Linux.
