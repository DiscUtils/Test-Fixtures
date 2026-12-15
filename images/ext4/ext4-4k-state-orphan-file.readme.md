# ext4-4k-state-orphan-file

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, sparse_super; a journal of 1024 blocks.

The orphan file as a crash leaves it on the disk: the tally counts 1103 entries in it (three sized files and 1100 empty ones, all held open and unlinked), more than the 1022 one 4 KiB orphan block holds, so the entries run over more than one orphan block. The journal was checkpointed before the power cut, so the entries are in the orphan file's blocks and not only in the journal; s_last_orphan is 0 and the volume was never unmounted. It is for readers that must read, or replay, an orphan file in use.
