# squashfs-xattr-061-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 514 inodes, 513 attribute lists.

SQUASHFS-XATTR-061: xattr table with a single small metadata block versus several blocks [two or more id blocks (513 sets)].
A reader with the mistake looks for every list in the first metadata block: another file's attributes, or none.
On this image `xattr-ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
