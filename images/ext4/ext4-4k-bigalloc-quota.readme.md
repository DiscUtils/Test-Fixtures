# ext4-4k-bigalloc-quota

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 64 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

A bigalloc volume with a 64 KiB cluster (16 blocks) that also has the quota feature, so the user and group quota inodes 3 and 4 sit in cluster-allocated space. The kernel driver created three files owned by uid 1001 (sizes 4096, 70000 and 0), and the dump shows their block counts as whole clusters (128 and 256 sectors for the first two). It tests quota files and usage records on bigalloc.
