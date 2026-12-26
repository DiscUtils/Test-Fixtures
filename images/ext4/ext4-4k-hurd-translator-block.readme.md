# ext4-4k-hurd-translator-block

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, ext_attr, large_file, resize_inode, sparse_super; no journal.

Hurd-creator volume whose only file owns a translator block: a block of its own holding the translator string, named by the inode's osd1 word and counted in i_blocks.
