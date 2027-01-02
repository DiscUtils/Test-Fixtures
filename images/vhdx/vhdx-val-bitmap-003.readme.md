# vhdx-val-bitmap-003

**Facts:** files `disk.vhdx` (image, 6291456 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 4096-byte sectors: 64 stretches of content, the content of the disk and the content of the parent; zeros elsewhere.

VHDX-VAL-BITMAP-003: A differencing disk with 4096-byte logical sectors and a PARTIALLY_PRESENT block: one bitmap bit for 4 KiB. A reader that counts one bit for 512 bytes reads the wrong bits and mixes data of child and parent.

Read by Windows Server 2025, with the data that was written.
