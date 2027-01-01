# ext4-val-inode-012

**Facts** (generated from the build log and the tally): a 256 KiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, ext_attr, large_file, resize_inode, sparse_super; no journal.

A volume whose creator OS is Hurd but whose inodes are 256 bytes, which mke2fs does not choose for Hurd by default. The kernel driver wrote a regular file with a user xattr on it, and the tally finds that file's raw i_extra_isize at 0 although the inode has room for the extra fields. It exists to pin how a reader treats extra space on Hurd-creator inodes.
