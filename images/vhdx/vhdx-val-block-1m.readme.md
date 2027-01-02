# vhdx-val-block-1m

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 16 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 3145728+1048576; the content of the disk at 7340032+65536; the content of the disk at 15728640+1048576; zeros elsewhere.

VHDX-VAL-METADATA-013: BlockSize is 1 MiB, the smallest, on a disk of several blocks with data. A reader that assumes a usual block size instead of the stated one places every block wrongly and returns wrong data.

VHDX-VAL-METADATA-023: PhysicalSectorSize is 4096 and LogicalSectorSize is 512. A reader that takes the physical size for the logical one addresses every sector eight times too far and returns wrong data.

Read by Windows Server 2025, with the data that was written.
