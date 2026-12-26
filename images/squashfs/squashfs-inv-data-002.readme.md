# squashfs-inv-data-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-002 (A data block decompresses (or is stored) to exactly the size the file layout expects: block_size for a full block, the remainder for the last block): set inode:/f block_list[0]=0x01000200.
A reader with the mistake fills the short block up with zeros and reads the second block 3584 bytes too early.
On this image `short-block-padded` (other data) of `wrongreaders.py` differs from Linux.
