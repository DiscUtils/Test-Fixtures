# vhdx-val-log-009

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+2097152; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-009: The older entries of the sequence are whole and valid; the entry written last has a stale or half-written sector, so its checksum is wrong. A reader that does not compare the checksum replays the torn entry too, or drops the whole sequence because of it, and its user gets a block table that was never whole, or old data.

Read by Windows Server 2025, with the data that was written.
