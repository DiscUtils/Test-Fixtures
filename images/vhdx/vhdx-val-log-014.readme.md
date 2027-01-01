# vhdx-val-log-014

**Facts:** files `disk.vhdx` (image, 37748736 bytes). It is a disk of 1 GiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 535822336+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-014: A pending data sector holds only bytes 8 to 4091 of its target; bytes 0 to 7 and the last 4 stand in its data descriptor, and both belong to table entries of blocks with data. A reader that writes the data sector as it is stored puts the signature and the sequence halves into the first and last BAT entries of the sector, and its user gets wrong data or errors for these blocks.

Read by Windows Server 2025, with the data that was written.
