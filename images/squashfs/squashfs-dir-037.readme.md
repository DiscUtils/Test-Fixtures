# squashfs-dir-037

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-037: Root directory with a single child; root listing at directory table offset 0.
A reader with the mistake takes the count field 0 for no entries: the root is empty.
On this image `count-as-is` (other data) of `wrongreaders.py` differs from Linux.
