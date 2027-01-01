# vhdx-val-header-second-current

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-HEADER-006: Both headers are valid and only the one with the larger SequenceNumber names the log that must be replayed; it is the first header in one image and the second in the other. A reader that takes a header by its place, always the first or always the last, or the older one, sees an empty log, does not replay it and shows the disk in its old state.

Read by Windows Server 2025, with the data that was written.
