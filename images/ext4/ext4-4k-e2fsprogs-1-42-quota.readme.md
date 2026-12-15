# ext4-4k-e2fsprogs-1-42-quota

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, quota, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

An old form of the quota feature. quotacheck (vfsv1) wrote aquota.user and aquota.group into the root directory, and then tune2fs 1.42.4 ran `-O quota` over them. That tune2fs reused the two visible files, so the superblock's user and group quota inode fields point at them (inodes 14 and 15), not at the reserved inodes 3 and 4. Current drivers and checkers accept only 3 and 4, so this image tests how a reader handles quota inode numbers that point at ordinary files.
