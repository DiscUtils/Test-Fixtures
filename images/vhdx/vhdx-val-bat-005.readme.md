# vhdx-val-bat-005

**Facts:** files `disk.vhdx` (image, 6291456 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 1048576+65536; the content of the parent at 1114112+983040; zeros elsewhere.

VHDX-VAL-BAT-005: Differencing disk with a ZERO payload entry over a parent block that holds data, the bitmap bits clear. A reader that sends every state other than FULLY_PRESENT to the bitmap or the parent shows the parent's old data where the child reads as zeros.

Read by Windows Server 2025, with the data that was written.
