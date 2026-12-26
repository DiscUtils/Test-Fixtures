# squashfs-file-038

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes.

SQUASHFS-FILE-038: Basic file inode with fragment index 0xFFFFFFFF and a non-zero fragment offset field (the offset is ignored by the reader).
A reader with the mistake takes an offset without a fragment for damage: the file fails.
On this image `offset-without-fragment` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
