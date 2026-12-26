# ext4-4k-rev0

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks; features none; no journal.

The superblock revision level is 0 (GOOD_OLD_REV), made with mke2fs `-E revision=0` (mke2fs 1.47.4 refuses `-r 0`) and `-I 128`, since revision 0 implies 128-byte inodes. The tally shows no metadata_csum, resize_inode or has_journal, so reserved inodes 3 to 10 are plain zero records. The volume was mounted once by the driver and unmounted clean.
