# squashfs-inv-data-002-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 8192-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-002 (A data block decompresses (or is stored) to exactly the size the file layout expects: block_size for a full block, the remainder for the last block): set inode:/f file_size=4500. a file of 5000 bytes, cut to 4500: both take two pages.
A reader with the mistake gives all 5000 bytes of the block, 500 more than the file has.
On this image `whole-last-block` (other data) of `wrongreaders.py` differs from Linux.
