# ext4-val-4k-verity

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Files with fs-verity enabled by the kernel (FS_IOC_ENABLE_VERITY), one per case under `/cases/EXT4-VERITY-<n>/subject`: 100-byte, 40960-byte, 70000-byte, 131072-byte and 600000-byte files, an empty file, and sparse files of 100 MiB and 16 MiB. Further files use SHA-512, 1024 and 2048-byte tree blocks, a 16-byte and a 32-byte salt, a file with leading and trailing holes, and a fallocated file never written. `"Volume with file verification enabled but no verified file"` has only the feature bit as a volume state and its folder holds no verity file. No signed descriptors: fsop.py has no signature option.
