# ext4-val-4k-journal-dev

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

A volume whose journal lives on a second file, `ext4-val-4k-journal-dev-img1.dd`: an 8 MiB external journal device with 4 KiB blocks and metadata_csum, whose journal superblock lists this volume's UUID as its one user. The volume's superblock has no journal inode; it names the device by UUID and by device number, which the driver rewrote to the build VM's second disk (0xfd10) when it mounted with `journal_path=`. A reader has to open both files to replay or write the journal.
