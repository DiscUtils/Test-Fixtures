# ext4-4k-kernel-5-10

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: files written by the v5.10 kernel (Debian buster GCC 8). An xattr `user.é` (name bytes c3 a9) with a 100-byte
value went to the xattr block, whose entry hash v5.10 computed over the name bytes as signed char, the x86 default before v6.2
(EXT4-XATTR-016). A 10-byte inline-data file extended by `truncate -s 4096` kept INLINE_DATA_FL with i_size 4096, above the 60
bytes of inline capacity (EXT4-INLINE-016); current kernels convert or refuse it. the removed case "Attribute block with one old signed-hash entry and one new unsigned-hash entry" (see EXT4-XATTR-016) (a later entry with the unsigned
hash in the same block) needs a second writer kernel and is not built here.
