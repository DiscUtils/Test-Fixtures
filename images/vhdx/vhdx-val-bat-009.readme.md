# vhdx-val-bat-009

**Facts:** files `disk.vhdx` (image, 7340032 bytes). It is a disk of 4112 MiB with 4096-byte sectors: the content of the disk at 4293918720+3145728; zeros elsewhere.

VHDX-VAL-BAT-009: Disk with 4096-byte logical sectors and data in blocks past the chunk ratio that 512-byte sectors would give. A reader that computes the chunk ratio with 512-byte sectors puts the bitmap entries at the wrong places and returns the data of other blocks.

Read by Windows Server 2025, with the data that was written.
