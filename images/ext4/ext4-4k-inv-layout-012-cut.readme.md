# ext4-4k-inv-layout-012-cut

**Facts** (generated from the build log and the tally): a 12 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-012: the image file is cut from 12 MiB to 5 MiB, superblock untouched; the file near lies before the cut, far (128 KiB, at 6 MiB) past it. The mistake it shows: A program with the mistake: one that opens the volume returns zeros or a short file for blocks past the end of the image, without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-012: the image file is cut from 12 MiB to 5 MiB, superblock untouched; the file near lies before the cut, far (128 KiB, at 6 MiB) past it. A program with the mistake: one that opens the volume returns zeros or a short file for blocks past the end of the image, without an error.
