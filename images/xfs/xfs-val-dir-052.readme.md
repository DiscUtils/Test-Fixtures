# xfs-val-dir-052

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

A folder of two data blocks (8192 bytes) and a leaf block has di_size 4095, which is not the end of its last block.

A reader that stops at the size of the folder loses the names that stand in its second block.

Linux mounts without a word, lists every name of the folder and gives its size as 4095.
