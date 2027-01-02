# vhdx-val-bat-012

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8388096 bytes with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 7340032+1048064; zeros elsewhere.

VHDX-VAL-BAT-012: Disk whose virtual size is not a multiple of the block size, with data in the last short block. A reader that rounds the number of blocks down loses the last sectors of the disk or fails on them.

Read by Windows Server 2025, with the data that was written.
