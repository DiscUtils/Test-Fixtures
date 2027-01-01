# ext4-val-4k-encrypt

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Encrypted directories made by the driver under keys that are not on the image: v1 and v2 policies (28- and 40-byte contexts), the four filename pad settings, regular files, symlinks (fast and slow), special files, sparse and preallocated files, an htree directory, an encrypted lost+found, and empty directories whose policy names modes the build kernel lacks (AES-128, Adiantum, HCTR2). It is observed without keys; the `-unlocked` twin shares the image and reads it with the keys. The volume is mounted `nodelalloc` during the build (the design's mount option).
