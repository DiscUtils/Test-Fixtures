# squashfs-xattr-065

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block, 2 attribute lists.

SQUASHFS-XATTR-065: Id entry xattr ref with nonzero offset in a kv block (several sets packed in one metadata block).
A reader with the mistake counts the lists from 1: another file's attributes.
On this image `xattr-ids-from-one` (other data) of `wrongreaders.py` differs from Linux.
