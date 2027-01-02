# vhdx-val-log-016

**Facts:** files `disk.vhdx` (image, 37748736 bytes). It is a disk of 1 GiB with 512-byte sectors: the content of the disk at 0+2097152; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-016: In one pending entry a zero descriptor stands before data descriptors, so there are fewer data sectors than descriptors. A reader that counts a data sector for every descriptor applies the wrong sector to each data descriptor behind the zero descriptor, and its user gets wrong data.

Read by Windows Server 2025, with the data that was written.
