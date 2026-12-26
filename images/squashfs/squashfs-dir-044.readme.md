# squashfs-dir-044

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-044: Directory entry type field disagrees with the target inode's real type (reader-only field-edit).
A reader with the mistake takes the entry's word for the object: a folder is shown as a file, or fails.
On this image `type-from-entry` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
