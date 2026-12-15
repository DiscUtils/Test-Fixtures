# ext4-4k-fast-commit-tune2fs-crash

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A volume that got the fast_commit compat flag from tune2fs after mkfs, was mounted with data=journal and left by a power cut. The superblock has fast_commit and needs_recovery while the journal superblock features list shows no fast-commit incompat flag, so the fast-commit area is not scanned by a recovery. No fast-commit tags were checked in the area.
