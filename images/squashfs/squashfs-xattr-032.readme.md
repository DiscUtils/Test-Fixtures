# squashfs-xattr-032

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

SQUASHFS-XATTR-032: identical xattr lists on several inodes share one id (writer deduplicates complete lists).
A reader with the mistake counts the lists from 1: the files fail.
On this image `xattr-ids-from-one` (other data) of `wrongreaders.py` differs from Linux.
