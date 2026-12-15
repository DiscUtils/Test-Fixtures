# ext4-4k-journal-dev-shared

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

Three files: the volume (`-img0`), an 8 MiB external journal device (`-img1`) and a second volume (`-img2`) that mke2fs attached to the same journal device after the driver had written the first. The journal superblock lists two users, the first volume's UUID then the second's. Linux refuses to mount either volume with this journal (it supports one user), so a reader that opens it has to accept or reject a shared journal on its own.
