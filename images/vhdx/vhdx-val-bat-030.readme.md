# vhdx-val-bat-030

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 3145728+1048576; zeros elsewhere.

VHDX-VAL-BAT-030: The virtual disk was shrunk: the table entries behind the last block keep their old state 6 and offsets, which point past the end of the shortened file. A reader that checks every entry of the BAT region, and not only those of the disk's blocks, refuses a sound disk.

Read by Windows Server 2025, with the data that was written.
