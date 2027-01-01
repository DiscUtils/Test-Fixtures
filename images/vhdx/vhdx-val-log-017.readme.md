# vhdx-val-log-017

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-017: A pending entry has 127 or more descriptors, which run on into a second descriptor sector without a header. A reader that expects all descriptors in the first sector, or a header in each, takes descriptors for data or reads them at wrong offsets, and its user gets wrong data.

Read by Windows Server 2025, with the data that was written.
