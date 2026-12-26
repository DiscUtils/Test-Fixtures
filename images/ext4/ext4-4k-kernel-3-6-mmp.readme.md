# ext4-4k-kernel-3-6-mmp

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: an MMP volume mounted by the v3.6 kernel and remounted read-only; after its update interval kmmpd sees the
read-only flag, warns and stops without writing the clean sequence, so the unmounted volume keeps the running sequence 2 in its
MMP block (EXT4-MMP-006; v4.18 and later write EXT4_MMP_SEQ_CLEAN). The build waits 12 seconds after the remount so kmmpd notices
before the unmount stops it, and expects the kernel's warning. The node name is the build VM's host name: EXT4-MMP-008 (the OS name
there) needs a v3.0 or v3.1 kernel.
