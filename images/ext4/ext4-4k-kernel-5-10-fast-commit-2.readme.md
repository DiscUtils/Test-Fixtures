# ext4-4k-kernel-5-10-fast-commit-2

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-FC-065: Past form: CREAT or LINK fast-commit tag whose fc_parent_ino names an encrypted directory (EXT4_ENCRYPT_FL), carrying the unencrypted file name, written by k. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

After a full commit that holds a file in a v2-encrypted directory (inode 15), the v5.10 driver made a hard link `second` in that directory and fsynced it, then the VM lost power. The fast-commit area (journal block 1292) holds HEAD and a LINK tag with fc_parent_ino 15 and fc_ino 16 whose name is the plain text `second`, while the directory block on disk still lists only the encrypted name of `first`. A file created in the encrypted directory wrote no fast commit on v5.10, which is why the link is used instead.
