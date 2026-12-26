# squashfs-inode-036

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, an export table.

SQUASHFS-INODE-036: all basic non-directory types packed back to back in one metadata block (symlink 24+n, dev 24, ipc 20 bytes): inodes at unaligned offsets.
A reader with the mistake knows files, folders and links only: the other nodes fail.
On this image `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
