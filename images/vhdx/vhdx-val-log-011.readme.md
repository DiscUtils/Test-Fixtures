# vhdx-val-log-011

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

VHDX-VAL-LOG-011: The log holds whole, well-formed entries, but the current header's LogGuid is zero and the metadata in place is newer. A reader that replays whatever well-formed entries it finds puts old metadata over the current one; its user gets old data.

Read by Windows Server 2025, with the data that was written.
