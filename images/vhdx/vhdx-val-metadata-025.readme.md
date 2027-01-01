# vhdx-val-metadata-025

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-METADATA-025: Behind the last counted entry the metadata table holds old entry-like bytes, such as a second File Parameters entry with another block size. A reader that scans to an empty entry instead of the count takes the old entry; its user sees a wrong block size and wrong data, or a needless refusal.

Read by Windows Server 2025, with the data that was written.
