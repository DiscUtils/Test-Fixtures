# vhdx-val-metadata-003

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 16 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 15728640+1048576; zeros elsewhere.

VHDX-VAL-METADATA-003: The known items stand in the table in an order other than the usual one, each entry with its right Offset. A reader that tells the items by their place in the table takes one value for another and shows a wrong size or sector size.

Read by Windows Server 2025, with the data that was written.
