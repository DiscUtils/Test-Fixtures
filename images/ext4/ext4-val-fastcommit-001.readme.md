# ext4-val-fastcommit-001

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1280 blocks.

The volume has no fast_commit feature, yet its journal superblock carries the fast-commit incompat bit: the build ran a kernel with CONFIG_EXT4_DEBUG (linux 7.3-debug) and mounted with `fc_debug_force`, which turns fast commits on without the feature. Two fsyncs followed and the VM then lost power, so the volume needs recovery. A reader has to decide by the journal's own feature bit, not the volume's, whether the journal holds fast commits.
