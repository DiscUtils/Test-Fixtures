# vhdx-val-log-002

**Facts:** files `disk.vhdx` (image, 37748736 bytes). It is a disk of 1 GiB with 512-byte sectors: the content of the disk at 0+2097152; the content of the disk at 629145600+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-002: The active sequence holds several entries with consecutive sequence numbers, and a later one rewrites a sector that an earlier one wrote, while the earlier one also writes sectors of its own. A reader that applies only the newest entry, or applies them newest first, leaves old metadata in place, and its user gets old data or zeros.

Read by Windows Server 2025, with the data that was written.
