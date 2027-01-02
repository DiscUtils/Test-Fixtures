# vhdx-val-log-005

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-005: The log holds two separate complete sequences with the header's LogGuid; the one with the lower sequence numbers lies first in the ring and the newer one behind it. A reader that takes the first valid sequence it finds replays the retired updates and misses the pending ones, and its user gets old data.

Read by Windows Server 2025, with the data that was written.
