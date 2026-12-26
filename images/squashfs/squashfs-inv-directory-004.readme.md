# squashfs-inv-directory-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 328 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-004 (The start_block and offset of a directory inode with at least one entry (file_size above 3) locate its listing: start_block is the offset of a metadata block inside the directory table and offset (0 to 8191) lies inside that block's uncompressed data; in an empty directory the pair is the writer's current position and may name no block (SQUASHFS-DIR-026).): set inode:/d offset=9096.
A reader with the mistake takes the table for one run of bytes: d has the names of e.
On this image `offset-carries-on` (other data) of `wrongreaders.py` differs from Linux.
