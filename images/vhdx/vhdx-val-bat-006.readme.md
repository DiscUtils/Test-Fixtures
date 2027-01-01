# vhdx-val-bat-006

**Facts:** files `disk.vhdx` (image, 7340032 bytes), `parent.vhdx` (parent, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 2097152+1114112; the content of the parent at 3211264+983040; zeros elsewhere.

VHDX-VAL-BAT-006: Differencing disk with a FULLY_PRESENT block in a chunk whose sector bitmap block is present and has clear bits for that block. A reader that consults the bitmap for a FULLY_PRESENT block returns the parent's sectors in place of the child's data.

Read by Windows Server 2025, with the data that was written.
