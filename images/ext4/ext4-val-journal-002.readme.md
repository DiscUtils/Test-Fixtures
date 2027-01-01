# ext4-val-journal-002

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

The plain no-journal volume: `mkfs.ext4 -O ^has_journal` with the default profile otherwise, mounted once to make the case folder and unmounted cleanly. The tally finds `has_journal` clear; mke2fs dropped `orphan_file` itself, as the facts paragraph's feature list shows. The tune2fs route to the same state was not built.
