# ext4-4k-kernel-4-19

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: every mount and file is the v4.19 kernel's (kernel.org tag, Debian buster GCC 8, booted in the build VM). A v1
encryption policy with contents mode 7 and filenames mode 8, Speck128/256-XTS and -CTS, which only v4.18 and v4.19 carried
(context bytes 01 07 08, EXT4-CRYPT-031), covers a directory with a file, a subdirectory and a symlink, made with fsop's
throwaway v1 key added through the keyring. The same mode numbers mean SM4 in current kernels, so v7.3 cannot decrypt the tree
and there is no unlocked twin. A regular file carries PROJINHERIT, which `chattr +P` could set on files up to v5.2
(the removed case "Regular file with the project-inherit flag, from older kernels" (see EXT4-INODE-018)).
