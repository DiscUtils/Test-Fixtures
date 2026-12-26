# ext4-64k-e2fsprogs-1-41

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 64 KiB blocks, 128-byte inodes; features dir_index, ext_attr, filetype, large_file, resize_inode, sparse_super; no journal.

Older writer: 64 KiB blocks formatted by mke2fs of e2fsprogs 1.41.0 (before 1.41.7). mke2fs expands lost+found to two blocks
and the second is one unused entry (inode 0) spanning the block, whose 16-bit rec_len stores 65536 as 0 (EXT4-DIR-014); the
current libext2fs encodes it as 65535 with the low bits. The v7.3 driver mounts the volume (its block size needs the build
kernel's transparent huge pages) and created /cases.
