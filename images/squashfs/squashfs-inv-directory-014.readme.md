# squashfs-inv-directory-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 901 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-014 (An extended directory inode's i_count is not greater than the number of index entries stored after its fixed part.): set inode:/ i_count=+1.
Judged: no reader is named: one that leaves out the names that cannot be opened, which hides an error that Linux gives, and shows no wrong data.
