# squashfs-xattr-074

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 4 inodes, 1 fragment block, 3 attribute lists.

SQUASHFS-XATTR-074: OOL reference to a value at nonzero offset whose bytes straddle a metadata block boundary.
A reader with the mistake reads a value from one metadata block only: it fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
