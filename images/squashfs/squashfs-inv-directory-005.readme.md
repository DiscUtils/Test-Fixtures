# squashfs-inv-directory-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 32 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-005 (A directory inode's file_size equals 3 plus the bytes of its headers, entries and names in the directory table (an empty directory has file_size 3); the listing ends exactly at that size.): set inode:/d file_size=500.
A reader with the mistake ends where file_size says, inside the run: half of the names are missing.
On this image `size-ends-run` (other data) of `wrongreaders.py` differs from Linux.
