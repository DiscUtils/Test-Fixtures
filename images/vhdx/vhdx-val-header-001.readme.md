# vhdx-val-header-001

**Facts:** files `disk.vhdx` (image, 37748736 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-HEADER-001: Two valid headers with SequenceNumber 0x7FFFFFFFFFFFFFFF and 0x8000000000000000; the larger is current and only its log fields name the log that must be replayed. A reader that compares 32 bits or signed numbers takes the older header, skips the log and shows the disk in its old state.

Read by Windows Server 2025, with the data that was written.
