# squashfs-inv-directory-005-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-005 (A directory inode's file_size equals 3 plus the bytes of its headers, entries and names in the directory table (an empty directory has file_size 3); the listing ends exactly at that size.): set inode:/ file_size=400.
A reader with the mistake gives no names at all, where Linux gives those that are there.
On this image `listing-all-or-none` (other data) of `wrongreaders.py` differs from Linux.
