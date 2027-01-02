# vhdx-val-bat-004

**Facts:** files `disk.vhdx` (image, 4194304 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; zeros elsewhere.

VHDX-VAL-BAT-004: Differencing disk with a NOT_PRESENT payload entry over a parent block that holds data. A reader that returns zeros for a block that is not present shows zeros where the parent's data is due.

Read by Windows Server 2025, with the data that was written.
