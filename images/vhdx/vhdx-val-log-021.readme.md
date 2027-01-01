# vhdx-val-log-021

**Facts:** files `disk.vhdx` (image, 4194304 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-021: The child has an empty log and its parent_linkage matches; the parent file has a valid pending sequence that changes where its blocks lie. A reader that replays only the log of the file it was asked to open reads the parent with old metadata; its user gets wrong data for all sectors that come from the parent.

Read by Windows Server 2025, with the data that was written.
