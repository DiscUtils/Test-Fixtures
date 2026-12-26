# squashfs-inv-directory-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 423 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-012 (All entries of one header run reference inodes in the inode metadata block named by the run's start_block.): set dirhdr:/d:0 start_block=73730. 65536 is added to the place of the second block, so that no block is there.
A reader with the mistake keeps 16 bits of the block: the names of d are files of e.
On this image `references-32` (other data) of `wrongreaders.py` differs from Linux.
