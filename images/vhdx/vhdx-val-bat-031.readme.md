# vhdx-val-bat-031

**Facts:** files `disk.vhdx` (image, 7340032 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-BAT-031: A dynamic disk, not differencing, whose BAT has a sector bitmap entry in state 6 with a sector bitmap block behind it. A reader that takes a used bitmap entry in a disk without a parent as an error refuses a sound disk.

Read by Windows Server 2025, with the data that was written.
