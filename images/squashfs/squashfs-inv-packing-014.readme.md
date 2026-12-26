# squashfs-inv-packing-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 313 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-PACKING-014 (A metadata reference (block start, in-block offset) from which at least one byte is read addresses a readable metadata block: the in-block offset is below 8192 and below the decompressed length of the block. Exception: the listing reference of an empty directory (file_size 3, SQUASHFS-DIR-026) holds the writer's current position and is never read.): set dirent:/d offset=9952. the reference of a folder's entry, not of the root's listing.
A reader with the mistake takes the table for one run of bytes: the folder d is the folder z.
On this image `offset-carries-on` (other data) of `wrongreaders.py` differs from Linux.
