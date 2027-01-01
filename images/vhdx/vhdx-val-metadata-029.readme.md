# vhdx-val-metadata-029

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-METADATA-029: The metadata table has no entry for the physical sector size; everything else is right. A reader that demands every known item refuses a disk that needs none of the missing value to be read.

Read by Windows Server 2025, with the data that was written.
