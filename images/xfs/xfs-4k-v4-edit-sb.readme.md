# xfs-4k-v4-edit-sb

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

`sb_bad_features2` is zero while sb_features2 is not. A reader that takes the second word loses the file type bytes. Linux warns and corrects it.
