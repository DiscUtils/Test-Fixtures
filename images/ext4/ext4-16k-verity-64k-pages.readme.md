# ext4-16k-verity-64k-pages

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 16 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

EXT4-VERITY-010: a verity file whose Merkle tree blocks are 16384 bytes, the filesystem block size. The tree block size is limited to the page size, so FS_IOC_ENABLE_VERITY runs in an arm64 guest with 64 KiB pages: v7.3 cross-built with CONFIG_ARM64_64K_PAGES (corpus-ext4-setup setup-arm64-kernel.sh), booted in qemu-system-aarch64 with the static oldinit as its only userspace (vm/oldvm.sh). The file's data was written by the x86 v7.3 build VM beforehand. The 4 KiB-page v7.3 reader refuses to open the file (EINVAL, open.c:83-84), so the view has no content for it.
