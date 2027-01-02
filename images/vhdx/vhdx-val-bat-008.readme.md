# vhdx-val-bat-008

**Facts:** files `disk.vhdx` (image, 7340032 bytes). It is a disk of 4112 MiB with 512-byte sectors: the content of the disk at 4293918720+3145728; zeros elsewhere.

VHDX-VAL-BAT-008: Dynamic or fixed disk with more payload blocks than the chunk ratio and data in the second chunk, a sector bitmap entry lying between the chunks. A reader that looks for payload block n at BAT entry n takes the bitmap entry or the neighbour's entry and returns another block or zeros from the second chunk on.

Read by Windows Server 2025, with the data that was written.
