# ext4-4k-inv-journal-009-both

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-009: A dirty checksum v3 journal whose superblock also has the checksum v2 bit, with a valid superblock checksum. The mistake it shows: testing checksum v2 first steps the 16-byte tags by 14, so the tags are misread and a, b and c do not all get their log copies; showing their old bytes as the replayed state is wrong too. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A dirty checksum v3 journal whose superblock also has the checksum v2 bit, with a valid superblock checksum.
