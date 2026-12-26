# squashfs-symlink-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 257 inodes, an export table, 1 attribute list.

SQUASHFS-SYMLINK-011: extended symlink whose xattr word is split across a metadata block boundary (target ends 2 bytes before it).
A reader with the mistake reads the word behind the target from one metadata block only: the link fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
