# vhdx-val-metadata-021

**Facts:** files `disk.vhdx` (image, 7340032 bytes). It is a disk of 8 MiB with 4096-byte sectors: the content of the disk at 0+1048576; the content of the disk at 3145728+4096; the content of the disk at 7340032+1048576; zeros elsewhere.

VHDX-VAL-METADATA-021: LogicalSectorSize is 4096, with 4096 physical, and data in several blocks. A reader that assumes 512 reports a wrong sector size and reads every sector address wrongly.

Read by Windows Server 2025, with the data that was written.
