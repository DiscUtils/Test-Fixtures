# vhdx-val-log-045

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-045: The active sequence has an older entry with a FlushedFileOffset above the file size and a head entry, written before the shrink, whose value is the present size. A reader that holds every entry's FlushedFileOffset against the file size takes the older entry for invalid, drops the sequence, and its user gets the state from before the replay.

The older entry is allowed: by ms-vhdx 2.3.1.1 an entry's FlushedFileOffset is at least the size of the file when the entry was written, and before the file is made smaller an entry with the new size must be in the log. So after the cut the older entry has a value above the file's size and the head entry has the present one. By ms-vhdx 2.3.3 only the head entry's value is held against the file's size, and a smaller file is refused. qemu tests every entry's value and refuses (vhdx-log.c:529), which a pending log allows.

Read by Windows Server 2025, with the data that was written.
