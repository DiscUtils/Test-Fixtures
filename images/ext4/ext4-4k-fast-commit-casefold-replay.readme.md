# ext4-4k-fast-commit-casefold-replay

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume with a casefolded directory (casefold flag on its inode, checkpointed to disk, then one more full commit so that the journal superblock carries the fast-commit flag), left by a power cut so that the dirty log is not replayed. The fast-commit area holds three commits in successive blocks: a CREAT for Foo, a LINK for Bar and an UNLINK for Foo (removed as FOO, but the tag carries the spelling Foo). The name-spelling variant that differs from the stored dirent is not present: no step here can drop the dentry cache.
