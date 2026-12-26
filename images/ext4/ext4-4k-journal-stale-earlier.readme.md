# ext4-4k-journal-stale-earlier

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A checksum v3 journal with a valid transaction for file v and, after it at the next sequence, a transaction for file a of an earlier journal: commit time zero and every checksum (tag, descriptor tail, commit block) and the descriptor's UUID those of another journal UUID. The log ends there and a keeps its bytes.
