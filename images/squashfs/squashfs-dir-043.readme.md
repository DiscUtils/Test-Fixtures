# squashfs-dir-043

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-043: Directory inode nlink disagrees with the listing (subdirectory count + 2); the reader takes nlink as given (reader-only field-edit).
A reader with the mistake gives every folder two links, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
