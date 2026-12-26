# squashfs-name-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-NAME-006: Stored '.' and '..' entry names in a directory listing (reader-only: the reader synthesises these itself, stored ones are returned verbatim).
A reader with the mistake leaves the stored . and .. out of the listing.
On this image `dots-left-out` (other data) of `wrongreaders.py` differs from Linux.
