# xfs-val-super-032

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features ftype; an internal log of 4096 blocks, clean.

A version 4 superblock whose sb_features2 and sb_bad_features2 are 0x200 (FTYPE), while MOREBITSBIT, which makes the word count, is clear; the folders have no type bytes.

A reader that uses sb_features2 without looking at MOREBITSBIT expects a type byte after each name and reads the names and inode numbers of every folder wrongly.

Linux mounts without a word and lists the volume as before the edit.
