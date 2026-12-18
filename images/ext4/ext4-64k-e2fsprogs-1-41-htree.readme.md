# ext4-64k-e2fsprogs-1-41-htree

**Facts** (generated from the build log and the tally): a 100 GiB image; ext4 with 64 KiB blocks, 128-byte inodes; features dir_index, ext_attr, filetype, large_file, resize_inode, sparse_super; no journal.

EXT4-DIR-020: an htree directory on 64 KiB blocks whose interior node holds the fake entry of rec_len 0 that spans the block, which only e2fsck -D of e2fsprogs 1.41.0 to 1.41.6 writes (e2fsck/rehash.c set_int_node: rec_len = blocksize, 65536 stored as 0). The v7.3 driver made 1.68 million names of 255 bytes in one directory of a 1.41.6-formatted volume, and the 1.41.6 e2fsck -fD rehashed it into a two-level tree (interior node at block 8444). The rehash fills leaves to 80%, so it needs more than 8188 leaves before it writes an interior node: the fixture is large by nature (view 1.7 GB, tally 1.6 GB).
