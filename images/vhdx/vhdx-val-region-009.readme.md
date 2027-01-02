# vhdx-val-region-009

**Facts:** files `disk.vhdx` (image, 10485760 bytes). It is a disk of 16 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 9437184+1048576; zeros elsewhere.

VHDX-VAL-REGION-009: The BAT and Metadata entries have Required 0, as qemu writes them. A reader that demands the flag on the known regions refuses every disk that qemu made.

Read by Windows Server 2025, with the data that was written.
