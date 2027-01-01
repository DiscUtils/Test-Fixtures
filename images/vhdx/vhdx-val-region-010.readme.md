# vhdx-val-region-010

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-REGION-010: The Metadata entry and region come before the BAT, at offsets other than the usual 2 and 3 MiB, behind payload blocks. A reader that takes regions by table position or at fixed offsets parses the wrong structure and refuses the disk or returns wrong data.

Read by Windows Server 2025, with the data that was written.
