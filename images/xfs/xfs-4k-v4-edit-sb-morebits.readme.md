# xfs-4k-v4-edit-sb-morebits

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

`sb_features2` says, among others, that folders hold file types, but `sb_versionnum` does not announce the word (MOREBITS is clear), so it counts for nothing and the folders have no type bytes.

A reader that uses the word all the same reads wrong names and inode numbers.
