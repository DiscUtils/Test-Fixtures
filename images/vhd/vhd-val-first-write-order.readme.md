# vhd-val-first-write-order

**Facts:** files `disk.vhd` (image, 6311936 bytes). It is a disk of 12 MiB with 512-byte sectors: the content of the disk at 2097152+2097152; the content of the disk at 6291456+65536; the content of the disk at 10485760+1048576; zeros elsewhere.

VHD-VAL-BAT-002: A dynamic disk in which some BAT entries, or all of an empty disk, are 0xFFFFFFFF. A reader that takes 0xFFFFFFFF as a sector number seeks near 2 TiB and reports a read error, or returns foreign bytes, where the user should see zeros.

VHD-VAL-BAT-004: Allocated blocks lie in first-write order, not in disk order, with unused sectors between them. A reader that computes a block's place from its number or from a packed layout instead of using the entry returns another block's data.

Read by Windows Server 2025, with the data that was written.
