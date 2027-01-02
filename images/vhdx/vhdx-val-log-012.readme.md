# vhdx-val-log-012

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-012: The log holds the active sequence with the header's LogGuid and also whole entries with another LogGuid and higher sequence numbers. A reader that does not compare the entries' LogGuid with the header's takes the old entries for the newest sequence and replays them, and its user gets old data.

Read by Windows Server 2025, with the data that was written.
