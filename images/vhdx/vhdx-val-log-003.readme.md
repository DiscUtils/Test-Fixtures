# vhdx-val-log-003

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-003: The head entry's Tail names a later entry of a consecutive run; a retired entry before it writes a sector whose place has since been reused for payload, which is never logged. A reader that ignores Tail also replays the retired entry; its user finds old metadata bytes inside the data of a payload block.

Read by Windows Server 2025, with the data that was written.
