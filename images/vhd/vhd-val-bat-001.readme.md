# vhd-val-bat-001

**Facts:** files `disk.vhd` (image, 6295552 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 6291456+2097152; zeros elsewhere.

VHD-VAL-BAT-001: A dynamic disk with 2 MiB blocks and several allocated blocks; each BAT entry is the big-endian sector number of the block's bitmap and the data follows the one-sector bitmap; the first block begins at sector 4, as QEMU places it. A reader that takes an entry as a byte or block number, as little-endian, as an aligned position, or as the start of the data returns bytes of another place for every allocated block.

Read by Windows Server 2025, with the data that was written.
