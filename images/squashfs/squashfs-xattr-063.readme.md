# squashfs-xattr-063

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, 2 attribute lists.

SQUASHFS-XATTR-063: Same xattrs in a different order on two inodes (not deduplicated by the writers; separate id entries).
A reader with the mistake counts the lists from 1: the files fail.
On this image `xattr-ids-from-one` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
