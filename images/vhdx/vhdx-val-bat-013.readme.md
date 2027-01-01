# vhdx-val-bat-013

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the disk at 0+4194304.

VHDX-VAL-BAT-013: Dynamic disk whose payload blocks lie in the file in another order than on the virtual disk. A reader that computes a block's place from its number or from the first block instead of its own FileOffsetMB returns the data of other blocks.

Read by Windows Server 2025, with the data that was written.
