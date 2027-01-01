# vhdx-val-log-020

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-020: A pending entry rewrites the metadata sector with the virtual disk size, as after a resize; the old, smaller size still stands in its place. A reader that reads the metadata before it replays the log keeps the old size; its user sees a disk that is cut short.

Read by Windows Server 2025, with the data that was written.
