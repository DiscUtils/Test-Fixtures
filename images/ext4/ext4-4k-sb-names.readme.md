# ext4-4k-sb-names

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Superblock strings that fill their field: the 16-byte volume name `0123456789abcdef` with no terminator and a 64-byte last-mounted path of non-ASCII (valid UTF-8) characters with no terminator, set with tune2fs -M after the build's mounts, which would otherwise rewrite it. The filesystem UUID is all zero (tune2fs -U clear, again last), which is why the volume has no metadata_csum. The volume name holds ASCII only, so the non-ASCII label of EXT4-SB-064 is not here: its rule asks for the exact ASCII label of EXT4-SB-011 on the same field.
