# ext4-4k-inv-convert-001

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-CONVERT-001: the sparse_super bit cleared in the primary superblock (debugfs feature ^sparse_super) while the backups and bitmaps keep the sparse layout of the 40 groups. The mistake it shows: A reader that opens the volume but loses or changes an object: only a feature bit differs, and the descriptors, inodes and folders are intact. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-CONVERT-001: the sparse_super bit cleared in the primary superblock (debugfs feature ^sparse_super) while the backups and bitmaps keep the sparse layout of the 40 groups.
