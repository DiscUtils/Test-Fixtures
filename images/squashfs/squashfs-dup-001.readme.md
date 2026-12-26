# squashfs-dup-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, an export table.

SQUASHFS-DUP-001: Two files with identical content larger than a block: second inode's start_block and block list point at the first file's blocks (shared data blocks); SQUASHFS-DUP-005: Superblock flag DUPLICATE (bit 6, 0x0040) set on an image with deduplicated files; the reader ignores the flag.
A reader with the mistake of SQUASHFS-DUP-001 looks for each file's blocks behind those of the file before: the second copy reads other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DUP-005 looks for each file's blocks behind those of the file before: the second copy reads other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
