# ext4-4k-inv-journal-020

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

Break of EXT4-INV-JOURNAL-020: the external journal device's ext2 magic s_magic (superblock byte 1024 + 56) zeroed by a host step (tools/corpus/common/poke.py), its superblock checksum left stale; the filesystem image is unchanged. The view mounts with `noload`, so the journal is not opened; e2fsck run with `-j` on the device reports "External journal has bad superblock" (PR_0_EXT_JOURNAL_BAD_SUPER) and stops.
