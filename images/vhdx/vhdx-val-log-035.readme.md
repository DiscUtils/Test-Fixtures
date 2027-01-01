# vhdx-val-log-035

**Facts:** files `disk.vhdx` (image, 239075328 bytes). It is a disk of 512 MiB with 512-byte sectors: 200 stretches of content, the content of the disk; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-035: The head entry of the active sequence is followed at once by a whole older entry with the same LogGuid and a lower sequence number, left from an earlier pass round the ring. A reader that does not demand a number exactly one greater joins the old entry to the sequence and replays it last, so old BAT or metadata sectors come back and the user sees old data.

Read by Windows Server 2025, with the data that was written.
