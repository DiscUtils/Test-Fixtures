# squashfs-inv-directory-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 907 inodes, 1 fragment block, an export table, 1 attribute list.

Break of SQUASHFS-INV-DIRECTORY-015 (A directory index entry's start_block is the offset, relative to directory_table_start, of the directory-table metadata block that holds the listing position its index field names, and lies inside the directory table.): bytes raw:91371 7580000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000000000; set diridx:/d:2 start_block=100090. 65536 is added to the place of another listing, so that no block is there.
A reader with the mistake keeps 16 bits of the block and gets to another listing: a name of d is a file of c.
On this image `references-32` (other data) of `wrongreaders.py` differs from Linux.
