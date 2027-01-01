# vhdx-val-bat-002

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; no right value, so none in the listing, for 1048576+1048576 (its block is in the state UNDEFINED, for which the format allows any data); zeros elsewhere.

VHDX-VAL-BAT-002: Dynamic disk whose unallocated payload entries are in state ZERO (also UNDEFINED or UNMAPPED) with offset 0. A reader that knows only the states NOT_PRESENT and FULLY_PRESENT refuses the disk or fails the read, and its user loses a sound disk.

Block 3 is in the state UNMAPPED and is compared: by ms-vhdx 2.5.1.1 it reads as zeros or as what the block held before, and this block never held anything, so zeros are the one answer. Block 1 is in the state UNDEFINED, for which the same section allows any data, so it is not compared.

Read by Windows Server 2025, with the data that was written.
