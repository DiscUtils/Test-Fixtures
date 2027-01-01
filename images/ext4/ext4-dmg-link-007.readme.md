# ext4-dmg-link-007

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

This disk holds a file with three names whose inode says it has no links left, as an unlink cut short on a volume without a journal leaves it: the inode reached the disk, the folder blocks did not. It replaces an earlier disk that had a journal, on which such a cut is replayed and cannot happen. Linux refuses all three names; e2fsck clears them.
