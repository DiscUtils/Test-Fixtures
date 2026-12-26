# ext4-4k-encrypt-contents

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted directory with a v2 policy of 512-byte data units (log2_data_unit_size 9) and a 5000-byte file. Without the keys it shows no-key names; ext4-4k-encrypt-contents-unlocked reads the same image with the key. A reader that ignores the data unit size gets only the first 512 bytes of each block right.
