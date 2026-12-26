# squashfs-inv-directory-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-007 (A directory's entries are stored in ascending byte order of their names; equal names, which writers can store (SQUASHFS-NAME-010), are adjacent.): set dirent:/a +8:1=0x63. a becomes c: b is no longer found behind it, and c is there twice, not side by side.
A reader with the mistake opens the last of the two names c, which is another file than the first.
On this image `last-match` (other data) of `wrongreaders.py` differs from Linux.
