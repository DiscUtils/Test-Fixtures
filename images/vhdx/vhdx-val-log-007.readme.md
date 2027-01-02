# vhdx-val-log-007

**Facts:** files `disk.vhdx` (image, 138412032 bytes). It is a disk of 512 MiB with 512-byte sectors: 128 stretches of content, the content of the disk; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-007: One entry starts in the last sectors of the log, and its remaining descriptor or data sectors continue at offset 0 of the log. A reader that reads an entry as one linear range takes the bytes behind the log for its data sectors, finds the checksum wrong and drops the entry, and its user gets old metadata.

Read by Windows Server 2025, with the data that was written.
