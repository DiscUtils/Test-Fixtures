# squashfs-meta-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 301 inodes, 1 fragment block, an export table, 300 attribute lists.

SQUASHFS-META-024: Image with a compression-options block (inode_table_start = 96 + 2 + options size, not 96) and root inode, directory start_block, export entries, directory index entries and xattr references all non-zero: every metadata reference is relative to its own table start (inode ref and export entries to the inode table, dir start_block and index start_block to the directory table, xattr id and out-of-line refs to the xattr table), so one image shows the table base is not the absolute file offset.
A reader with the mistake looks for every inode in the table's first metadata block: another root, or none.
On this image `inode-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
