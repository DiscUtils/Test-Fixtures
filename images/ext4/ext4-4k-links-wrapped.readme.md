# ext4-4k-links-wrapped

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One file is known under 65536 names in five directories, made by mke2fs -d from a source tree with that many hard links, so its 16-bit link count wrapped to 0 (EXT4-LINK-008). The source tree needs a host file system without a 65000-link limit: build and replay with CORPUS_WORK_ROOT on a tmpfs that the build VM can see, such as one mounted under /root. The view is large because it lists every name.
