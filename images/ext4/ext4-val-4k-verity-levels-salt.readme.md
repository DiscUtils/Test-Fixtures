# ext4-val-4k-verity-levels-salt

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Verity files at the two sizes where counting the tree goes wrong, exactly one block and exactly 128 blocks, and a SHA-512 file with a 16-byte salt, which is padded to 128 bytes. A reader that computes the tree shape as size/block+1, or pads every salt to 64 bytes, refuses sound files.
