# vhd-val-bitmap-006

**Facts:** files `disk.vhd` (image, 1052160 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the disk at 0+524288; the content of the disk at 1048576+524288; zeros elsewhere.

VHD-VAL-BITMAP-006: Set bits in the bitmap sector behind the block's own sector count (512 KiB block: 128 bytes used, 512 written), as QEMU writes them. A reader that takes the number of sectors of a block from its padded bitmap runs on past the block and returns the bytes of the next block or the footer as disk data.

Read by Windows Server 2025, with the data that was written.
