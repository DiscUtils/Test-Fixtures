# squashfs-dir-020

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-020: Entry type field 8 or above (extended type number) in an entry: readdir refuses it (reader-only, no writer).
A reader with the mistake lists an entry of a type that does not exist.
On this image `any-type` (other data) of `wrongreaders.py` differs from Linux.
