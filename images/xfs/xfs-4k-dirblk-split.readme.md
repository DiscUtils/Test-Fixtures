# xfs-4k-dirblk-split

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 2 allocation groups; features attr2, bigtime, crc, exchrange, ftype, lazysbcount, metadir, nrext64, parent, projid32, spinodes; an internal log of 4096 blocks, clean.

A folder whose only block has 8192 bytes, on a volume with blocks of 4096. The two halves lie in two places on the disk. The folder was made while the free space had no two blocks side by side; the file that filled the volume is deleted again.

A reader must join the two pieces before it checks the block or looks for names. One that reads 8192 bytes from the first place gets a wrong second half, with the end of the block and its list of hashes in it.
