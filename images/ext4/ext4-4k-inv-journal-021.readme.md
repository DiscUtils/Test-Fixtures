# ext4-4k-inv-journal-021

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-021: the low byte of the metadata_csum journal device's superblock s_checksum (superblock byte 1024 + 1020) set to 0x5a (0xa5 when it already was 0x5a); nothing recomputes it. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-021: the low byte of the metadata_csum journal device's superblock s_checksum (superblock byte 1024 + 1020) set to 0x5a by a host step (tools/corpus/common/poke.py); nothing recomputes it. The view mounts with `noload`, so the journal is not opened; e2fsck run with `-j` on the device reports the checksum mismatch (PR_0_EXT_JOURNAL_SUPER_CSUM_INVALID) and fixes it.
