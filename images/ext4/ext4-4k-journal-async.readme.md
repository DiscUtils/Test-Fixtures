# ext4-4k-journal-async

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A default volume mounted with `journal_async_commit,data=writeback`, with one file written and one full commit forced by `sync -f`, then unmounted cleanly. It exists for the journal superblock's ASYNC_COMMIT incompat feature, which the journal gets only when the first commit rewrites its superblock; the tally finds `jsb.feature.journal_async_commit` on the image.
