# ntfs-val-w2k-index-split

**Facts** (generated from the build log and the tally): an image.

Windows 2000 with 512-byte clusters lets a folder grow cluster by cluster, so that an index block of eight clusters can begin in one run and end in another. Windows Server 2025 splits a block too where the free space is in pieces (`ntfs-val-srv-fragmented`).
