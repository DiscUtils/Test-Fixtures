# squashfs-inv-directory-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 32 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-002 (A directory entry's size field plus one (the name length) is at most 256 bytes (SQUASHFS_NAME_LEN), so the stored size field is at most 255; a longer stored name is treated as corruption, and a lookup of a name longer than 256 bytes is refused with -ENAMETOOLONG.): set dirent:/d/n100-of-the-long-list size=256.
A reader with the mistake gives a name of 257 bytes: its own and the entries behind it, which are lost.
On this image `name-any-length` (other data) of `wrongreaders.py` differs from Linux.
