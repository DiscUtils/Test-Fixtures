# vhd-val-bat-009

**Facts:** files `disk.vhd` (image, 4210688 bytes). It is a disk of 8388096 bytes with 512-byte sectors: the content of the disk at 0+65536; the content of the disk at 6291456+2096640; zeros elsewhere.

VHD-VAL-BAT-009: The disk size is not a multiple of the block size, so the last entry maps a block of which only the first part belongs to the disk. A reader that rounds the block count down loses the tail of the disk or refuses to read it.

Read by Windows Server 2025, with the data that was written.
