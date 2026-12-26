# ext4-4k-fast-commit-encrypt-edit

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

Case EXT4-FC-064: directory `subject` (inode 15) carries an fscrypt policy and holds one file (inode 16) whose stored 16-byte name was overwritten on the host with the ASCII bytes `0123456789abcdef`, because the real ciphertext differs on every build and a fixed name keeps the image reproducible. The fast commit area (journal block 1025, tid 64, TAIL crc checked) holds HEAD, an UNLINK tag (parent 15, inode 16, that 16-byte name) and TAIL, a tag the kernel never writes under an encrypted parent. No key is loaded on the image and the journal start is 1 with an empty first log block.
