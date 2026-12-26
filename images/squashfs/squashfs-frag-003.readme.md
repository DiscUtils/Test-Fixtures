# squashfs-frag-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-003: One fragment block: fragments=1, one 16-byte entry in one metadata block, one index pointer.
A reader with the mistake does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
