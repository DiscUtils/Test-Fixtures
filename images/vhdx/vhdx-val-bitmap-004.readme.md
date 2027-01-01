# vhdx-val-bitmap-004

**Facts:** files `disk.vhdx` (image, 38797312 bytes), `parent.vhdx` (parent, 37748736 bytes). It is a disk of 32 MiB with 512-byte sectors: 65536 stretches of content, the content of the disk and the content of the parent.

VHDX-VAL-BITMAP-004: A PARTIALLY_PRESENT block of 32 MiB whose bitmap changes from sector to sector: 65536 runs. A reader with a fixed limit on the runs of a block refuses to read a sound block.

Read by Windows Server 2025, with the data that was written.
