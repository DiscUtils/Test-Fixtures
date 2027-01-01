# ext4-chk-crypt-031

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The unknown-flags check of the encryption context (EXT4-CHK-CRYPT-031): the volume of ext4-chk-crypt-027, built by the same steps, with the flags byte of the v1 context of inode 207 (/cases/EXT4-CRYPT-012/subject/qF2YiluoPBVaTaPcxr9oD7EadT2zkc2e) set to 0x80 instead of the version byte. Version and modes stay valid, so a reader that checks only the version accepts the context; Linux refuses the open with EINVAL.
