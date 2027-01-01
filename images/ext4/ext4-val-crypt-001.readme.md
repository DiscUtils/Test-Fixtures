# ext4-val-crypt-001

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted folder with a policy of version 1, and in it a file of 5000 bytes, a folder and a link. The disk is read without the key. The names have the spelling of each reader, and the content of the file is an error; the encrypted bytes are not its content.
