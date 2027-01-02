# vhdx-val-log-001

**Facts:** files `disk.vhdx` (image, 37748736 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-001: The current header's LogGuid is set, one complete entry carries it and rewrites a BAT sector whose copy in place is still old. A reader that ignores the log uses the old BAT entry; its user gets zeros or old data for the newly allocated block, without a word that updates wait.

Read by Windows Server 2025, with the data that was written.
