# xfs-4k-inode1k

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 1024-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Inodes of 1024 bytes. One file has an attribute whose name and value are both the longest the short form can store, held in the inode beside the parent pointer; it was made by a field edit, since the driver moves such an attribute to a leaf. It is listed but cannot be read by name through the usual call, which counts the prefix. Another file has two attributes that stay in the inode only because the inode is large. A reader that assumes 512-byte inodes finds other inodes or cuts the attribute list.
