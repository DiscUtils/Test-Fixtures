# vhd-val-bat-008

**Facts:** files `disk.vhd` (image, 2101248 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 2097152+2097152; zeros elsewhere.

VHD-VAL-BAT-008: Max Table Entries is larger than the size divided by the block size rounded up; the extra entries are unused. A reader that demands the exact count refuses a disk that is sound.

Read by Windows Server 2025, with the data that was written.
