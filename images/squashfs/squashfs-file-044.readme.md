# squashfs-file-044

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, an export table.

SQUASHFS-FILE-044: Files aligned by the align(value) action (e.g. align(4K)@true, -b 4096 or larger): zero padding sits between a file's data blocks and the next, so a file's blocks start at aligned image offsets and the data area is not contiguous; the inode start_block and block-list sizes alone locate the data.
A reader with the mistake looks for each file's blocks behind those of the file before: reads the padding between them.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
