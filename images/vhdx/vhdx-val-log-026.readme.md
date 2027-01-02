# vhdx-val-log-026

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-026: LogOffset is a later multiple of 1 MiB with another structure at 1 MiB, and the log holds a pending sequence. A reader that takes the log to start at 1 MiB searches another structure and finds no entry, and its user gets old metadata.

Read by Windows Server 2025, with the data that was written.
