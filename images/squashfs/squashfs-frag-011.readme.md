# squashfs-frag-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-011: Flag ALWAYS_FRAG (bit 5, 0x0020) set: a file larger than one block stores its tail in a fragment.
A reader with the mistake does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
