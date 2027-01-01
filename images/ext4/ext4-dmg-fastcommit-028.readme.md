# ext4-dmg-fastcommit-028

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-DMG-FASTCOMMIT-028: ext4_fc_dentry_info (value of a CREAT tag; the 4-byte ext4_fc_tl tag header precedes it): the CREAT tag follows HEAD 12, INODE 168 and ADD_RANGE 20 bytes in area block 0, tl at byte 200, so fc_parent_ino is at bytes 204-207 (derived for a 256-byte-inode image; verify with block_dump): fc_parent_ino = the inode number D of an encrypted directory (EXT4_ENCRYPT_FL and an encryption context xattr), little-endian; ext4_fc_tail (TAIL tag value): fc_crc = crc32c, seed 0, over every tag from HEAD up to and including the TAIL's fc_tid, little-endian, recomputed. The mistake it shows: A reader that replays the LINK or CREAT tag by inserting its plaintext name into the encrypted directory shows an entry (here second in /cases/EXT4-FC-065/subject) whose name decrypts to garbage instead of refusing the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Past form: CREAT or LINK fast-commit tag whose fc_parent_ino names an encrypted directory (EXT4_ENCRYPT_FL), carrying the unencrypted file name, written by kernels v5.10 to v6.1

A wrong reader: A reader that replays the LINK or CREAT tag by inserting its plaintext name into the encrypted directory shows an entry (here second in /cases/EXT4-FC-065/subject) whose name decrypts to garbage instead of refusing the volume.

The last fast commit names a new file of an encrypted folder by its plain name. The replay cannot put that name in the folder, and Linux refuses the mount. A lenient reader leaves out the one name and has everything else.
