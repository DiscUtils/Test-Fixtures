# ext4-chk-super-025

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-CHK-SUPER-025: s_encryption_level (superblock byte 374) set to 1 on a fresh volume with the encrypt feature; debugfs set_super_value recomputes the superblock checksum. The mistake it shows: A reader that ignores s_encryption_level mounts and lists a volume whose encryption layout level it does not know, where the kernel refuses the mount (EINVAL, "Unsupported encryption level 1").

The unknown-version check of the superblock's encryption level (EXT4-CHK-SUPER-025): a fresh volume with the encrypt feature whose s_encryption_level is 1, superblock checksum right. Linux refuses the mount ('Unsupported encryption level 1'); e2fsprogs never reads the field.
