# xfs-val-4k-v4

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, lazysbcount, projid32; an internal log of 1024 blocks, clean.

A version 4 volume, without any checksummed metadata, with 512-byte inodes and folder entries that carry no file type byte. It holds folders in each form from the inode to a tree with a node, extended attributes in a leaf block and in a remote value, a file whose extent list is a tree, a long symbolic link without a block header, and an access control list at the version 4 limit. A reader can go wrong by expecting the longer headers or the checksums of version 5, a type byte in folder entries, a large inode core, or an inode number where the quota fields hold zero.
