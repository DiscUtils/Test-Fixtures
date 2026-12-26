# ext4-4k-verity-deep-tree

**Facts** (generated from the build log and the tally): a 2 GiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 16384 blocks.

This fixture holds the deepest fs-verity Merkle tree an ext4 file can have: the subject is one hole of 2^34 + 1 bytes, made
verity with SHA-512 and 1024-byte tree blocks, which gives 7 tree levels (16 hashes per block over 16777217 data blocks). The
tree, about 1.07 GiB, is stored past i_size in 23 extent leaves, which is why the image is 2 GiB and its store file holds
about 1.07 GiB of data while the file's data area stays a hole.
