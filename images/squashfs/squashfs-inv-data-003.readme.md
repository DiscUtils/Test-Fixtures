# squashfs-inv-data-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 5 inodes, 1 fragment block.

Break of SQUASHFS-INV-DATA-003 (A regular file inode's fragment field is 0xFFFFFFFF or an index below the superblock fragment count): bytes id:2 60000000000000000010000100000000; set inode:/a fragment=2. fragment 2 of 1.
A reader with the mistake reads on behind the fragment table: four owner numbers are taken for an entry, and a holds the data of s.
On this image `carries-on-anywhere` (other data) of `wrongreaders.py` differs from Linux.
