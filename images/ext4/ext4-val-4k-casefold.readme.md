# ext4-val-4k-casefold

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Casefolded directories on a volume whose superblock encoding is utf8-12.1 with encoding flags 0 (the tally reports sb.character_encoding utf8-12.1). Each case folder holds a directory flagged casefold while still empty by the driver (chattr +F): one that grew to an htree, and ones with names that fold to different lengths, Hangul syllables, 4-byte sequences, a code point unassigned in 12.1.0 and a 255-byte name. One directory carries two names that are not valid UTF-8, written by overwriting name bytes in the directory block with debugfs; its block checksum was recomputed by a later debugfs link and unlink.
