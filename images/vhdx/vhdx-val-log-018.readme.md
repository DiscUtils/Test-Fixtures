# vhdx-val-log-018

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-018: A valid entry with DescriptorCount 0 is a member of the active sequence, with entries that carry updates around it. A reader that takes a count of zero for invalid breaks the sequence there, and its user gets old metadata.

Read by Windows Server 2025, with the data that was written.
